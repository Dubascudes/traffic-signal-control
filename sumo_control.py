"""Fit the queue model to the SUMO plant and run the controllers on it.

    python sumo_control.py all        # fit -> plan -> run -> summary (about 15 min)
    python sumo_control.py fit        # sumo_results/model.json
    python sumo_control.py plan       # sumo_results/plans.pkl
    python sumo_control.py run        # sumo_results/runs/<policy>_<seed>.json
    python sumo_control.py summary    # sumo_results/summary.csv

Needs the gnvsim package from sumo/ (cd sumo && make setup) and the built plant in
sumo/build/plant, which is kept in the repository.

One model step is one control step of the plant (5 s). Each controlled signal is one
copy of the single-intersection model: four approaches by direction of travel, two
phases. A queue is measured in *service units*: the number of vehicles one approach
discharges in one green step when it is saturated (fitted per approach). The model's
"one car per green step" then reads "one unit per green step".
"""
from __future__ import annotations

import json
import multiprocessing as mp
import pickle
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from belief_planner import PHASES, ResponseDFA, filter_step, lane_kernels, phase_presence
from evaluate_planner import actuated, best_fixed_split, fixed_time, longest_queue, solve_refined

RESULTS = Path(__file__).with_name("sumo_results")
K, D, T, Q, LAM = 12, 12, 60, 8, 5.0      # D = 12 steps = 60 s maximum wait
WARMUP, STEPS = 180, 900                  # control steps: 15 min warm-up, 75 min in all
FIT_SEEDS, HELD_OUT_SEED, RUN_SEEDS = (101, 102, 103), 104, (1, 2, 3, 4, 5)
POLICIES = ("webster", "fixed", "actuated", "longest", "dp")
HEADWAY_S = 2.0                           # first guess of the saturation headway per lane


# ======================================================================
# Fitting
# ======================================================================

def collect(seed: int) -> dict:
    """Plant rollout under random phase holds (2-10 steps), logging every approach."""
    from gnvsim.env import PlantEnv
    env, rng = PlantEnv(seed), np.random.default_rng(seed)
    phase = {a: 1 for a in env.signals}
    hold = {a: int(rng.integers(2, 11)) for a in env.signals}
    log = {a: {"queue": [], "departed": [], "served": []} for a in env.signals}
    for _ in range(STEPS):
        for a in env.signals:
            hold[a] -= 1
            if hold[a] <= 0:
                phase[a], hold[a] = 1 - phase[a], int(rng.integers(2, 11))
        for a, o in env.step(phase).items():
            for k in log[a]:
                log[a][k].append(o[k])
    meta = {a: {"lanes": [s.n_stop_lanes[d] for d in ("N", "S", "E", "W")], "present": s.present}
            for a, s in env.signals.items()}
    step_s = env.step_s
    env.close()
    return {"log": {a: {k: np.array(v) for k, v in d.items()} for a, d in log.items()},
            "meta": meta, "step_s": step_s}


def to_units(queue, c):
    return np.minimum(K, np.ceil(np.asarray(queue) / c)).astype(int)


def _residual(z, rest, use) -> tuple[float, float]:
    """(alpha, beta) by maximum likelihood from unit-queue changes z on the steps in use."""
    gamma = max(1e-3, (z[use] == 1).mean()) if use.any() else 1e-3
    free = use & (rest >= 1)                              # at 0 a departure cannot be seen
    down, same = (z[free] == -1).sum(), (z[free] == 0).sum()
    alpha = (1 - gamma) * down / max(1, down + same)
    return alpha, 1 - alpha - gamma


def filter_error(rollout: dict, model: dict, key: str) -> float:
    """Mean |belief mean - true queue| in units when the filter replays a logged rollout."""
    err, n = 0.0, 0
    for a, m in model.items():
        ctrl = Controller({"c": m["c"], "probs": m[key]}, None)
        log = rollout["log"][a]
        for t in range(STEPS):
            ctrl.sig = log["served"][t]
            units = ctrl.observe(log["queue"][t])
            if t >= WARMUP:
                present = np.array(rollout["meta"][a]["present"])
                err += np.abs(ctrl.belief_mean() - units)[present].sum()
                n += present.sum()
    return err / n


def fit(rollouts: list[dict]) -> dict:
    """Per signal and approach: unit size c (vehicles) and residual probabilities.

    "probs" has one (alpha, beta) per signal state, [lane][u]; "probs_pooled" has one
    per lane, which is the original model."""
    model = {}
    step_s = rollouts[0]["step_s"]
    for a, meta in rollouts[0]["meta"].items():
        c, probs, pooled, diag = np.ones(4), np.zeros((4, 2, 2)), np.zeros((4, 2)), []
        for i in range(4):
            if not meta["present"][i]:
                probs[i], pooled[i] = (0.0, 1.0), (0.0, 1.0)
                diag.append(None)
                continue
            before = np.concatenate([r["log"][a]["queue"][WARMUP - 1:-1, i] for r in rollouts])
            after = np.concatenate([r["log"][a]["queue"][WARMUP:, i] for r in rollouts])
            served = np.concatenate([r["log"][a]["served"][WARMUP:, i] for r in rollouts])
            prev = np.concatenate([r["log"][a]["served"][WARMUP - 1:-1, i] for r in rollouts])
            gone = np.concatenate([r["log"][a]["departed"][WARMUP:, i] for r in rollouts])
            # unit size: discharge per step of a standing queue in its 2nd or later green step
            c0 = meta["lanes"][i] * step_s / HEADWAY_S
            sat = (served == 1) & (prev == 1) & (before >= c0)
            c[i] = max(1.0, gone[sat].mean()) if sat.sum() >= 30 else max(1.0, 0.8 * c0)
            xb, xa = to_units(before, c[i]), to_units(after, c[i])
            rest = xb - np.minimum(xb, served)
            z = np.clip(xa - rest, -1, 1)
            ok = xb < K                                   # the cap hides growth
            pooled[i] = _residual(z, rest, ok)
            for u in (0, 1):
                probs[i, u] = _residual(z, rest, ok & (served == u))
            diag.append({"saturated_steps": int(sat.sum()), "steps": int(ok.sum()),
                         "mean_queue_veh": float(before.mean()),
                         "jumps_over_1": float((np.abs(xa - rest) > 1)[ok].mean())})
        model[a] = {"c": c.tolist(), "probs": probs.tolist(), "probs_pooled": pooled.tolist(),
                    "diag": diag}
    return model


# ======================================================================
# Controllers
# ======================================================================

class Controller:
    """One intersection: filter + specification monitor + a policy from evaluate_planner."""

    def __init__(self, model: dict, policy):
        self.c = np.array(model["c"])
        self.kernels = [lane_kernels(K, p) for p in model["probs"]]
        self.policy, self.dfa = policy, ResponseDFA(D)        # with the hold-after-switch rule
        self.beliefs = [np.eye(K + 1)[0] for _ in range(4)]
        self.y, self.q, self.sig = np.zeros(4, dtype=int), self.dfa.initial, PHASES[1]

    def act(self, t: int) -> int:
        pres = phase_presence(self.y)
        u = self.policy(t, self.beliefs, self.y, self.q)
        if self.dfa.step(self.q, pres, u) < 0:
            u = 1 - u
        self.sig = np.zeros(4, dtype=int) if u != self.dfa.green(self.q) else PHASES[u]
        self.q = self.dfa.step(self.q, pres, u)
        return u

    def observe(self, queue) -> np.ndarray:
        """Update the filter with the presence bits; returns the true queue in units."""
        units = to_units(queue, self.c)
        self.y = (units > 0).astype(int)
        self.beliefs = [filter_step(b, self.kernels[i][self.sig[i]], int(self.y[i]))
                        for i, b in enumerate(self.beliefs)]
        return units

    def belief_mean(self) -> np.ndarray:
        return np.array([b @ np.arange(K + 1) for b in self.beliefs])


def make_policy(name: str, alias: str, model: dict, plans: dict, splits: dict):
    if name == "fixed":
        return fixed_time(*splits[alias])
    if name == "actuated":
        return actuated(ResponseDFA(D))
    if name == "longest":
        return longest_queue(K)
    if name == "dp":
        plan = plans[alias]
        return lambda t, b, y, q: plan.act(0, b, q)       # receding horizon: always t = 0
    raise ValueError(name)


# ======================================================================
# One plant run
# ======================================================================

def run(args) -> dict:
    name, seed = args
    from gnvsim.env import PlantEnv
    model = json.loads((RESULTS / "model.json").read_text())
    plans, splits = pickle.loads((RESULTS / "plans.pkl").read_bytes())
    stats = Path(tempfile.mkdtemp()) / "stats.xml"
    native = name == "webster"
    env = PlantEnv(seed, native=native,
                   extra=["--statistic-output", str(stats), "--duration-log.statistics", "true"])
    # The Webster reference is not controlled; its Controller only runs the filter.
    ctrl = {a: Controller(model[a], None if native else make_policy(name, a, model, plans, splits))
            for a in env.signals}
    wait = {a: np.zeros(2, dtype=int) for a in env.signals}
    acc = {a: {"veh": 0.0, "units": 0.0, "over": 0, "any_over": 0, "abs_err": 0.0, "err": 0.0,
               "max_wait": 0, "max_veh": 0} for a in env.signals}
    for t in range(STEPS):
        pres = {a: phase_presence(ctrl[a].y) for a in env.signals}
        obs = env.step(None if native else {a: ctrl[a].act(t) for a in env.signals})
        for a, o in obs.items():
            if native:
                ctrl[a].sig = o["served"]
            units = ctrl[a].observe(o["queue"])
            for p in (0, 1):      # consecutive steps a phase with presence stayed red
                red = o["served"][2 * p] == 0 and o["served"][2 * p + 1] == 0
                wait[a][p] = wait[a][p] + 1 if red and pres[a][p] else 0
            if t >= WARMUP:
                m, s = ctrl[a].belief_mean(), acc[a]
                s["veh"] += o["queue"].sum(); s["units"] += units.sum()
                s["over"] += int((units >= Q).sum()); s["any_over"] += int((units >= Q).any())
                s["abs_err"] += np.abs(m - units).sum(); s["err"] += (m - units).sum()
                s["max_wait"] = max(s["max_wait"], int(wait[a].max()))
                s["max_veh"] = max(s["max_veh"], int(o["queue"].max()))
    env.close()
    n = STEPS - WARMUP
    root = ET.parse(stats).getroot()
    trip = root.find("vehicleTripStatistics").attrib
    out = {"policy": name, "seed": seed,
           "time_loss_s": float(trip["timeLoss"]), "waiting_s": float(trip["waitingTime"]),
           "trips": int(trip["count"]), "teleports": int(root.find("teleports").get("total")),
           "backlog": int(root.find("vehicles").get("waiting")),
           "signals": {a: {"mean_halted_veh": s["veh"] / n, "mean_units": s["units"] / n,
                           "overflow_lane_steps": s["over"], "overflow_step_share": s["any_over"] / n,
                           "filter_mae_units": s["abs_err"] / (4 * n),
                           "filter_bias_units": s["err"] / (4 * n),
                           "max_wait_steps": s["max_wait"], "max_halted_veh": s["max_veh"]}
                       for a, s in acc.items()}}
    (RESULTS / "runs").mkdir(parents=True, exist_ok=True)
    (RESULTS / "runs" / f"{name}_{seed}.json").write_text(json.dumps(out, indent=1))
    return out


# ======================================================================
# Stages
# ======================================================================

def _plan_one(item):
    alias, m = item
    probs = np.array(m["probs"])
    plan = solve_refined(probs, LAM, 16, 1, K, D, T, Q)
    split = best_fixed_split(probs, K, D, T, Q, episodes=100)
    s0 = plan.start()
    return alias, plan.first_step(), split, float(plan.queue[s0]), float(plan.overflow[s0])


def stage_fit(pool):
    RESULTS.mkdir(exist_ok=True)
    *train, held_out = pool.map(collect, FIT_SEEDS + (HELD_OUT_SEED,))
    model = fit(train)
    (RESULTS / "model.json").write_text(json.dumps(model, indent=1))
    for a, m in model.items():
        p = np.array(m["probs"])
        print(a, "unit size (veh):", np.round(m["c"], 1), "| arrival prob on red:",
              np.round(1 - p[:, 0].sum(1), 2), "on green:", np.round(1 - p[:, 1].sum(1), 2))
    check = {"held_out_seed": HELD_OUT_SEED,
             "mae_units_signal_dependent": filter_error(held_out, model, "probs"),
             "mae_units_pooled": filter_error(held_out, model, "probs_pooled")}
    (RESULTS / "filter_check.json").write_text(json.dumps(check, indent=1))
    print("filter error on a held-out rollout (units):", check)


def stage_plan(pool):
    model = json.loads((RESULTS / "model.json").read_text())
    plans, splits, pred = {}, {}, {}
    for alias, plan, split, pq, po in pool.map(_plan_one, model.items()):
        plans[alias], splits[alias] = plan, split
        pred[alias] = {"queue_units": pq, "overflow_lane_steps": po, "fixed_split": split}
        print(f"{alias}: DP predicts {pq:.1f} unit-steps and {po:.3f} lane-steps >= Q over "
              f"{T} steps from empty; best fixed split {split}")
    (RESULTS / "plans.pkl").write_bytes(pickle.dumps((plans, splits)))
    (RESULTS / "plan_predictions.json").write_text(json.dumps(pred, indent=1))


def stage_run(pool):
    pool.map(run, [(p, s) for p in POLICIES for s in RUN_SEEDS])


def stage_summary():
    import pandas as pd
    rows = []
    for f in sorted((RESULTS / "runs").glob("*.json")):
        r = json.loads(f.read_text())
        sig = r["signals"].values()
        rows.append({"policy": r["policy"], "seed": r["seed"], "time_loss_s": r["time_loss_s"],
                     "waiting_s": r["waiting_s"], "trips": r["trips"], "teleports": r["teleports"],
                     "backlog": r["backlog"],
                     "halted_veh": sum(s["mean_halted_veh"] for s in sig),
                     "overflow_lane_steps": sum(s["overflow_lane_steps"] for s in sig),
                     "max_wait_steps": max(s["max_wait_steps"] for s in sig),
                     "filter_mae_units": np.mean([s["filter_mae_units"] for s in sig])})
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "summary.csv", index=False)
    g = df.groupby("policy").agg(["mean", "std"]).drop(columns="seed").loc[list(POLICIES)]
    pd.set_option("display.width", 250)
    print(g.round(2).to_string())
    return df


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    with mp.get_context("spawn").Pool(12) as pool:
        if stage in ("fit", "all"):
            stage_fit(pool)
        if stage in ("plan", "all"):
            stage_plan(pool)
        if stage in ("run", "all"):
            stage_run(pool)
    if stage in ("summary", "run", "all"):
        stage_summary()


if __name__ == "__main__":
    main()

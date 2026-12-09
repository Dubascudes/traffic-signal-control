"""Monte Carlo comparison of the belief-DP policy with simple signal policies.

    python evaluate_planner.py [--heavy] [--lam 5] [--no-switch-loss] [--episodes 1000]

Every policy is run on multi_simulator.TrafficNetwork (one intersection) with the exact
filter, and every policy is shielded by the bounded-response DFA. Prints a table and
saves planner_comparison.png.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from belief_planner import (PHASES, ResponseDFA, build_and_solve, by_signal, filter_step,
                            lane_kernels, phase_presence)
from multi_simulator import TrafficNetwork

# (alpha, beta) per lane, N S E W: N/S is the busy road, E/W the side street.
DEFAULT_PROBS = np.array([[0.0, 0.65], [0.0, 0.65], [0.05, 0.75], [0.05, 0.75]])
HEAVY_PROBS = np.array([[0.0, 0.58], [0.0, 0.58], [0.02, 0.63], [0.02, 0.63]])


def rollout(policy, probs, K, D, T, Q, seed, switch_loss=True, collect=None, m=1, recall=False):
    """One episode. Returns (queue total per step, lane-steps >= Q, any queue >= Q).

    With one (alpha, beta) per lane the plant is multi_simulator.TrafficNetwork. With one
    pair per signal per lane (shape (4, 2, 2)) it is _SignalDependentLanes.

    m: the sensor of each lane reads 1 when its queue is at least m. recall: the
    specification treats every phase as always waiting (see belief_planner.solve).
    """
    probs = np.asarray(probs, dtype=float)
    if probs.ndim == 2:
        net = TrafficNetwork(1, 1, np.zeros((1, 1, 4), dtype=int), probs[None, None], seed=seed)
    else:
        net = _SignalDependentLanes(probs, seed)
    kernels = [lane_kernels(K, p) for p in probs]
    dfa = ResponseDFA(D, hold_after_switch=switch_loss)
    beliefs = [np.eye(K + 1)[0] for _ in range(4)]
    y, q = (net.X.reshape(4) >= m).astype(int), dfa.initial
    totals, over = [int(net.X.sum())], 0
    for t in range(T):
        pres = (1, 1) if recall else phase_presence(y)
        u = policy(t, beliefs, y, q)
        if dfa.step(q, pres, u) < 0:      # shield
            u = 1 - u
        sig = np.zeros(4, dtype=int) if switch_loss and u != dfa.green(q) else PHASES[u]
        q = dfa.step(q, pres, u)
        x = net.forward(sig[None, None])[0, 0]
        y = (x >= m).astype(int)
        beliefs = [filter_step(b, kernels[i][sig[i]], int(y[i]), m)
                   for i, b in enumerate(beliefs)]
        if collect is not None:
            for i in range(4):
                collect[i].append(beliefs[i])
        totals.append(int(x.sum()))
        over += int((x >= Q).sum())
    return np.array(totals), over, int(over > 0)


class _SignalDependentLanes:
    """Four independent lanes whose residual distribution depends on the signal."""

    def __init__(self, probs, seed):
        self.p, self.rng = probs, np.random.default_rng(seed)
        self.X = np.zeros((1, 1, 4), dtype=int)

    def forward(self, u):
        u = np.asarray(u).reshape(4)
        ab = self.p[np.arange(4), u]
        r = self.rng.random(4)
        z = np.where(r < ab[:, 0], -1, np.where(r < ab.sum(1), 0, 1))
        x = self.X.reshape(4)
        self.X = np.maximum(0, x - np.minimum(x, u) + z).reshape(1, 1, 4)
        return self.X.copy()

    def sense(self):
        return (self.X > 0).astype(int)


def fixed_time(g_ns, g_ew):
    return lambda t, b, y, q: 0 if t % (g_ns + g_ew) < g_ns else 1


def actuated(dfa):
    """Hold the current green while it has presence; switch when it runs empty."""
    def policy(t, b, y, q):
        u, pres = dfa.green(q), phase_presence(y)
        return 1 - u if not pres[u] and pres[1 - u] else u
    return policy


def actuated_gap(dfa, gap: int, min_green: int):
    """Actuated control for an advance detector: extend the green while detections keep
    coming, and change when none has come for more than `gap` steps, the green has run
    at least `min_green` steps, and the other phase has placed a call (a detection since
    it last had green). gap = 0 and min_green = 0 with a stop-line detector is actuated().
    """
    st = {}

    def policy(t, b, y, q):
        u, pres = dfa.green(q), phase_presence(y)
        if t == 0 or st["u"] != u:
            st.update(u=u, age=0, quiet=0, call=False)
        st["age"] += 1
        st["quiet"] = 0 if pres[u] else st["quiet"] + 1
        st["call"] = st["call"] or bool(pres[1 - u])
        if st["call"] and st["quiet"] > gap and st["age"] > min_green:
            return 1 - u
        return u
    return policy


def best_gap(probs, m, episodes=150, **kw):
    """(gap, min_green) of actuated_gap with the lowest simulated queue total."""
    dfa = ResponseDFA(kw["D"], hold_after_switch=kw.get("switch_loss", True))
    grid = [(g, mg) for g in (0, 1, 2, 3) for mg in sorted({0, m - 1, m + 1})]
    return min(grid, key=lambda c: evaluate(actuated_gap(dfa, *c), episodes, probs=probs, m=m,
                                            **kw)["queue"])


def longest_queue(K):
    """Serve the phase whose lanes have the larger expected queue."""
    k = np.arange(K + 1)
    return lambda t, b, y, q: int(b[2] @ k + b[3] @ k > b[0] @ k + b[1] @ k)


def evaluate(policy, episodes, **kw):
    runs = [rollout(policy, seed=s, **kw) for s in range(episodes)]
    totals = np.array([r[0] for r in runs])
    return {"curve": totals.mean(0), "totals": totals.sum(1), "queue": totals.sum(1).mean(),
            "queue_se": totals.sum(1).std(ddof=1) / np.sqrt(episodes),
            "overflow": np.mean([r[1] for r in runs]), "p_any": np.mean([r[2] for r in runs])}


def solve_refined(probs, lam=0.0, nodes=16, refine=1, K=12, D=8, T=60, Q=8, switch_loss=True,
                  m=1, recall=False):
    """Solve, then re-bin the lane nodes on the beliefs the DP policy itself visits."""
    kw = dict(probs=probs, K=K, D=D, T=T, Q=Q, switch_loss=switch_loss, m=m, recall=recall)
    plan = build_and_solve(probs, K, nodes, D, T, Q, lam, switch_loss=switch_loss, m=m,
                           recall=recall)
    for _ in range(refine):
        visited = [[] for _ in range(4)]
        for s in range(300):
            rollout(lambda t, b, y, q: plan.act(t, b, q), seed=10_000 + s, collect=visited, **kw)
        plan = build_and_solve(probs, K, nodes, D, T, Q, lam,
                               extra=[np.array(v) for v in visited], switch_loss=switch_loss,
                               m=m, recall=recall)
    return plan


def best_fixed_split(probs, K=12, D=8, T=60, Q=8, switch_loss=True, episodes=200, max_green=None,
                     m=1, recall=False):
    """Green durations (N/S, E/W) with the lowest simulated queue total on the model."""
    kw = dict(probs=probs, K=K, D=D, T=T, Q=Q, switch_loss=switch_loss, m=m, recall=recall)
    g = range(1, (max_green or D) + 1)
    return min(((g1, g2) for g1 in g for g2 in g),
               key=lambda s: evaluate(fixed_time(*s), episodes, **kw)["queue"])


def compare(probs, episodes=1000, lam=0.0, nodes=16, refine=1, K=12, D=8, T=60, Q=8,
            switch_loss=True):
    """Solve the DP and run it and the baselines. Returns (plan, {policy name: result})."""
    kw = dict(probs=probs, K=K, D=D, T=T, Q=Q, switch_loss=switch_loss)
    plan = solve_refined(probs, lam, nodes, refine, K, D, T, Q, switch_loss)
    best_fixed = best_fixed_split(probs, K, D, T, Q, switch_loss)
    policies = {
        f"fixed-time {best_fixed[0]}/{best_fixed[1]} (best split)": fixed_time(*best_fixed),
        "actuated (presence only)": actuated(ResponseDFA(D, hold_after_switch=switch_loss)),
        "longest expected queue": longest_queue(K),
        "belief DP": lambda t, b, y, q: plan.act(t, b, q),
    }
    res = {name: evaluate(p, episodes, **kw) for name, p in policies.items()}
    base = res["belief DP"]["totals"]
    for r in res.values():
        d = r["totals"] - base
        r["vs_dp"], r["vs_dp_se"] = d.mean(), d.std(ddof=1) / np.sqrt(len(d))
    return plan, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=1000)
    ap.add_argument("--lam", type=float, default=0.0)
    ap.add_argument("--nodes", type=int, default=16)
    ap.add_argument("--refine", type=int, default=1,
                    help="rounds of re-binning on beliefs visited by the DP policy")
    ap.add_argument("-K", type=int, default=12)
    ap.add_argument("-D", type=int, default=8)
    ap.add_argument("-T", type=int, default=60)
    ap.add_argument("-Q", type=int, default=8)
    ap.add_argument("--no-switch-loss", action="store_true",
                    help="phase changes are free (the original model)")
    ap.add_argument("--heavy", action="store_true", help="heavier arrivals on all lanes")
    a = ap.parse_args()
    plan, res = compare(HEAVY_PROBS if a.heavy else DEFAULT_PROBS, a.episodes, a.lam, a.nodes,
                        a.refine, a.K, a.D, a.T, a.Q, not a.no_switch_loss)

    s0 = plan.start()
    print(f"abstraction: {[len(l.nodes) for l in plan.lanes]} nodes/lane x {plan.dfa.n} DFA "
          f"states; T={a.T} D={a.D} Q={a.Q} lam={a.lam}; {a.episodes} episodes")
    print(f"DP prediction at the start state: queue {plan.queue[s0]:.1f}, "
          f"overflow lane-steps {plan.overflow[s0]:.4f}")
    print(f"{'policy':42s} {'sum queue':>16s} {'lane-steps>=Q':>14s} {'P(any>=Q)':>10s}"
          "   vs DP (paired)")
    for name, r in res.items():
        print(f"{name:42s} {r['queue']:9.1f} ± {r['queue_se']:4.1f} {r['overflow']:14.4f} "
              f"{r['p_any']:10.4f}   {r['vs_dp']:+6.1f} ± {r['vs_dp_se']:.1f}")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 3.2), layout="constrained")
    for name, r in res.items():
        ax.plot(r["curve"], label=name, lw=2 if name == "belief DP" else 1.2)
    ax.set(xlabel="step", ylabel="mean cars at the intersection")
    ax.legend(fontsize=7, frameon=False)
    tag = ("_heavy" if a.heavy else "") + ("_free_switching" if a.no_switch_loss else "")
    out = Path(__file__).with_name(f"planner_comparison{tag}.png")
    fig.savefig(out, dpi=200)
    print(f"saved {out}")


if __name__ == "__main__":
    main()

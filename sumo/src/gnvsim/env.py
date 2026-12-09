"""Two-phase signal control of the plant through libsumo.

Each controlled signal is reduced to the two phases of the queueing model in
traffic-signal-control: phase 0 = north/south travel green, phase 1 = east/west travel
green. Left turns get a permissive green ("g"), everything else in the phase a
protected green ("G"). A phase change takes one whole control step: yellow_s of yellow
for the phase that ends, then all red.

One control step is step_s simulated seconds. After each step the environment reports,
per controlled signal and per travel direction (N, S, E, W), the number of halted
vehicles on the approach: the hidden queue. The model's sensor is "queue > 0".

libsumo holds one simulation per process, so use one PlantEnv per process.
"""
from __future__ import annotations

import csv

import libsumo
import numpy as np
import sumolib

from gnvsim.paths import PLANT_DIR, load_config
from gnvsim.sim import PLANT_NET, PLANT_WEBSTER, sumo_cmd

DIRS = ("N", "S", "E", "W")              # direction of travel
PHASE_OF = {"N": 0, "S": 0, "E": 1, "W": 1}


def _heading(lane) -> str:
    (x0, y0), (x1, y1) = lane.getShape()[-2:]
    dx, dy = x1 - x0, y1 - y0
    if abs(dx) >= abs(dy):
        return "E" if dx > 0 else "W"
    return "N" if dy > 0 else "S"


def _approach_edges(edge, reach_m: float) -> list:
    """The incoming edge plus its upstream continuation, up to reach_m or the next signal."""
    edges, length = [edge], edge.getLength()
    while length < reach_m:
        node = edges[-1].getFromNode()
        if node.getType().startswith("traffic_light"):
            break
        prev = [e for e in node.getIncoming()
                if e.getName() == edge.getName() and e.allows("passenger")]
        if len(prev) != 1:
            break
        edges.append(prev[0])
        length += prev[0].getLength()
    return edges


class Signal:
    """Static description of one controlled signal."""

    def __init__(self, net, alias: str, tls_id: str, reach_m: float):
        self.alias, self.tls_id = alias, tls_id
        tls = net.getTLS(tls_id)
        in_edges = {c[0].getEdge() for c in tls.getConnections()}
        links = {}                       # link index -> (travel direction, turn direction)
        self.lanes = {d: [] for d in DIRS}        # approach lane ids per travel direction
        self.n_stop_lanes = {d: 0 for d in DIRS}  # lanes at the stop line
        for edge in in_edges:
            d = _heading(edge.getLanes()[0])
            self.n_stop_lanes[d] += edge.getLaneNumber()
            for e in _approach_edges(edge, reach_m):
                self.lanes[d] += [ln.getID() for ln in e.getLanes()]
            for conns in edge.getOutgoing().values():
                for c in conns:
                    if c.getTLSID() == tls_id:
                        links[c.getTLLinkIndex()] = (d, c.getDirection())
        n = max(links) + 1
        self.links = {d: [i for i, v in links.items() if v[0] == d] for d in DIRS}
        self.green = []
        for phase in (0, 1):
            s = ["r"] * n
            for i, (d, turn) in links.items():
                if PHASE_OF[d] == phase:
                    s[i] = "g" if turn in ("l", "L", "t") else "G"
            self.green.append("".join(s))
        self.present = [d in {v[0] for v in links.values()} for d in DIRS]

    def yellow(self, old: int) -> str:
        return "".join("y" if c in "Gg" else "r" for c in self.green[old])


class PlantEnv:
    def __init__(self, seed: int, scale: float | None = None, extra: list[str] | None = None,
                 native: bool = False):
        """native=True leaves every signal on its Webster program and only measures."""
        self.native = native
        cfg = load_config()["plant"]
        self.step_s, self.yellow_s = cfg["step_s"], cfg["yellow_s"]
        net = sumolib.net.readNet(str(PLANT_NET))
        ids = {r["alias"]: r["tls_id"] for r in csv.DictReader(open(PLANT_DIR / "tls.csv"))}
        self.signals = {a: Signal(net, a, ids[a], cfg["approach_reach_m"])
                        for a in cfg["controlled"]}
        libsumo.start(sumo_cmd(seed, [PLANT_WEBSTER], plant=True, scale=scale, extra=extra))
        self.phase = {a: 1 for a in self.signals}          # E/W green before the first step
        for s in self.signals.values():
            if not native:
                libsumo.trafficlight.setRedYellowGreenState(s.tls_id, s.green[1])
        self._on_approach = {a: [set() for _ in DIRS] for a in self.signals}

    @property
    def time(self) -> float:
        return libsumo.simulation.getTime()

    def step(self, phases: dict[str, int] | None = None) -> dict:
        """Show the requested phase at each signal for one control step.

        Returns {alias: {"queue": halted vehicles per direction (4,),
                         "departed": vehicles that left each approach during the step (4,),
                         "served": 1 per direction if it had green for the whole step}}.
        """
        phases = phases or {}
        switching = {a: False for a in self.signals}
        for a, s in ({} if self.native else self.signals).items():
            new = phases.get(a, self.phase[a])
            switching[a] = new != self.phase[a]
            state = s.yellow(self.phase[a]) if switching[a] else s.green[new]
            libsumo.trafficlight.setRedYellowGreenState(s.tls_id, state)
            self.phase[a] = new
        for k in range(self.step_s):
            if k == self.yellow_s:
                for a, s in self.signals.items():
                    if switching[a]:
                        libsumo.trafficlight.setRedYellowGreenState(s.tls_id, "r" * len(s.green[0]))
            libsumo.simulationStep()
        out = {}
        for a, s in self.signals.items():
            queue, departed = np.zeros(4, dtype=int), np.zeros(4, dtype=int)
            for i, d in enumerate(DIRS):
                now = set()
                for ln in s.lanes[d]:
                    queue[i] += libsumo.lane.getLastStepHaltingNumber(ln)
                    now.update(libsumo.lane.getLastStepVehicleIDs(ln))
                departed[i] = len(self._on_approach[a][i] - now)
                self._on_approach[a][i] = now
            if self.native:      # green for the direction if any of its links shows green
                state = libsumo.trafficlight.getRedYellowGreenState(s.tls_id)
                served = np.array([int(any(state[i] in "Gg" and s.green[PHASE_OF[d]][i] in "Gg"
                                           for i in s.links[d])) for d in DIRS])
            else:
                served = np.array([0 if switching[a] else int(PHASE_OF[d] == self.phase[a])
                                   for d in DIRS])
            out[a] = {"queue": queue, "departed": departed, "served": served}
        return out

    def close(self) -> None:
        libsumo.close()

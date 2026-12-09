"""Backward induction on a finite belief abstraction of one intersection.

Model (one intersection of multi_simulator.TrafficNetwork, lanes N, S, E, W):
    x' = max(0, x - min(x, u) + z),   z in {-1, 0, +1} with P(-1)=alpha, P(0)=beta
    y  = [x > 0]                      stop-line presence bit
    u  : phase 0 = N/S green, phase 1 = E/W green
The step on which the phase changes is all red (switch_loss, on by default), standing
in for yellow and start-up lost time. E/W counts as green before the first step.

Abstraction. A lane belief is a pmf over queue lengths 0..K (K lumps "K or more").
The set of reachable lane beliefs is not finite, so each lane gets a small set of
representative beliefs ("nodes"): node 0 is the exact belief "empty" (the filter returns
to it whenever the sensor reads 0) and the others are averages of beliefs visited by the
exact filter, one per bin of expected queue length. A successor belief is split between
the two nodes whose means bracket its own, so its expected queue length is kept. Lanes
are independent given the signals, so the intersection's abstract state is one node per
lane, and its transition is the product of the lane transitions.

Specification. Bounded response, enforced with probability 1 by removing actions:
    G( red_p and presence_p  ->  green_p within D steps ),   p in {N/S, E/W}
together with "after a phase change, hold the new phase for at least one step". It
depends only on observations and actions, so it is a DFA with 4(D+1) states that runs
in product with the abstract state.

Objective. Over T steps, minimise
    E[ sum_t sum_lanes x ]  +  lam * E[ sum_t sum_lanes 1{x >= Q} ]
The second sum is the expected number of lane-steps spent at or above Q, which is an
upper bound on P(some queue reaches Q within T) (union bound).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product

import numpy as np

N, S, E, W = 0, 1, 2, 3
PHASES = np.array([[1, 1, 0, 0],    # phase 0: N/S green
                   [0, 0, 1, 1]])   # phase 1: E/W green
LANE_PHASE = (0, 0, 1, 1)           # the phase that serves each lane


# ======================================================================
# Exact lane model and filter (queue support truncated at K)
# ======================================================================

def lane_kernel(K: int, alpha: float, beta: float, u: int) -> np.ndarray:
    """P[x, x'] for one lane under signal u. Queues of K or more are lumped into K."""
    gamma = 1.0 - alpha - beta
    P = np.zeros((K + 1, K + 1))
    for x in range(K + 1):
        after = x - min(x, u)
        for z, p in ((-1, alpha), (0, beta), (1, gamma)):
            P[x, min(K, max(0, after + z))] += p
    return P


def filter_step(b: np.ndarray, P_u: np.ndarray, y_next: int, m: int = 1) -> np.ndarray:
    """Posterior lane belief after one step under kernel P_u and reading y_next.

    The sensor reads 1 when the queue is at least m. m = 1 is a stop-line presence
    detector; m > 1 is an advance detector m cars back from the stop line.
    """
    q = b @ P_u
    if y_next == 0:
        q[m:] = 0.0
        if q.sum() <= 0.0:   # the model gave this reading probability 0
            q[m - 1] = 1.0
    else:
        q[:m] = 0.0
        if q.sum() <= 0.0:
            q[m] = 1.0
    return q / q.sum()


def by_signal(p) -> np.ndarray:
    """Residual parameters as [[alpha, beta] on red, [alpha, beta] on green].

    Accepts one (alpha, beta) pair for both signals, or one pair per signal. The second
    form is an extension of the model: on the SUMO plant, vehicles that arrive on green
    mostly roll through without joining the queue, so arrivals depend on the signal.
    """
    p = np.asarray(p, dtype=float)
    return np.stack([p, p]) if p.ndim == 1 else p


def lane_kernels(K: int, p) -> list:
    """Lane kernels for u = 0, 1 from residual parameters in either form."""
    p = by_signal(p)
    return [lane_kernel(K, p[u][0], p[u][1], u) for u in (0, 1)]


# ======================================================================
# Lane abstraction
# ======================================================================

def explore_lane(K, p, steps, max_hold, rng, m: int = 1) -> np.ndarray:
    """Beliefs the exact filter visits on one lane under random signal holds."""
    p = by_signal(p)
    Ps = lane_kernels(K, p)
    x, b = 0, np.eye(K + 1)[0]
    u, hold = 0, 0
    seen = []
    for _ in range(steps):
        if hold == 0:
            u, hold = 1 - u, int(rng.integers(1, max_hold + 1))
        hold -= 1
        r, (alpha, beta) = rng.random(), p[u]
        z = -1 if r < alpha else (0 if r < alpha + beta else 1)
        x = min(K, max(0, x - min(x, u) + z))
        b = filter_step(b, Ps[u], int(x >= m), m)
        seen.append(b)
    return np.array(seen)


def family_nodes(beliefs: np.ndarray, k: int, anchor: np.ndarray) -> np.ndarray:
    """Up to k representative beliefs for one sensor reading, sorted by expected queue.

    The first is `anchor`, a belief the filter reaches exactly and the one with the
    smallest mean in the family. The others are averages of the visited beliefs in k - 1
    bins of expected queue length; the bins hold equal numbers of visits, so the grid is
    finest where the filter spends its time.
    """
    support = np.arange(len(anchor))
    if len(beliefs) == 0 or k <= 1:
        return np.array([anchor])
    means = beliefs @ support
    keep = means > anchor @ support + 1e-9
    rest, rmeans = beliefs[keep], means[keep]
    if len(rest) == 0:
        return np.array([anchor])
    edges = np.unique(np.quantile(rmeans, np.linspace(0, 1, k)))
    if len(edges) < 2:
        return np.array([anchor, rest.mean(0)])
    owner = np.clip(np.searchsorted(edges, rmeans, side="right") - 1, 0, len(edges) - 2)
    reps = [rest[owner == j].mean(0) for j in range(len(edges) - 1) if (owner == j).any()]
    return np.array([anchor] + reps)


@dataclass
class LaneAbstraction:
    """Finite belief model of one lane: nodes and their transitions under u = 0, 1.

    Nodes come in two families, one per sensor reading: nodes[:n_low] have all their
    mass below m (reading 0) and nodes[n_low:] at or above m (reading 1). Each family is
    sorted by expected queue length. A successor belief whose mean lies between two nodes
    of its family is split between them so that the expected queue length is kept
    (snapping to the nearest node instead makes slow queue growth disappear).
    """
    nodes: np.ndarray        # (n, K+1); nodes[0] is the point mass at 0
    kernels: list            # exact lane kernels for u = 0, 1
    m: int = 1               # the sensor reads 1 when the queue is at least m
    n_low: int = 1           # number of reading-0 nodes
    M: np.ndarray = field(init=False)      # (2, n, n) node transition matrices
    mean: np.ndarray = field(init=False)   # (n,) expected queue length

    def __post_init__(self):
        n = len(self.nodes)
        self.mean = self.nodes @ np.arange(self.nodes.shape[1])
        self.M = np.zeros((2, n, n))
        for u in (0, 1):
            for i, b in enumerate(self.nodes):
                p1 = float((b @ self.kernels[u])[self.m:].sum())
                for y, py in ((0, 1.0 - p1), (1, p1)):
                    if py > 1e-12:
                        for j, w in self.split(filter_step(b, self.kernels[u], y, self.m)):
                            self.M[u, i, j] += py * w

    def reading(self, b: np.ndarray) -> int:
        return int(b[self.m:].sum() > 0.5)

    def split(self, b: np.ndarray) -> list[tuple[int, float]]:
        """Nodes and weights that represent belief b, preserving its mean."""
        lo, hi = (self.n_low, len(self.nodes)) if self.reading(b) else (0, self.n_low)
        mean, grid = float(b @ np.arange(len(b))), self.mean[lo:hi]
        k = int(np.searchsorted(grid, mean))
        if k == 0:
            return [(lo, 1.0)]
        if k == len(grid):
            return [(hi - 1, 1.0)]
        w = (mean - grid[k - 1]) / (grid[k] - grid[k - 1])
        return [(lo + k - 1, 1.0 - w), (lo + k, w)]

    def nearest(self, b: np.ndarray) -> int:
        """Index of the node that represents belief b (closest mean within its family)."""
        lo, hi = (self.n_low, len(self.nodes)) if self.reading(b) else (0, self.n_low)
        return lo + int(np.abs(self.mean[lo:hi] - b @ np.arange(len(b))).argmin())

    def tail(self, Q: int) -> np.ndarray:
        return self.nodes[:, Q:].sum(1)


def build_lane(K, alpha, beta, n_nodes, extra_beliefs=None, seed=0,
               explore_steps=40_000, max_hold=12, green=None, m=1) -> LaneAbstraction:
    """green: optional (alpha, beta) that applies on green steps; (alpha, beta) then
    applies on red steps only. m: sensor threshold (see filter_step)."""
    p = by_signal((alpha, beta) if green is None else ((alpha, beta), tuple(green)))
    rng = np.random.default_rng(seed)
    data = explore_lane(K, p, explore_steps, max_hold, rng, m).reshape(-1, K + 1)
    if extra_beliefs is not None and len(extra_beliefs):
        data = np.vstack([data, np.asarray(extra_beliefs).reshape(-1, K + 1)])
    high = data[:, m:].sum(1) > 0.5
    # Reading 0 with m = 1 is always the point mass at 0. For m > 1 half of the nodes go
    # to the reading-0 family. The first reading of 1 is always exactly m cars.
    k_low = 1 if m == 1 else max(2, n_nodes // 2)
    low = family_nodes(data[~high], k_low, np.eye(K + 1)[0])
    if m > 1:   # close the reading-0 family with "m - 1 cars", so that no mean is clamped
        low = np.vstack([low[low @ np.arange(K + 1) < m - 1 - 1e-6], np.eye(K + 1)[m - 1]])
    top = family_nodes(data[high], n_nodes - len(low), np.eye(K + 1)[m])
    return LaneAbstraction(np.vstack([low, top]), lane_kernels(K, p), m, len(low))


# ======================================================================
# Specification DFA: bounded response
# ======================================================================

class ResponseDFA:
    """State (j, r, c): phase r is red and has shown presence for c consecutive steps;
    j = 1 right after a phase change.

    step() returns -1 when an action would leave a waiting phase red for more than D
    consecutive steps. With hold_after_switch it also returns -1 for changing phase
    again on the step right after a change. Without that rule, and with a lost step at
    every change, flipping back and forth would keep both phases red for ever while each
    was nominally "given green" in time. With it, a waiting phase is actually served
    within D + 1 steps (D of red, then the change step).
    """

    def __init__(self, D: int, hold_after_switch: bool = True):
        if D < 2:
            raise ValueError("D must be at least 2")
        self.D, self.hold = D, hold_after_switch
        self.base = 2 * (D + 1)
        self.n, self.initial = self.base * (2 if hold_after_switch else 1), 0

    def step(self, q: int, presence: tuple[int, int], phase: int) -> int:
        j, rc = divmod(q, self.base)
        r, c = divmod(rc, self.D + 1)
        red = 1 - phase
        if j and red != r:
            return -1
        c = (c + 1 if red == r else 1) if presence[red] else 0
        if c > self.D:
            return -1
        return int(self.hold and red != r) * self.base + red * (self.D + 1) + c

    def green(self, q: int) -> int:
        """The phase that was green on the previous step."""
        return 1 - (q % self.base) // (self.D + 1)

    def allowed(self, q: int, presence: tuple[int, int]) -> list[int]:
        return [u for u in (0, 1) if self.step(q, presence, u) >= 0]


def phase_presence(y) -> tuple[int, int]:
    return int(y[N] or y[S]), int(y[E] or y[W])


# ======================================================================
# Backward induction on (lane nodes) x (DFA state)
# ======================================================================

@dataclass
class Plan:
    lanes: list              # four LaneAbstraction
    dfa: ResponseDFA
    T: int
    Q: int
    lam: float
    switch_loss: bool
    policy: np.ndarray       # (T, n0, n1, n2, n3, nq) int8: phase to show
    value: np.ndarray        # (n0, n1, n2, n3, nq) optimal objective from t = 0
    queue: np.ndarray        # same shape: E[sum of queue lengths] under the policy
    overflow: np.ndarray     # same shape: E[lane-steps at or above Q] under the policy

    def first_step(self) -> "Plan":
        """A copy that keeps only the policy for t = 0, for receding-horizon use."""
        return Plan(self.lanes, self.dfa, 1, self.Q, self.lam, self.switch_loss,
                    self.policy[:1].copy(), self.value, self.queue, self.overflow)

    def start(self) -> tuple:
        return (0, 0, 0, 0, self.dfa.initial)

    def act(self, t: int, beliefs, q: int) -> int:
        idx = tuple(lane.nearest(b) for lane, b in zip(self.lanes, beliefs))
        return int(self.policy[min(t, self.T - 1)][idx + (q,)])


def _expect(V: np.ndarray, lanes, signals) -> np.ndarray:
    """E[V(next nodes, q)] for every current node tuple (q untouched)."""
    for axis, lane in enumerate(lanes):
        M = lane.M[signals[axis]]
        V = np.moveaxis(np.tensordot(M, V, axes=(1, axis)), 0, axis)
    return V


def solve(lanes, dfa: ResponseDFA, T: int, Q: int, lam: float, switch_loss: bool = True,
          recall: bool = False) -> Plan:
    """switch_loss: the step on which the phase changes serves nobody (all red).
    recall: the automaton treats every phase as always waiting, so no phase stays red
    for more than D steps whether or not its detector is on."""
    shape = tuple(len(l.nodes) for l in lanes) + (dfa.n,)
    grids = np.ix_(*[np.arange(s) for s in shape[:4]])
    queue_cost = sum(l.mean[g] for l, g in zip(lanes, grids))[..., None]
    over_cost = sum(l.tail(Q)[g] for l, g in zip(lanes, grids))[..., None]
    stage = np.broadcast_to(queue_cost + lam * over_cost, shape)

    # qmap[u][pattern] -> next DFA state for each q (or -1); pattern = lane presence bits
    blocks = []
    for bits in product((0, 1), repeat=4):
        sl = tuple(slice(l.n_low, None) if b else slice(0, l.n_low) for l, b in zip(lanes, bits))
        pres = (1, 1) if recall else phase_presence(bits)
        nxt = np.array([[dfa.step(q, pres, u) for q in range(dfa.n)]
                        for u in (0, 1)])
        blocks.append((sl, nxt))
    held = np.array([[dfa.green(q) == u for q in range(dfa.n)] for u in (0, 1)])

    def backup(V):
        """Q-values (2, *shape): expectation of V at the successor, inf if forbidden."""
        out = np.full((2,) + shape, np.inf)
        for u in (0, 1):
            served = _expect(V, lanes, PHASES[u])
            lost = _expect(V, lanes, (0, 0, 0, 0)) if switch_loss else served
            for sl, nxt in blocks:
                for G, sel in ((served, held[u]), (lost, ~held[u])):
                    ok = (nxt[u] >= 0) & sel
                    out[u][sl + (ok,)] = G[sl][..., nxt[u][ok]]
        return out

    V = stage.copy()
    Vq, Vo = np.broadcast_to(queue_cost, shape).copy(), np.broadcast_to(over_cost, shape).copy()
    policy = np.zeros((T,) + shape, dtype=np.int8)
    for t in range(T - 1, -1, -1):
        Qv = backup(V)
        best = Qv.argmin(0)
        policy[t] = best
        V = stage + np.take_along_axis(Qv, best[None], 0)[0]
        V[~np.isfinite(V)] = 1e12     # automaton states with no allowed action (unreachable)
        # the two cost components under the chosen policy
        pick = best[None]
        for arr, cost in ((Vq, queue_cost), (Vo, over_cost)):
            Qc = np.nan_to_num(backup(arr), posinf=0.0)
            arr[...] = cost + np.take_along_axis(Qc, pick, 0)[0]
    return Plan(lanes, dfa, T, Q, lam, switch_loss, policy, V, Vq, Vo)


def build_and_solve(probs, K=12, n_nodes=16, D=8, T=60, Q=8, lam=0.0, extra=None, seed=0,
                    switch_loss=True, m=1, recall=False) -> Plan:
    """probs: (alpha, beta) per lane in N, S, E, W order, shape (4, 2); or one pair per
    signal per lane, shape (4, 2, 2) indexed [lane][u] (see by_signal)."""
    probs = [by_signal(p) for p in np.asarray(probs, dtype=float)]
    keys = [tuple(p.ravel()) + (LANE_PHASE[i],) for i, p in enumerate(probs)]
    cache, lanes = {}, []
    for i, p in enumerate(probs):
        if keys[i] not in cache:
            ex = None if extra is None else np.vstack(
                [np.asarray(extra[j]).reshape(-1, K + 1) for j in range(4) if keys[j] == keys[i]])
            cache[keys[i]] = build_lane(K, *p[0], n_nodes, ex, seed, green=p[1], m=m)
        lanes.append(cache[keys[i]])
    return solve(lanes, ResponseDFA(D, hold_after_switch=switch_loss), T, Q, lam, switch_loss,
                 recall)

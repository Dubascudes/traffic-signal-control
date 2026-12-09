"""python -m pytest test_belief_planner.py"""
from itertools import product

import numpy as np

from belief_planner import (PHASES, ResponseDFA, build_lane, filter_step, lane_kernel,
                            phase_presence, solve)
from multi_simulator import TrafficNetwork


def test_filter_matches_simulator_filter():
    """The truncated filter equals TrafficNetwork.belief_update while no mass reaches K."""
    K, probs = 40, np.array([[0.1, 0.6], [0.0, 0.7], [0.2, 0.7], [0.05, 0.75]])
    net = TrafficNetwork(1, 1, np.zeros((1, 1, 4), dtype=int), probs[None, None], seed=3)
    kernels = [[lane_kernel(K, a, b, u) for u in (0, 1)] for a, b in probs]
    mine = [np.eye(K + 1)[0] for _ in range(4)]
    theirs = np.empty((1, 1, 4), dtype=object)
    for lane in np.ndindex(theirs.shape):
        theirs[lane] = [1.0]
    y = net.sense()
    rng = np.random.default_rng(0)
    for _ in range(30):
        u = PHASES[rng.integers(2)]
        net.forward(u[None, None])
        y_next = net.sense()
        theirs = net.belief_update(theirs, y, u[None, None], y_next)
        mine = [filter_step(b, kernels[i][u[i]], int(y_next[0, 0, i])) for i, b in enumerate(mine)]
        y = y_next
        for i in range(4):
            ref = np.zeros(K + 1)
            ref[:len(theirs[0, 0, i])] = theirs[0, 0, i]
            assert np.allclose(mine[i], ref)


def test_dfa_counts_red_presence_and_always_leaves_an_action():
    dfa = ResponseDFA(3)
    q = dfa.initial
    for _ in range(3):                      # N/S waits on red for D steps: allowed
        q = dfa.step(q, (1, 1), 1)
        assert q >= 0
    assert dfa.step(q, (1, 1), 1) == -1     # a fourth step is a violation
    assert dfa.step(q, (0, 1), 1) >= 0      # ... unless N/S is empty
    q = dfa.step(q, (1, 1), 0)              # change to N/S
    assert dfa.step(q, (1, 1), 1) == -1     # changing straight back is not allowed
    assert dfa.step(dfa.step(q, (1, 1), 0), (1, 1), 1) >= 0
    seen, todo = {dfa.initial}, [dfa.initial]
    while todo:                             # every reachable state has an allowed action
        q = todo.pop()
        for pres in product((0, 1), repeat=2):
            assert dfa.allowed(q, pres)
            for u in dfa.allowed(q, pres):
                nxt = dfa.step(q, pres, u)
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)


def test_lane_abstraction_is_stochastic_and_keeps_the_mean():
    lane = build_lane(12, 0.0, 0.65, 12, explore_steps=5000)
    assert np.allclose(lane.M.sum(2), 1.0)
    assert np.all(np.diff(lane.mean) > 0)
    b = 0.5 * lane.nodes[3] + 0.5 * lane.nodes[4]
    assert np.isclose(sum(w * lane.mean[j] for j, w in lane.split(b)), b @ np.arange(13))


def test_backward_induction_matches_exhaustive_search():
    """On a tiny abstraction the DP value equals brute-force expectimax."""
    lanes = [build_lane(6, a, 0.6, 4, explore_steps=3000) for a in (0.0, 0.0, 0.1, 0.1)]
    T, Q, lam = 4, 4, 3.0
    for loss in (False, True):
        dfa = ResponseDFA(2, hold_after_switch=loss)
        plan = solve(lanes, dfa, T, Q, lam, switch_loss=loss)

        def cost(nodes):
            return sum(l.mean[i] + lam * l.tail(Q)[i] for l, i in zip(lanes, nodes))

        def best(t, nodes, q):
            if t == T:
                return cost(nodes)
            pres = phase_presence([int(i > 0) for i in nodes])
            vals = []
            for u in dfa.allowed(q, pres):
                sig = (0, 0, 0, 0) if loss and u != dfa.green(q) else PHASES[u]
                q2, v = dfa.step(q, pres, u), 0.0
                for nxt in product(*[np.nonzero(l.M[s][i])[0] for l, s, i in zip(lanes, sig, nodes)]):
                    p = np.prod([l.M[s][i, j] for l, s, i, j in zip(lanes, sig, nodes, nxt)])
                    v += p * best(t + 1, nxt, q2)
                vals.append(v)
            return cost(nodes) + min(vals)

        assert np.isclose(plan.value[plan.start()], best(0, (0, 0, 0, 0), dfa.initial))
        assert np.isclose(plan.value[plan.start()],
                          plan.queue[plan.start()] + lam * plan.overflow[plan.start()])

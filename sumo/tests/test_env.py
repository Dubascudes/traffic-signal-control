"""The two-phase control environment on the plant."""
import numpy as np
import pytest

from gnvsim.sim import PLANT_NET

pytestmark = pytest.mark.skipif(not PLANT_NET.exists(), reason="run `make plant` first")


def test_env_phases_never_conflict_and_report_queues():
    from gnvsim.env import DIRS, PHASE_OF, PlantEnv   # libsumo: one simulation per process
    env = PlantEnv(seed=1)
    try:
        for s in env.signals.values():
            g0, g1 = s.green
            assert len(g0) == len(g1)
            assert not any(a in "Gg" and b in "Gg" for a, b in zip(g0, g1))
            for d in DIRS:                      # every link of a direction is green in its phase
                assert all(s.green[PHASE_OF[d]][i] in "Gg" for i in s.links[d])
        seen_queue = False
        for k in range(60):
            phase = {a: (k // 6) % 2 for a in env.signals}
            obs = env.step(phase)
            for a, o in obs.items():
                switched = k > 0 and k % 6 == 0
                want = np.array([0 if switched else int(PHASE_OF[d] == phase[a]) for d in DIRS])
                if k > 0:
                    assert (o["served"] == want).all()
                assert o["queue"].shape == (4,) and (o["queue"] >= 0).all()
                seen_queue |= bool(o["queue"].any())
        assert seen_queue
        assert env.time == 60 * env.step_s
    finally:
        env.close()

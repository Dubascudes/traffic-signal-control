"""Run a signal policy and export an interactive replay of the network beliefs."""

from __future__ import annotations

import json
from collections.abc import Callable
from math import ceil, fsum
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from multi_simulator import TrafficNetwork


def _frame(belief: np.ndarray, signals: np.ndarray | None = None) -> dict:
    pmfs = [np.trim_zeros(np.asarray(pmf, dtype=float), "b").tolist() for pmf in belief.flat]
    return {
        "pmfs": pmfs,
        "means": [fsum(k * p for k, p in enumerate(pmf)) for pmf in pmfs],
        "signals": None if signals is None else signals.astype(int).ravel().tolist(),
    }


def write_network_visualization(
    network: TrafficNetwork,
    initial_belief: np.ndarray,
    policy: Callable[[int, np.ndarray, np.ndarray], np.ndarray],
    steps: int,
    *,
    output: str | Path | None = None,
) -> Path:
    """Advance ``network`` under ``policy`` and save the replay as standalone HTML.

    ``initial_belief`` is the simulator's (n, m, 4) object array of queue-length
    PMFs, conditioned on the initial observation. Each call to
    ``policy(t, belief, observation)`` receives the current beliefs and binary
    sensor readings and returns an (n, m, 4) array of binary green lights in
    N, S, E, W order. The callback can keep its own state between steps and
    should treat the belief and observation arrays as read-only.
    """
    if steps < 0:
        raise ValueError("steps must be nonnegative")
    shape = (network.n, network.m, 4)
    if initial_belief.shape != shape:
        raise ValueError(f"initial_belief must have shape {shape}, got {initial_belief.shape}")
    if not network.n or not network.m:
        raise ValueError("The network must contain at least one intersection.")

    template = Path(__file__).with_name("network_visualization.html").read_text(encoding="utf-8")
    output = Path(output) if output is not None else Path(__file__).with_name("network_beliefs.html")
    belief = initial_belief
    observation = network.sense()
    frames = [_frame(belief)]
    for t in range(steps):
        signals = np.asarray(policy(t, belief, observation))
        network.forward(signals)
        next_observation = network.sense()
        belief = network.belief_update(belief, observation, signals, next_observation)
        observation = next_observation
        frames.append(_frame(belief, signals))

    scale_max = max(1, ceil(max(max(frame["means"]) for frame in frames)))
    data = json.dumps(
        {"rows": int(network.n), "columns": int(network.m), "frames": frames, "scaleMax": scale_max},
        allow_nan=False,
        separators=(",", ":"),
    )
    output.write_text(template.replace("__NETWORK_DATA__", data), encoding="utf-8")
    return output

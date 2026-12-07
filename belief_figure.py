"""Matplotlib figure for the intersection's queue-length beliefs."""

from pathlib import Path

import numpy as np
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter


def write_belief_figure(history, signals):
    """Save one posterior probability heatmap per direction in N/S/E/W order."""
    queue_bins = max(len(pmf) for beliefs in history for pmf in beliefs)
    figure = Figure(figsize=(9.5, 6.2), layout="constrained")
    axes = figure.subplots(2, 2, sharex=True, sharey=True)

    directions = ("North", "South", "East", "West")
    for direction_index, (axis, direction, signal) in enumerate(
        zip(axes.flat, directions, signals, strict=True)
    ):
        probabilities = np.zeros((queue_bins, len(history)))
        for step, beliefs in enumerate(history):
            pmf = beliefs[direction_index]
            probabilities[:len(pmf), step] = pmf

        image = axis.imshow(
            probabilities, origin="lower", aspect="auto", interpolation="nearest",
            cmap="Blues", vmin=0, vmax=1,
        )
        axis.set_title(f"{direction}", loc="left", fontweight="bold")

    axes[1, 0].set_xticks(range(len(history)))
    axes[0, 0].set_yticks(range(queue_bins))
    figure.suptitle("Queue-length beliefs under the static policy", fontweight="bold")
    figure.supxlabel("Simulation step")
    figure.supylabel("Queue length (vehicles)")
    figure.colorbar(
        image, ax=axes, label="Belief probability",
        ticks=[0, 0.25, 0.5, 0.75, 1], format=PercentFormatter(xmax=1),
    )

    output = Path(__file__).with_name("belief_distributions.png")
    figure.savefig(output, dpi=180)
    return output

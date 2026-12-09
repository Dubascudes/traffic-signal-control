"""Publication figure of the network, sized for one IEEE column (3.5 in wide).

Outputs build/network/network_paper.pdf (vector, TrueType fonts) and network_paper.png
(300 dpi). Needs tls.csv from tls_report.py and boundary.geojson from build_boundary.py.

LaTeX:  \\includegraphics[width=\\columnwidth]{network_paper.pdf}
"""
from __future__ import annotations

import csv
import sys

from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D

from gnvsim.figstyle import (C, DASH, HALO, MAJOR, draw_boundary, load_net, map_axes,
                             save, scale_and_north)
from gnvsim.paths import NET_DIR, load_config


def main() -> int:
    cfg = load_config()
    net = load_net()
    tls = list(csv.DictReader(open(NET_DIR / "tls.csv")))
    cor = [t for t in tls if t["on_corridor"] == "True"]
    oth = [t for t in tls if t["on_corridor"] != "True"]
    cx0 = min(float(t["x"]) for t in cor) - 40
    cx1 = max(float(t["x"]) for t in cor) + 40
    road = cfg["corridor"]["road_name"]

    minor, major, corridor = [], [], []
    for e in net.getEdges():
        shp = e.getShape()
        if e.getName() == road and cx0 <= shp[len(shp) // 2][0] <= cx1:
            corridor.append(shp)
        elif e.getType() in MAJOR:
            major.append(shp)
        else:
            minor.append(shp)

    fig, ax = map_axes(net)
    ax.add_collection(LineCollection(minor, colors=C["minor"], linewidths=0.25, zorder=1,
                                     capstyle="round"))
    ax.add_collection(LineCollection(major, colors=C["major"], linewidths=0.6, zorder=2,
                                     capstyle="round"))
    draw_boundary(ax, net)
    ax.add_collection(LineCollection(corridor, colors=C["corridor"], linewidths=1.6,
                                     zorder=4, capstyle="round"))
    ax.scatter([float(t["x"]) for t in oth], [float(t["y"]) for t in oth], s=3.5,
               color=C["signal"], lw=0, zorder=5)
    ax.scatter([float(t["x"]) for t in cor], [float(t["y"]) for t in cor], s=9,
               color=C["corridor"], edgecolor="white", lw=0.4, zorder=6)

    ux = (cx0 + cx1) / 2
    uy = sum(float(t["y"]) for t in cor) / len(cor)
    ax.annotate("W University Ave\n(U1–U8)", xy=(ux, uy + 60), xytext=(ux - 1000, uy + 850),
                ha="center", va="bottom", fontsize=7, color=C["corridor"],
                path_effects=HALO, zorder=8,
                arrowprops=dict(arrowstyle="-", color=C["corridor"], lw=0.5,
                                shrinkA=1, shrinkB=2))

    handles = [
        Line2D([], [], color=C["major"], lw=0.8, label="arterial"),
        Line2D([], [], color=C["minor"], lw=0.8, label="local street"),
        Line2D([], [], color=C["boundary"], lw=0.8, ls=DASH, label="boundary"),
        Line2D([], [], ls="", marker="o", ms=2.6, mfc=C["signal"], mec="none",
               label=f"signal ({len(oth)})"),
        Line2D([], [], ls="", marker="o", ms=3.6, mfc=C["corridor"], mec="white", mew=0.4,
               label=f"corridor signal ({len(cor)})"),
    ]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 0.13), frameon=False,
              handlelength=1.6, handletextpad=0.5, borderaxespad=0.3, labelspacing=0.3)
    scale_and_north(ax)
    print(f"[plot_network_paper] {save(fig, 'network_paper')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

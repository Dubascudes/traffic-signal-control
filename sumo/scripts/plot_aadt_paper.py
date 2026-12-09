"""Publication map of FDOT AADT counts over the study area, one IEEE column wide.

Draws every FDOT AADT count segment inside the study-area polygon (clipped to it) over
the SUMO network, binned into five volume classes (one-hue blue ramp + increasing
width, so classes also separate in greyscale print). Roadways listed in
fdot.aadt_exclude_roadways (the I-75 mainline, which is not modelled) are left out.

Outputs build/network/aadt_paper.{pdf,png} and aadt_segments.csv (the plotted data).
"""
from __future__ import annotations

import csv
import sys

import numpy as np
import pyproj
import shapefile
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from shapely import wkt
from shapely.geometry import LineString

from gnvsim.figstyle import (C, DASH, HALO, MAJOR, draw_boundary, load_net, map_axes,
                             save, scale_and_north)
from gnvsim.paths import NET_DIR, RAW, load_config

# (upper bound exclusive, label, colour = blue ramp steps 250/350/450/550/700, width pt)
CLASSES = [
    (5_000, "< 5k", "#86b6ef", 0.7),
    (10_000, "5–10k", "#5598e7", 1.0),
    (20_000, "10–20k", "#2a78d6", 1.35),
    (30_000, "20–30k", "#1c5cab", 1.7),
    (float("inf"), "≥ 30k", "#0d366b", 2.1),
]


def cls_of(aadt: float) -> int:
    return next(i for i, (ub, *_rest) in enumerate(CLASSES) if aadt < ub)


def main() -> int:
    cfg = load_config()
    exclude = set(cfg["fdot"].get("aadt_exclude_roadways", []))
    area = wkt.loads((NET_DIR / "boundary_utm.wkt").read_text())  # EPSG:26917 like FDOT
    net = load_net()
    to_ll = pyproj.Transformer.from_crs(26917, 4326, always_xy=True)

    r = shapefile.Reader(str(RAW / "fdot" / "aadt" / "aadt.shp"))
    minx, miny, maxx, maxy = area.bounds
    segs = []  # (class, aadt, [xy...], record)
    for sh, rec in zip(r.shapes(), r.records()):
        if len(sh.points) < 2 or sh.bbox[2] < minx or sh.bbox[0] > maxx \
                or sh.bbox[3] < miny or sh.bbox[1] > maxy:
            continue
        d = rec.as_dict()
        if d["ROADWAY"] in exclude:
            continue
        clip = LineString(sh.points).intersection(area)
        if clip.is_empty:
            continue
        parts = getattr(clip, "geoms", [clip])
        for g in parts:
            if g.geom_type != "LineString" or g.length < 20:
                continue
            xs, ys = np.asarray(g.coords).T
            lon, lat = to_ll.transform(xs, ys)
            xy = [net.convertLonLat2XY(lo, la) for lo, la in zip(lon, lat)]
            segs.append((cls_of(d["AADT"]), d["AADT"], xy, d, g.length))

    with open(NET_DIR / "aadt_segments.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["roadway", "desc_from", "desc_to", "year", "aadt", "k_pct", "d_pct",
                    "aadt_flag", "clipped_len_m"])
        for _c, a, _xy, d, ln in sorted(segs, key=lambda s: (s[3]["ROADWAY"], s[3]["BEGIN_POST"])):
            w.writerow([d["ROADWAY"], d["DESC_FRM"], d["DESC_TO"], d["YEAR_"], a,
                        d["KFCTR"], d["DFCTR"], d["AADTFLG"], round(ln)])

    # ---- figure
    fig, ax = map_axes(net)
    minor, major = [], []
    for e in net.getEdges():
        (major if e.getType() in MAJOR else minor).append(e.getShape())
    ax.add_collection(LineCollection(minor, colors=C["context"], linewidths=0.25, zorder=1))
    ax.add_collection(LineCollection(major, colors="#c8c8c8", linewidths=0.45, zorder=1))
    draw_boundary(ax, net)
    for k, (_ub, _lab, col, lw) in enumerate(CLASSES):  # heavier classes drawn on top
        lines = [s[2] for s in segs if s[0] == k]
        ax.add_collection(LineCollection(lines, colors=col, linewidths=lw, zorder=4 + k,
                                         capstyle="round", joinstyle="round"))

    # corridor bracket: thin rule just north of University Ave between U1 and U8
    tls = [t for t in csv.DictReader(open(NET_DIR / "tls.csv")) if t["on_corridor"] == "True"]
    x0 = min(float(t["x"]) for t in tls)
    x1 = max(float(t["x"]) for t in tls)
    yb = max(float(t["y"]) for t in tls) + 230
    ax.plot([x0, x0, x1, x1], [yb - 90, yb, yb, yb - 90], color=C["text"], lw=0.5, zorder=9)
    cor = [s for s in segs if s[3]["ROADWAY"] == cfg["corridor"].get("fdot_roadway", "26070000")
           and x0 - 50 <= np.mean([p[0] for p in s[2]]) <= x1 + 50]
    rng = (f"{min(s[1] for s in cor)/1000:.1f}–{max(s[1] for s in cor)/1000:.1f}k veh/day"
           if cor else "")
    ax.text((x0 + x1) / 2, yb + 70, f"study corridor (U1–U8)\n{rng}", ha="center",
            va="bottom", fontsize=6.5, color=C["text"], path_effects=HALO, zorder=10,
            linespacing=1.1)

    # one direct label: the busiest segment
    top = max(segs, key=lambda s: s[1])
    tx, ty = top[2][len(top[2]) // 2]
    ax.annotate(f"Archer Rd\n{top[1]:,}", xy=(tx, ty), xytext=(tx + 600, ty - 700), fontsize=6.5,
                color=C["text"], ha="left", va="top", path_effects=HALO, zorder=10,
                arrowprops=dict(arrowstyle="-", color=C["text"], lw=0.4, shrinkA=1,
                                shrinkB=1.5))

    handles = [Line2D([], [], color=col, lw=lw, solid_capstyle="round", label=lab)
               for _ub, lab, col, lw in CLASSES]
    handles.append(Line2D([], [], color="#c8c8c8", lw=0.6, label="no FDOT count"))
    leg = ax.legend(handles=handles, title="AADT (veh/day)", loc="lower left",
                    bbox_to_anchor=(0.0, 0.11), frameon=False, handlelength=1.5,
                    handletextpad=0.5, borderaxespad=0.3, labelspacing=0.25)
    leg._legend_box.align = "left"
    scale_and_north(ax)
    print(f"[plot_aadt_paper] {len(segs)} count segments; corridor {rng}; "
          f"max {top[1]:,} ({top[3]['DESC_FRM']} -> {top[3]['DESC_TO']})")
    print(f"[plot_aadt_paper] {save(fig, 'aadt_paper')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

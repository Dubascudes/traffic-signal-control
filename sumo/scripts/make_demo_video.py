"""Short demo video of the simulation: city overview + University Ave corridor zoom.

    python scripts/make_demo_video.py [--begin 300] [--seconds 480] [--scale 0.7] [--fps 24]

Runs SUMO (libsumo, Webster signal plans) and records vehicle positions/speeds and the
corridor signal states each second, then renders outputs/demo/gnv_demo.mp4 with ffmpeg.
"""
from __future__ import annotations

import argparse
import csv
import shutil
import sys

import libsumo
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.animation import FFMpegWriter  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402

from gnvsim.figstyle import MAJOR, boundary_xy, load_net  # noqa: E402
from gnvsim.paths import NET_DIR, OUT  # noqa: E402
from gnvsim.sim import WEBSTER, sumo_cmd  # noqa: E402

BG, ROAD, ROAD_MAJ, TXT = "#0e1116", "#2b323d", "#4a5565", "#e6e9ee"
SIG = {"G": "#35d06b", "g": "#35d06b", "y": "#ffd23f", "Y": "#ffd23f", "r": "#ff4d4d",
       "u": "#ff9f43", "s": "#ff4d4d", "o": "#888888", "O": "#888888"}


def record(args):
    libsumo.start(sumo_cmd(args.seed, [WEBSTER], extra=["--scale", str(args.scale)]))
    tls = [t for t in csv.DictReader(open(NET_DIR / "tls.csv")) if t["on_corridor"] == "True"]
    stop = {}  # tls id -> list of (link index, stop-line segment)
    for t in tls:
        segs, seen = [], set()
        for i, links in enumerate(libsumo.trafficlight.getControlledLinks(t["tls_id"])):
            if not links or links[0][0] in seen:
                continue
            seen.add(links[0][0])
            shp = libsumo.lane.getShape(links[0][0])
            (x0, y0), (x1, y1) = shp[-2], shp[-1]
            d = np.hypot(x1 - x0, y1 - y0) or 1.0
            L = min(14.0, d)
            segs.append((i, [(x1 - (x1 - x0) / d * L, y1 - (y1 - y0) / d * L), (x1, y1)]))
        stop[t["tls_id"]] = segs
    frames = []
    while libsumo.simulation.getTime() < args.begin:
        libsumo.simulationStep()
    for _ in range(args.seconds):
        libsumo.simulationStep()
        ids = libsumo.vehicle.getIDList()
        pos = np.array([libsumo.vehicle.getPosition(v) for v in ids], dtype=np.float32)
        spd = np.array([libsumo.vehicle.getSpeed(v) for v in ids], dtype=np.float32)
        states = {k: libsumo.trafficlight.getRedYellowGreenState(k) for k in stop}
        frames.append((libsumo.simulation.getTime(), pos.reshape(-1, 2), spd, states))
    libsumo.close()
    return tls, stop, frames


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--begin", type=int, default=600)
    ap.add_argument("--seconds", type=int, default=480)
    ap.add_argument("--scale", type=float, default=0.7)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    print("[demo] simulating ...", flush=True)
    tls, stop, frames = record(args)
    net = load_net()
    minor, major = [], []
    for e in net.getEdges():
        (major if e.getType() in MAJOR else minor).append(e.getShape())
    bx, by = boundary_xy(net)

    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TXT})
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor=BG)
    ax_c = fig.add_axes([0.01, 0.36, 0.60, 0.62])    # city
    ax_z = fig.add_axes([0.01, 0.015, 0.98, 0.315])  # corridor zoom
    for ax in (ax_c, ax_z):
        ax.set_facecolor(BG)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.add_collection(LineCollection(minor, colors=ROAD, linewidths=0.6, zorder=1))
        ax.add_collection(LineCollection(major, colors=ROAD_MAJ, linewidths=1.3, zorder=2))
    ax_c.set_xlim(min(bx) - 300, max(bx) + 300)
    ax_c.set_ylim(min(by) - 300, max(by) + 300)
    ux = [float(t["x"]) for t in tls]
    uy = float(np.mean([float(t["y"]) for t in tls]))
    zx0, zx1 = sorted(ux)[1] - 170, max(ux) + 170  # U2..U8; U1 is 1.8 km further west
    zh = (zx1 - zx0) * (0.315 * 10.8) / (0.98 * 19.2)
    ax_z.set_xlim(zx0, zx1)
    ax_z.set_ylim(uy - zh / 2, uy + zh / 2)
    ax_z.collections[0].set_linewidths(2.0)
    ax_z.collections[1].set_linewidths(5.0)
    # zoom rectangle on the city map
    ax_c.plot([zx0, zx1, zx1, zx0, zx0], [uy - zh / 2, uy - zh / 2, uy + zh / 2, uy + zh / 2,
                                          uy - zh / 2], color="#5aa9ff", lw=1.4)
    for t in tls:
        if float(t["x"]) > zx0:
            ax_z.text(float(t["x"]), uy + zh / 2 - (12 if int(t["alias"][1]) % 2 else 38), f"{t['alias']}  {t['name'].split('@')[1].split('/')[0].strip()}",
                  ha="center", va="top", fontsize=12, color=TXT)

    cmap = plt.get_cmap("RdYlGn")
    kw = dict(c=[], cmap=cmap, vmin=0, vmax=14, linewidths=0, zorder=4)
    sc_c = ax_c.scatter([], [], s=9, **kw)
    sc_z = ax_z.scatter([], [], s=70, edgecolors="#0e1116", **{**kw, "linewidths": 0.4})
    seg_list = [s for k in stop for _i, s in stop[k]]
    sig = LineCollection(seg_list, linewidths=5, capstyle="butt", zorder=5)
    ax_z.add_collection(sig)

    fig.text(0.64, 0.90, "Central Gainesville, FL", fontsize=34, weight="bold")
    fig.text(0.64, 0.855, "SUMO microsimulation testbed", fontsize=20, color="#9aa4b2")
    info = fig.text(0.64, 0.60, "", fontsize=19, linespacing=1.9, family="DejaVu Sans Mono")
    fig.text(0.64, 0.47, f"{len(net.getEdges()):,} road edges · 131 signals · 54 km²\n"
             "network: OpenStreetMap    demand: FDOT 2025 counts\n"
             "signal plans: Webster fixed-time", fontsize=13.5, color="#9aa4b2",
             linespacing=1.7)
    cax = fig.add_axes([0.64, 0.415, 0.22, 0.012])
    cb = fig.colorbar(sc_c, cax=cax, orientation="horizontal")
    cb.set_ticks([0, 7, 14])
    cb.set_ticklabels(["stopped", "", "50 km/h+"])
    cb.ax.tick_params(colors=TXT, labelsize=12, length=0)
    cb.outline.set_visible(False)
    fig.text(0.012, 0.335, "W University Ave at the UF campus: corridor signals U2–U8 (U1, 34th St, is west of this view)",
             fontsize=15, color="#5aa9ff", va="bottom")

    out = OUT / "demo"
    out.mkdir(parents=True, exist_ok=True)
    if shutil.which("ffmpeg", path="/usr/bin"):  # distro build has libx264; conda's may not
        plt.rcParams["animation.ffmpeg_path"] = "/usr/bin/ffmpeg"
    writer = FFMpegWriter(fps=args.fps, codec="libx264",
                          extra_args=["-pix_fmt", "yuv420p", "-crf", "20"])
    print(f"[demo] rendering {len(frames)} frames ...", flush=True)
    with writer.saving(fig, str(out / "gnv_demo.mp4"), dpi=100):
        for k, (t, pos, spd, states) in enumerate(frames):
            sc_c.set_offsets(pos)
            sc_c.set_array(spd)
            m = (pos[:, 0] > zx0) & (pos[:, 0] < zx1) & (np.abs(pos[:, 1] - uy) < zh / 2)
            sc_z.set_offsets(pos[m])
            sc_z.set_array(spd[m])
            sig.set_colors([SIG.get(states[tid][i], "#888888") for tid in stop
                            for i, _s in stop[tid]])
            info.set_text(f"sim time   {int(t) // 60:02d}:{int(t) % 60:02d}\n"
                          f"vehicles   {len(spd):,}\n"
                          f"mean speed {spd.mean() * 3.6:4.1f} km/h")
            writer.grab_frame(facecolor=BG)
            if k == len(frames) // 2:
                fig.savefig(out / "gnv_demo_frame.png", facecolor=BG)
    print(f"[demo] {out / 'gnv_demo.mp4'} ({len(frames) / args.fps:.0f} s at {args.fps} fps, "
          f"{args.seconds} s simulated)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

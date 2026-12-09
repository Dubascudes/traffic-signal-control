"""Shared style for the one-column (IEEE, 3.5 in) paper map figures.

Every map figure uses the same frame (study-area extent, equal aspect, no axes), fonts,
boundary styling, scale bar and north arrow, so the figures read as one set.
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import sumolib  # noqa: E402

from gnvsim.paths import NET_DIR  # noqa: E402

WIDTH_IN = 3.5  # IEEE single column
C = {
    "minor": "#d4d4d4",
    "major": "#6b6b6b",
    "context": "#e2e2e2",  # background roads under a data layer
    "boundary": "#3a7d44",
    "signal": "#c44e52",
    "corridor": "#1f5fa8",
    "text": "#222222",
    "muted": "#666666",
}
MAJOR = {"highway.trunk", "highway.primary", "highway.secondary", "highway.motorway_link",
         "highway.trunk_link", "highway.primary_link", "highway.secondary_link"}
HALO = [pe.withStroke(linewidth=1.8, foreground="white")]
DASH = (0, (4, 2))

# Boundary-road labels: (text, lon, lat, rotation_deg), placed just outside each road.
BOUNDARY_LABELS = [
    ("I-75", -82.4259, 29.6540, -56),
    ("NW 23rd Ave", -82.4050, 29.6768, 0),
    ("NW 16th Ave", -82.3330, 29.6690, 0),
    ("Waldo Rd", -82.2990, 29.6585, 61),
    ("Williston Rd", -82.3420, 29.6070, 4),
]


def setup_style() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["TeX Gyre Termes", "Nimbus Roman", "STIXGeneral", "DejaVu Serif"],
        "font.size": 7,
        "legend.fontsize": 7,
        "legend.title_fontsize": 7,
        "pdf.fonttype": 42,  # TrueType, not Type 3 (IEEE PDF eXpress)
        "ps.fonttype": 42,
        "axes.linewidth": 0.5,
    })


def load_net():
    return sumolib.net.readNet(str(NET_DIR / "corridor.net.xml"))


def boundary_xy(net) -> tuple[list[float], list[float]]:
    ring = json.loads((NET_DIR / "boundary.geojson").read_text())["features"][0][
        "geometry"]["coordinates"][0]
    pts = [net.convertLonLat2XY(lo, la) for lo, la in ring]
    return [p[0] for p in pts], [p[1] for p in pts]


def map_axes(net):
    """Figure + borderless axes framing the study area at one-column width."""
    setup_style()
    bx, by = boundary_xy(net)
    xmin, xmax = min(bx) - 250, max(bx) + 700
    ymin, ymax = min(by) - 250, max(by) + 450
    h_in = WIDTH_IN * (ymax - ymin) / (xmax - xmin)
    fig = plt.figure(figsize=(WIDTH_IN, h_in))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def draw_boundary(ax, net, labels: bool = True) -> None:
    bx, by = boundary_xy(net)
    ax.plot(bx, by, color=C["boundary"], lw=0.7, ls=DASH, zorder=3)
    if labels:
        for text, lon, lat, rot in BOUNDARY_LABELS:
            x, y = net.convertLonLat2XY(lon, lat)
            ax.text(x, y, text, rotation=rot, rotation_mode="anchor", ha="center",
                    va="center", fontsize=6.5, style="italic", color=C["boundary"],
                    path_effects=HALO, zorder=7, transform_rotates_text=True)


def scale_and_north(ax, km: float = 2.0) -> None:
    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()
    sb = km * 1000.0
    x0, y0 = xmin + 0.03 * (xmax - xmin), ymin + 0.06 * (ymax - ymin)
    ax.plot([x0, x0 + sb], [y0, y0], color=C["text"], lw=1.0, solid_capstyle="butt")
    for xx in (x0, x0 + sb / 2, x0 + sb):
        ax.plot([xx, xx], [y0, y0 + 90], color=C["text"], lw=0.6)
    ax.text(x0 + sb / 2, y0 - 120, f"{km:g} km", ha="center", va="top", fontsize=6.5)
    nx, ny = x0 + sb + 700, y0 - 60
    ax.annotate("N", xy=(nx, ny + 650), xytext=(nx, ny), ha="center", va="top",
                fontsize=6.5, arrowprops=dict(arrowstyle="-|>", color=C["text"], lw=0.6,
                                              mutation_scale=6))


def save(fig, stem: str) -> str:
    out = NET_DIR / stem
    fig.savefig(out.with_suffix(".pdf"))
    fig.savefig(out.with_suffix(".png"), dpi=300)
    w, h = fig.get_size_inches()
    return f"{out}.pdf / .png ({w:.2f} x {h:.2f} in)"

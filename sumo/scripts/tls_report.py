"""Describe the signalized junctions of the SUMO net and plot the network.

Outputs (build/network/):
  tls.csv               one row per traffic light: alias, name, on_corridor, id, x/y,
                        lon/lat, street names, #links, #phases, cycle
  tls_phases.csv        one row per phase: tls id, alias, index, duration, state string
  network.png           whole study area, all signalized junctions marked
  network_corridor.png  zoom on the W University Ave corridor, corridor signals labelled
Aliases: U1..Un = corridor signals west->east; G001.. = all other signals west->east.
"""
from __future__ import annotations

import csv
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import sumolib  # noqa: E402

from gnvsim.paths import NET_DIR, load_config  # noqa: E402

ABBR = [("Northwest ", "NW "), ("Southwest ", "SW "), ("Northeast ", "NE "),
        ("Southeast ", "SE "), ("Street", "St"), ("Avenue", "Ave"), ("Terrace", "Ter"),
        ("Drive", "Dr"), ("Road", "Rd"), ("Boulevard", "Blvd"), ("Place", "Pl"),
        ("Lane", "Ln")]
MAJOR = {"highway.trunk", "highway.primary", "highway.secondary", "highway.motorway_link",
         "highway.trunk_link", "highway.primary_link", "highway.secondary_link"}


def abbr(s: str) -> str:
    for a, b in ABBR:
        s = s.replace(a, b)
    return s


def tls_streets(tls) -> list[str]:
    names = set()
    for conn in tls.getConnections():
        for lane in conn[:2]:
            nm = lane.getEdge().getName()
            if nm:
                names.add(nm)
    return sorted(names)


def short_name(streets: list[str], main: str | None) -> str:
    """'University @ NW 22nd St'; NW/SW pairs of the same street collapse to '34th St'."""
    out = [abbr(s) for s in streets if s != main]
    keys = [o.split(" ", 1)[1] if o[:3] in ("NW ", "SW ", "NE ", "SE ") else o for o in out]
    uniq = []
    for o, k in zip(out, keys):
        nm = k if keys.count(k) > 1 else o
        if nm not in uniq:
            uniq.append(nm)
    if main:
        return f"{abbr(main).replace('West ', '')} @ " + " / ".join(uniq)
    return " & ".join(uniq) if uniq else "(unnamed)"


def tls_center(tls):
    nodes = {e.getToNode() for e in tls.getEdges()}
    xs = [nd.getCoord()[0] for nd in nodes]
    ys = [nd.getCoord()[1] for nd in nodes]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def draw_edges(ax, net, lw_scale=1.0):
    for e in net.getEdges():
        shp = e.getShape()
        major = e.getType() in MAJOR
        ax.plot([p[0] for p in shp], [p[1] for p in shp],
                color="#555555" if major else "#bdbdbd",
                lw=(0.9 if major else 0.35) * lw_scale, zorder=1, solid_capstyle="round")


def main() -> int:
    cfg = load_config()
    cor = cfg["corridor"]
    net = sumolib.net.readNet(str(NET_DIR / "corridor.net.xml"), withPrograms=True)
    rows, phase_rows = [], []
    for tls in net.getTrafficLights():
        x, y = tls_center(tls)
        lon, lat = net.convertXY2LonLat(x, y)
        progs = tls.getPrograms()
        prog = progs[sorted(progs)[0]]
        phases = prog.getPhases()
        streets = tls_streets(tls)
        on_cor = cor["road_name"] in streets and cor["west_lon"] <= lon <= cor["east_lon"]
        rows.append({
            "alias": "", "name": short_name(streets, cor["road_name"] if on_cor else None),
            "on_corridor": on_cor, "tls_id": tls.getID(),
            "x": round(x, 1), "y": round(y, 1), "lon": round(lon, 6), "lat": round(lat, 6),
            "streets": "; ".join(streets), "n_links": len(tls.getConnections()),
            "n_phases": len(phases), "cycle_s": sum(p.duration for p in phases),
            "type": prog.getType(), "_phases": phases,
        })
    rows.sort(key=lambda r: (not r["on_corridor"], r["lon"]))
    k_u = k_g = 0
    for r in rows:
        if r["on_corridor"]:
            k_u += 1
            r["alias"] = f"U{k_u}"
        else:
            k_g += 1
            r["alias"] = f"G{k_g:03d}"
        for i, p in enumerate(r.pop("_phases")):
            phase_rows.append({"alias": r["alias"], "tls_id": r["tls_id"], "phase": i,
                               "duration_s": p.duration, "state": p.state})

    with open(NET_DIR / "tls.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(NET_DIR / "tls_phases.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(phase_rows[0]))
        w.writeheader()
        w.writerows(phase_rows)

    ring = json.loads((NET_DIR / "boundary.geojson").read_text())["features"][0][
        "geometry"]["coordinates"][0]
    bxy = [net.convertLonLat2XY(lo, la) for lo, la in ring]
    cor_rows = [r for r in rows if r["on_corridor"]]
    oth = [r for r in rows if not r["on_corridor"]]

    # ---- full study area
    fig, ax = plt.subplots(figsize=(13, 10))
    draw_edges(ax, net)
    ax.plot([p[0] for p in bxy], [p[1] for p in bxy], color="#2ca02c", lw=1.2, ls="--",
            zorder=2, label="study-area boundary (+buffer)")
    ax.scatter([r["x"] for r in oth], [r["y"] for r in oth], s=14, color="#d62728",
               edgecolor="none", zorder=3, label=f"signalized junction ({len(oth)})")
    ax.scatter([r["x"] for r in cor_rows], [r["y"] for r in cor_rows], s=40,
               color="#1f77b4", edgecolor="k", lw=0.5, zorder=4,
               label=f"University Ave corridor signal ({len(cor_rows)})")
    ax.set_aspect("equal")
    ax.legend(loc="lower left", fontsize=9)
    ax.set_title(f"SUMO network: central Gainesville, {len(rows)} signalized junctions "
                 f"({len(net.getEdges())} edges)")
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    fig.tight_layout()
    fig.savefig(NET_DIR / "network.png", dpi=150)
    plt.close(fig)

    # ---- corridor zoom
    if cor_rows:
        xs = [r["x"] for r in cor_rows]
        ys = [r["y"] for r in cor_rows]
        fig, ax = plt.subplots(figsize=(16, 5.5))
        draw_edges(ax, net, lw_scale=2.5)
        ax.scatter([r["x"] for r in oth], [r["y"] for r in oth], s=40, color="#d62728",
                   edgecolor="k", lw=0.4, zorder=3)
        for i, r in enumerate(cor_rows):
            ax.scatter(r["x"], r["y"], s=120, color="#1f77b4", edgecolor="k", zorder=4)
            ax.annotate(f'{r["alias"]}\n{r["name"].split(" @ ")[1]}\n{r["n_phases"]} phases',
                        (r["x"], r["y"]), xytext=(0, 16 if i % 2 else -44),
                        textcoords="offset points", ha="center", fontsize=7,
                        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none",
                                  alpha=0.85))
        ax.set_xlim(min(xs) - 300, max(xs) + 300)
        ax.set_ylim(sum(ys) / len(ys) - 500, sum(ys) / len(ys) + 500)
        ax.set_aspect("equal")
        ax.set_title("W University Ave corridor, 34th St to 13th St (blue: corridor "
                     "signals; red: other signals)")
        fig.tight_layout()
        fig.savefig(NET_DIR / "network_corridor.png", dpi=150)
        plt.close(fig)

    print(f"[tls_report] {len(rows)} TLS ({len(cor_rows)} on corridor) -> "
          f"{NET_DIR/'tls.csv'}, network.png, network_corridor.png")
    for r in cor_rows:
        print(f'  {r["alias"]:<4} {r["name"]:<44} phases={r["n_phases"]:<2} '
              f'links={r["n_links"]:<3} {r["tls_id"]}')
    return 0


if __name__ == "__main__":
    sys.exit(main())

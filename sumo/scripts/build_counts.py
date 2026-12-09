"""Peak-hour directional counts per SUMO edge, from FDOT AADT (or config/counts.yaml).

For every FDOT AADT count segment inside the study area:
    peak-hour volume      = AADT * K
    peak direction        = AADT * K * D
    off-peak direction    = AADT * K * (1 - D)
    one-way (D >= 99 %)   = AADT * K
Each segment is matched to one SUMO edge per direction near its midpoint. Counts are
then scaled to the simulated period (warm-up + measured hour).

Fallback: if the FDOT AADT shapefile is not in data/raw/fdot/ (download failed), the
stations in the hand-editable config/counts.yaml are used instead.

Outputs build/demand/counts.csv (one row per counted edge) and counts.edgedata.xml
(routeSampler input).
"""
from __future__ import annotations

import csv
import math
import sys

import numpy as np
import pyproj
import shapefile
import sumolib
import yaml
from shapely import wkt
from shapely.geometry import LineString
from sumolib import geomhelper

from gnvsim.paths import CONFIG_DIR, DEMAND_DIR, NET_DIR, NET_FILE, RAW, load_config


def fdot_stations(cfg, net):
    """One station per clipped AADT segment: sample points along it + attributes."""
    shp = RAW / "fdot" / "aadt" / "aadt.shp"
    if not shp.exists():
        return None
    exclude = set(cfg["fdot"].get("aadt_exclude_roadways", []))
    area = wkt.loads((NET_DIR / "boundary_utm.wkt").read_text())
    to_ll = pyproj.Transformer.from_crs(26917, 4326, always_xy=True)
    minx, miny, maxx, maxy = area.bounds
    r = shapefile.Reader(str(shp))
    out = []
    for sh, rec in zip(r.shapes(), r.records()):
        if len(sh.points) < 2 or sh.bbox[2] < minx or sh.bbox[0] > maxx \
                or sh.bbox[3] < miny or sh.bbox[1] > maxy:
            continue
        d = rec.as_dict()
        if d["ROADWAY"] in exclude:
            continue
        clip = LineString(sh.points).intersection(area)
        parts = [g for g in getattr(clip, "geoms", [clip])
                 if g.geom_type == "LineString" and g.length >= 20]
        if not parts:
            continue
        g = max(parts, key=lambda p: p.length)
        samples = []
        for frac in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8):
            a = g.interpolate(max(frac * g.length - 5, 0))
            b = g.interpolate(min(frac * g.length + 5, g.length))
            m = g.interpolate(frac * g.length)
            lon, lat = to_ll.transform(m.x, m.y)
            x, y = net.convertLonLat2XY(lon, lat)
            samples.append((x, y, math.atan2(b.y - a.y, b.x - a.x)))
        out.append(dict(station=f"{d['ROADWAY']}@{d['BEGIN_POST']:.3f}", roadway=d["ROADWAY"],
                        desc=f"{d['DESC_FRM']} -> {d['DESC_TO']}", aadt=float(d["AADT"]),
                        k_pct=float(d["KFCTR"]), d_pct=float(d["DFCTR"]), samples=samples,
                        source=f"FDOT AADT {d['YEAR_']}"))
    return out


def yaml_stations(net):
    doc = yaml.safe_load((CONFIG_DIR / "counts.yaml").read_text()) or {}
    out = []
    for s in doc.get("stations") or []:
        x, y = net.convertLonLat2XY(s["lon"], s["lat"])
        ang = math.radians(90 - s["bearing_deg"])  # compass bearing -> math angle
        out.append(dict(station=str(s["id"]), roadway=str(s.get("roadway", "")),
                        desc=s.get("desc", ""), aadt=float(s["aadt"]), k_pct=float(s["k_pct"]),
                        d_pct=float(s["d_pct"]), samples=[(x, y, ang)],
                        source="config/counts.yaml"))
    return out


def edge_angle_at(edge, x, y):
    shape = edge.getShape()
    off = geomhelper.polygonOffsetWithMinimumDistanceToPoint((x, y), shape)
    length = geomhelper.polyLength(shape)
    a = geomhelper.positionAtShapeOffset(shape, max(off - 3, 0))
    b = geomhelper.positionAtShapeOffset(shape, min(off + 3, length))
    return math.atan2(b[1] - a[1], b[0] - a[0])


def adiff(a, b):
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


def match(net, st, radius, max_ang):
    """Best edge along (+1) and against (-1) the segment direction, at one sample point."""
    best = {}
    for x, y, ang in st["samples"]:
        found = {}
        for edge, dist in net.getNeighboringEdges(x, y, radius):
            if edge.getFunction() != "" or not edge.allows("passenger"):
                continue
            ea = edge_angle_at(edge, x, y)
            for sign, ref in ((1, ang), (-1, ang + math.pi)):
                if adiff(ea, ref) <= max_ang:
                    key = (-edge.getPriority(), dist)  # main road first, then nearest
                    if sign not in found or key < found[sign][0]:
                        found[sign] = (key, edge, dist, x, y)
        if len(found) > len(best):
            best = found
        if len(best) == 2:
            break
    return best


def main() -> int:
    cfg = load_config()
    dc = cfg["demand"]
    net = sumolib.net.readNet(str(NET_FILE))
    stations = fdot_stations(cfg, net)
    if stations is None:
        print("[build_counts] FDOT AADT shapefile missing -> using config/counts.yaml")
        stations = yaml_stations(net)
        if not stations:
            print("[build_counts] ERROR: config/counts.yaml has no stations; see the "
                  "comments in that file for where to get the numbers.")
            return 1
    seed = cfg["boundary"]["seed"]
    sx, sy = net.convertLonLat2XY(seed["lon"], seed["lat"])
    period = dc["warmup_s"] + dc["duration_s"]
    rows, unmatched, used = [], [], {}
    for st in stations:
        m = match(net, st, dc["edge_search_radius_m"], math.radians(dc["edge_max_angle_deg"]))
        if not m:
            unmatched.append(st)
            continue
        vol = st["aadt"] * st["k_pct"] / 100.0 * dc["scale"]
        d = st["d_pct"] / 100.0
        if st["d_pct"] >= dc["oneway_d_pct"] or len(m) == 1:
            shares = {s: 1.0 for s in m} if st["d_pct"] >= dc["oneway_d_pct"] else None
            if shares is None:  # two-way count, SUMO has one direction: give it its share
                (s,) = m
                shares = {s: d if inbound(m[s], sx, sy) else 1 - d}
            if len(m) == 2:  # one-way count but two edges matched: keep the nearer one
                s = min(m, key=lambda k: m[k][2])
                shares = {s: 1.0}
        else:
            inb = {s: inbound(m[s], sx, sy) for s in m}
            if inb[1] == inb[-1]:  # tangential road: no inbound direction, split evenly
                shares = {1: 0.5, -1: 0.5}
            else:
                shares = {s: d if inb[s] else 1 - d for s in m}
        for s, share in shares.items():
            _key, edge, dist, x, y = m[s]
            if edge.getID() in used:  # two segments hit the same edge: keep the first
                continue
            used[edge.getID()] = st["station"]
            rows.append(dict(edge=edge.getID(), station=st["station"], roadway=st["roadway"],
                             desc=st["desc"], edge_name=edge.getName(), dist_m=round(dist, 1),
                             aadt=int(st["aadt"]), k_pct=st["k_pct"], d_pct=st["d_pct"],
                             share=round(share, 3), veh_per_h=round(vol * share, 1),
                             count=round(vol * share * period / 3600.0), source=st["source"]))
    DEMAND_DIR.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda r: (r["station"], r["edge"]))
    with open(DEMAND_DIR / "counts.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(DEMAND_DIR / "counts.edgedata.xml", "w") as f:
        f.write(f'<data>\n  <interval id="peak" begin="0" end="{period}">\n')
        for r in rows:
            f.write(f'    <edge id="{r["edge"]}" count="{r["count"]}"/>\n')
        f.write("  </interval>\n</data>\n")
    print(f"[build_counts] {len(stations)} stations ({stations[0]['source']}), "
          f"{len(rows)} counted edges, {len(unmatched)} stations with no SUMO edge")
    for st in unmatched:
        print(f"  unmatched: {st['station']} {st['desc']} AADT {st['aadt']:.0f}")
    print(f"[build_counts] total {sum(r['veh_per_h'] for r in rows):.0f} veh/h over counted "
          f"edges; period {period} s -> {DEMAND_DIR / 'counts.csv'}")
    return 0


def inbound(m, sx, sy) -> bool:
    """True if driving along this edge at the match point gets closer to the seed."""
    _key, edge, _dist, x, y = m
    ang = edge_angle_at(edge, x, y)
    return math.cos(ang) * (sx - x) + math.sin(ang) * (sy - y) > 0


if __name__ == "__main__":
    sys.exit(main())

"""Reconcile FDOT Traffic Signal Locations with the signalized junctions of the SUMO net.

Inputs : data/raw/fdot/signals/traffic_signal_locations.shp (NAD83 / UTM 17N)
         build/network/corridor.net.xml, build/network/tls.csv (from tls_report.py)
Outputs: build/network/signal_reconciliation.csv / .md

Each FDOT point inside the study-area polygon is matched to the nearest SUMO TLS (distance
measured in UTM 17N between the FDOT point and the TLS junction centroid). Statuses:
  MATCH       FDOT signal within match_radius_m of a SUMO TLS
  FDOT_ONLY   FDOT point with no SUMO TLS within the radius
  SUMO_ONLY   SUMO TLS that no FDOT point matched
The 'note' column explains each FDOT_ONLY/SUMO_ONLY row (e.g. flashing beacon, or a
duplicate record of the same intersection on the crossing state road).
If the FDOT shapefile is missing, the script writes a SUMO-only table and says so.
"""
from __future__ import annotations

import csv
import math
import sys

import pyproj
import shapefile
import sumolib
from shapely import wkt
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

from gnvsim.paths import NET_DIR, RAW, load_config

TYPE = {"01": "flashing beacon", "02": "traffic signal", "03": "midblock ped signal",
        "04": "emergency signal", "05": "school signal"}


def fdot_type(rec: dict) -> str:
    code = rec["VALUE_"] if rec["VALUE_"] not in ("N/A", "", None) else rec["SIGNALNC"]
    return TYPE.get(code, f"unknown ({code})")


def nearest_junction_name(net, x, y) -> str:
    best, bd = None, 1e18
    for nd in net.getNodes():
        d = math.dist(nd.getCoord(), (x, y))
        if d < bd and nd.getType() not in ("dead_end",):
            best, bd = nd, d
    if best is None:
        return ""
    names = sorted({e.getName() for e in best.getIncoming() + best.getOutgoing() if e.getName()})
    return " / ".join(names)


def main() -> int:
    cfg = load_config()
    radius = float(cfg["fdot"]["match_radius_m"])
    area = wkt.loads((NET_DIR / "boundary_utm.wkt").read_text())  # EPSG:26917, same as FDOT
    net = sumolib.net.readNet(str(NET_DIR / "corridor.net.xml"))
    tls_rows = list(csv.DictReader(open(NET_DIR / "tls.csv")))
    alias_of = {t["tls_id"]: t["alias"] for t in tls_rows}
    to_utm = pyproj.Transformer.from_crs(4326, 26917, always_xy=True)
    to_ll = pyproj.Transformer.from_crs(26917, 4326, always_xy=True)
    for t in tls_rows:
        t["ux"], t["uy"] = to_utm.transform(float(t["lon"]), float(t["lat"]))

    shp = RAW / "fdot" / "signals" / "traffic_signal_locations.shp"
    out_rows = []
    matched_tls: dict[str, float] = {}
    if not shp.exists():
        print("[reconcile] WARNING: FDOT signals shapefile missing (FDOT unreachable?). "
              "Writing SUMO-only table.", file=sys.stderr)
        fdot_pts = []
    else:
        r = shapefile.Reader(str(shp))
        fdot_pts = []
        for s, rec in zip(r.shapes(), r.records()):
            x, y = s.points[0]
            if area.contains(Point(x, y)):
                lon, lat = to_ll.transform(x, y)
                fdot_pts.append((x, y, lon, lat, rec.as_dict()))

    # State Highway System centrelines (FDOT On-System Roads), used to tell whether a
    # SUMO-only signal sits on a road FDOT inventories.
    shs = None
    onsys = RAW / "fdot" / "on_system" / "on_system.shp"
    if onsys.exists():
        ar = shapefile.Reader(str(onsys))
        minx, miny, maxx, maxy = area.bounds
        segs = [LineString(sh.points) for sh in ar.shapes()
                if len(sh.points) > 1 and sh.bbox[0] < maxx and sh.bbox[2] > minx
                and sh.bbox[1] < maxy and sh.bbox[3] > miny]
        shs = unary_union(segs) if segs else None
    matched_rdwy: dict[str, set] = {}

    # OSM signal nodes (to explain FDOT-only rows), in the same UTM 17N frame
    import xml.etree.ElementTree as ET
    osm_sig = []
    osm_path = RAW / "osm" / "corridor.osm.xml"
    if osm_path.exists():
        for nd in ET.parse(osm_path).getroot().iter("node"):
            for tg in nd.findall("tag"):
                if tg.get("k") == "highway" and tg.get("v") == "traffic_signals":
                    osm_sig.append(to_utm.transform(float(nd.get("lon")), float(nd.get("lat"))))

    for x, y, lon, lat, rec in sorted(fdot_pts, key=lambda p: p[2]):
        best = min(tls_rows, key=lambda t: math.hypot(t["ux"] - x, t["uy"] - y))
        d = math.hypot(best["ux"] - x, best["uy"] - y)
        typ = fdot_type(rec)
        sx, sy = net.convertLonLat2XY(lon, lat)
        row = {
            "status": "MATCH" if d <= radius else "FDOT_ONLY",
            "fdot_roadway": rec["RDWYID"], "fdot_milepost": rec["BEGPT"],
            "fdot_type": typ, "fdot_lat": round(lat, 6), "fdot_lon": round(lon, 6),
            "fdot_maint": rec["MAINTAGC"], "fdot_effdate": rec["EFFDATE"],
            "sumo_tls": best["tls_id"] if d <= radius else "",
            "nearest_tls": best["tls_id"], "dist_m": round(d, 1),
            "location": best["name"] if d <= radius else
                        "near " + nearest_junction_name(net, sx, sy),
            "note": "", "_x": x, "_y": y,
        }
        if d <= radius:
            matched_tls[best["tls_id"]] = min(d, matched_tls.get(best["tls_id"], 1e9))
            matched_rdwy.setdefault(best["tls_id"], set()).add(rec["RDWYID"])
            if typ != "traffic signal":
                row["note"] = f"FDOT type is '{typ}' but SUMO junction is signalized"
        out_rows.append(row)

    for row in out_rows:
        if row["status"] != "FDOT_ONLY":
            continue
        if row["fdot_type"] == "flashing beacon":
            row["note"] = ("flashing beacon (not a stop-and-go signal); not modelled as "
                           "a TLS; OSM has no signal tag here")
        elif (row["dist_m"] < 150 and row["nearest_tls"] in matched_rdwy
              and row["fdot_roadway"] not in matched_rdwy[row["nearest_tls"]]):
            nb = next(t for t in tls_rows if t["tls_id"] == row["nearest_tls"])
            row["note"] = (f"probable duplicate of {nb['alias']} ({nb['name']}), recorded on "
                           f"crossing roadway {row['fdot_roadway']} with a {row['dist_m']} m "
                           "milepost offset")
        else:
            dosm = min((math.hypot(ox - row["_x"], oy - row["_y"]) for ox, oy in osm_sig),
                       default=1e9)
            if dosm <= 90:
                row["note"] = (f"OSM has a signal tag {dosm:.0f} m away but SUMO has no TLS "
                               "there: --tls.discard-simple drops signals with no conflicting "
                               "vehicle streams (e.g. pedestrian-only)")
            else:
                row["note"] = ("no traffic_signals tag in OSM within 90 m: OSM tagging gap "
                               f"(nearest SUMO TLS {row['dist_m']} m)")

    for t in tls_rows:
        if t["tls_id"] in matched_tls:
            continue
        if not fdot_pts:
            note = "FDOT data unavailable"
        else:
            dn = min(math.hypot(t["ux"] - p[0], t["uy"] - p[1]) for p in fdot_pts)
            on_shs = shs is not None and shs.distance(Point(t["ux"], t["uy"])) < 30
            if on_shs:
                note = (f"on a state road but no FDOT signal record within {radius:.0f} m "
                        f"(nearest {dn:.0f} m): FDOT inventory gap, or OSM signal tag wrong")
            else:
                note = ("not on the State Highway System: FDOT does not inventory it "
                        "(city/county signal)")
        out_rows.append({
            "status": "SUMO_ONLY", "sumo_tls": t["tls_id"], "nearest_tls": t["tls_id"],
            "location": t["name"], "fdot_lat": "", "fdot_lon": "", "note": note,
            "_on_shs": "on a state road" in note,
        })

    for r_ in out_rows:
        r_["alias"] = alias_of.get(r_.get("sumo_tls", ""), "")
    fields = ["status", "location", "alias", "sumo_tls", "dist_m", "fdot_type", "fdot_roadway",
              "fdot_milepost", "fdot_lat", "fdot_lon", "fdot_maint", "fdot_effdate",
              "nearest_tls", "note"]
    with open(NET_DIR / "signal_reconciliation.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r_ in out_rows:
            w.writerow({k: r_.get(k, "") for k in fields})

    # markdown summary
    alias = {t["tls_id"]: t["alias"] for t in tls_rows}
    n = {s: sum(r_["status"] == s for r_ in out_rows) for s in ("MATCH", "FDOT_ONLY", "SUMO_ONLY")}
    n_tls_matched = len(matched_tls)
    n_shs_gap = sum(1 for r_ in out_rows if r_.get("_on_shs"))
    md = ["# FDOT vs SUMO signal reconciliation\n",
          f"FDOT points in study area: {len(fdot_pts)} · SUMO TLS: {len(tls_rows)} "
          f"({n_tls_matched} matched to FDOT) · match radius {radius:.0f} m\n",
          f"Rows: MATCH {n['MATCH']} · FDOT_ONLY {n['FDOT_ONLY']} · SUMO_ONLY {n['SUMO_ONLY']} "
          f"(of which on a state road: {n_shs_gap})\n"]

    def table(rows_, title):
        md.extend([f"\n## {title} ({len(rows_)})\n",
                   "| status | location | SUMO TLS | dist [m] | FDOT type | FDOT roadway @ MP | note |",
                   "|---|---|---|---|---|---|---|"])
        for r_ in rows_:
            tl = alias.get(r_.get("sumo_tls", ""), "")
            rd = (f'{r_.get("fdot_roadway","")} @ {r_.get("fdot_milepost","")}'
                  if r_.get("fdot_roadway") else "")
            md.append(f'| {r_["status"]} | {r_.get("location","")} | {tl} | '
                      f'{r_.get("dist_m","")} | {r_.get("fdot_type","")} | {rd} | '
                      f'{r_.get("note","")} |')

    key = {"FDOT_ONLY": 0, "SUMO_ONLY": 1, "MATCH": 2}
    srt = sorted(out_rows, key=lambda r: (key[r["status"]], not r.get("_on_shs"),
                                          r.get("location", "")))
    table([r_ for r_ in srt if r_["status"] == "FDOT_ONLY"], "FDOT only")
    table([r_ for r_ in srt if r_["status"] == "SUMO_ONLY" and r_.get("_on_shs")],
          "SUMO only, on a state road (genuine mismatches)")
    table([r_ for r_ in srt if r_["status"] == "SUMO_ONLY" and not r_.get("_on_shs")],
          "SUMO only, off the State Highway System (expected: FDOT does not inventory)")
    table([r_ for r_ in srt if r_["status"] == "MATCH"], "Matched")
    (NET_DIR / "signal_reconciliation.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:3]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

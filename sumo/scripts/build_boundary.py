"""Build the study-area polygon from the boundary roads named in config/corridor.yaml.

1. Download (date-pinned, cached) the OSM ways that match each boundary-road selector:
   data/raw/osm/boundary_roads.json
2. Union their geometries (UTM 17N), polygonize, and take the face that contains the
   seed point. If the roads do not close a ring, fail and list the dangling ends.
3. Buffer outward by `buffer_m` so the boundary roads themselves (and their
   intersections) are inside the model, then simplify.
Writes build/network/boundary.geojson (WGS84) and boundary_utm.wkt.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time

import pyproj
import requests
from shapely.geometry import LineString, Point, mapping
from shapely.ops import polygonize, transform, unary_union  # noqa: F401

from gnvsim.paths import NET_DIR, RAW, load_config


def overpass(query: str, urls: list[str]) -> bytes:
    last = None
    for url in urls:
        for attempt in range(3):
            try:
                r = requests.post(url, data={"data": query}, timeout=300,
                                  headers={"User-Agent": "gnvsim-traffic-testbed/0.1"})
                r.raise_for_status()
                return r.content
            except Exception as e:  # noqa: BLE001
                last = e
                print(f"[boundary]   {url} attempt {attempt+1} failed: {e}")
                time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"all Overpass endpoints failed: {last}")


def fetch_boundary_roads(cfg: dict) -> dict:
    bc = cfg["boundary"]
    s, w, n, e = (bc["search_bbox"][k] for k in ("south", "west", "north", "east"))
    hw = "|".join(bc["road_classes"])
    query = (f'[out:json][timeout:240][date:"{cfg["osm"]["snapshot_date"]}"];'
             f'way["highway"~"^({hw})$"]({s},{w},{n},{e});out tags geom;')
    path = RAW / "osm" / "boundary_roads.json"
    qsha = hashlib.sha256(query.encode()).hexdigest()[:16]
    if path.exists():
        data = json.loads(path.read_text())
        if data.get("_query_sha") == qsha:
            print(f"[boundary] cached: {path}")
            return data
    print("[boundary] downloading candidate boundary roads from Overpass")
    data = json.loads(overpass(query, cfg["osm"]["overpass_urls"]))
    if not data.get("elements"):
        raise RuntimeError("Overpass returned no ways for boundary search")
    data["_query_sha"] = qsha
    data["_query"] = query
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


def select(elements: list[dict], sel: dict) -> list[dict]:
    out = []
    for el in elements:
        t = el.get("tags", {})
        if "name" in sel and not re.search(sel["name"], t.get("name", "")):
            continue
        if "ref" in sel and not re.search(sel["ref"], t.get("ref", "")):
            continue
        if "highway" in sel and not re.search(sel["highway"], t.get("highway", "")):
            continue
        out.append(el)
    return out


def main() -> int:
    cfg = load_config()
    bc = cfg["boundary"]
    data = fetch_boundary_roads(cfg)
    to_utm = pyproj.Transformer.from_crs(4326, 26917, always_xy=True).transform
    to_ll = pyproj.Transformer.from_crs(26917, 4326, always_xy=True).transform

    lines = []
    for road in bc["roads"]:
        ways = select(data["elements"], road["match"])
        if not ways:
            print(f"[boundary] ERROR: no OSM ways match {road['label']}: {road['match']}",
                  file=sys.stderr)
            return 1
        km = 0.0
        for w_ in ways:
            ls = transform(to_utm, LineString([(p["lon"], p["lat"]) for p in w_["geometry"]]))
            lines.append(ls)
            km += ls.length / 1000
        print(f"[boundary] {road['label']:<40} {len(ways):>4} ways  {km:6.1f} km")

    merged = unary_union(lines)  # nodes lines at every crossing
    faces = list(polygonize(merged))
    seed = Point(to_utm(bc["seed"]["lon"], bc["seed"]["lat"]))
    face = next((f for f in faces if f.contains(seed)), None)
    if face is None:
        print("[boundary] ERROR: boundary roads do not enclose the seed point. "
              "Add a connector road to config.boundary.roads.", file=sys.stderr)
        return 1
    poly = face.buffer(float(bc["buffer_m"]), join_style="mitre").simplify(
        float(bc["simplify_m"]), preserve_topology=True)
    poly_ll = transform(to_ll, poly)

    NET_DIR.mkdir(parents=True, exist_ok=True)
    (NET_DIR / "boundary_utm.wkt").write_text(poly.wkt)
    (NET_DIR / "boundary.geojson").write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "properties": {
            "area_km2": round(face.area / 1e6, 2), "buffer_m": bc["buffer_m"],
            "n_vertices": len(poly.exterior.coords)}, "geometry": mapping(poly_ll)}]}))
    minx, miny, maxx, maxy = poly_ll.bounds
    print(f"[boundary] region {face.area/1e6:.1f} km^2 (before {bc['buffer_m']} m buffer), "
          f"{len(poly.exterior.coords)} vertices, bounds lon {minx:.4f}..{maxx:.4f} "
          f"lat {miny:.4f}..{maxy:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

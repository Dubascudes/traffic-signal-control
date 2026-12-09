"""Download the study area's OSM road network from Overpass into data/raw/osm/.

The area is the polygon from build_boundary.py (build/network/boundary.geojson). Its
bounding box is split into ~tile_km square tiles; only tiles that intersect the polygon
are fetched. Each tile is cached separately (data/raw/osm/tiles/), so an interrupted
download resumes, then all tiles are merged (deduplicated by OSM id) into
data/raw/osm/corridor.osm.xml. Queries are pinned to osm.snapshot_date when set
(Overpass attic data) so a re-download returns the same map.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
import xml.etree.ElementTree as ET

import requests
from shapely.geometry import box, shape

from gnvsim.paths import NET_DIR, RAW, load_config

UA = {"User-Agent": "gnvsim-traffic-testbed/0.1"}


def tile_query(cfg: dict, s: float, w: float, n: float, e: float) -> str:
    types = "|".join(cfg["osm"]["highway_types"])
    date = cfg["osm"].get("snapshot_date")
    hdr = f'[out:xml][timeout:300][date:"{date}"];' if date else "[out:xml][timeout:300];"
    return (hdr + f'(way["highway"~"^({types})$"]({s:.5f},{w:.5f},{n:.5f},{e:.5f}););'
            "(._;>;);out meta;")


def post(query: str, urls: list[str], tries: int) -> bytes:
    last = None
    for attempt in range(tries):
        for url in urls:
            try:
                r = requests.post(url, data={"data": query}, timeout=420, headers=UA)
                r.raise_for_status()
                root = ET.fromstring(r.content)
                if root.tag != "osm":
                    raise ValueError(f"unexpected root tag {root.tag}")
                rem = root.find("remark")
                if rem is not None and rem.text and "error" in rem.text.lower():
                    raise ValueError(rem.text.strip()[:200])
                return r.content
            except Exception as ex:  # noqa: BLE001
                last = ex
                print(f"[fetch_osm]     {url.split('/')[2]}: {str(ex)[:120]}", flush=True)
        wait = min(300, 30 * 2 ** attempt)
        print(f"[fetch_osm]     all endpoints failed; retry in {wait}s", flush=True)
        time.sleep(wait)
    raise RuntimeError(f"Overpass unavailable: {last}")


def main() -> int:
    cfg = load_config()
    oc = cfg["osm"]
    gj = json.loads((NET_DIR / "boundary.geojson").read_text())
    poly = shape(gj["features"][0]["geometry"])
    minx, miny, maxx, maxy = poly.bounds
    tile_km = float(oc.get("tile_km", 2.0))
    dlat = tile_km / 111.0
    dlon = tile_km / (111.0 * math.cos(math.radians((miny + maxy) / 2)))
    nx, ny = math.ceil((maxx - minx) / dlon), math.ceil((maxy - miny) / dlat)

    tiles = []
    for j in range(ny):
        for i in range(nx):
            w, s = minx + i * dlon, miny + j * dlat
            if box(w, s, w + dlon, s + dlat).intersects(poly):
                tiles.append((s, w, s + dlat, w + dlon))

    tdir = RAW / "osm" / "tiles"
    tdir.mkdir(parents=True, exist_ok=True)
    queries = [tile_query(cfg, *t) for t in tiles]
    all_sha = hashlib.sha256("".join(queries).encode()).hexdigest()[:16]
    out = RAW / "osm" / "corridor.osm.xml"
    meta_path = RAW / "osm" / "corridor.meta.json"
    if out.exists() and meta_path.exists() and \
            json.loads(meta_path.read_text()).get("query_sha") == all_sha:
        print(f"[fetch_osm] cached: {out}")
        return 0

    print(f"[fetch_osm] {len(tiles)} tiles of ~{tile_km} km "
          f"(snapshot {oc.get('snapshot_date') or 'latest'})", flush=True)
    tile_meta = []
    for k, q in enumerate(queries):
        qsha = hashlib.sha256(q.encode()).hexdigest()[:16]
        tp = tdir / f"tile_{qsha}.osm.xml"
        if tp.exists():
            src = "cached"
        else:
            t0 = time.time()
            try:
                data = post(q, oc["overpass_urls"], int(oc.get("max_rounds", 6)))
            except RuntimeError as ex:
                print(f"[fetch_osm] ERROR on tile {k+1}/{len(tiles)}: {ex}. Tiles done so "
                      "far are cached; re-run to resume.", file=sys.stderr)
                return 1
            tp.write_bytes(data)
            src = f"{time.time()-t0:.0f}s"
            time.sleep(2)  # be polite to the public servers
        tile_meta.append({"bbox": [round(v, 5) for v in tiles[k]], "file": tp.name,
                          "sha256": hashlib.sha256(tp.read_bytes()).hexdigest()})
        print(f"[fetch_osm]   tile {k+1:>2}/{len(tiles)} {src}", flush=True)

    # merge, dedupe by id; OSM XML order: nodes, then ways
    nodes, ways = {}, {}
    for tm in tile_meta:
        for el in ET.parse(tdir / tm["file"]).getroot():
            if el.tag == "node":
                nodes[el.get("id")] = el
            elif el.tag == "way":
                ways[el.get("id")] = el
    merged = ET.Element("osm", {"version": "0.6", "generator": "gnvsim fetch_osm (merged)"})
    for k in sorted(nodes, key=int):
        merged.append(nodes[k])
    for k in sorted(ways, key=int):
        merged.append(ways[k])
    ET.ElementTree(merged).write(out, encoding="UTF-8", xml_declaration=True)
    meta_path.write_text(json.dumps({
        "query_sha": all_sha, "snapshot_date": oc.get("snapshot_date"),
        "tile_km": tile_km, "tiles": tile_meta, "example_query": queries[0],
        "merged_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "ways": len(ways), "nodes": len(nodes),
        "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
    }, indent=2))
    print(f"[fetch_osm] wrote {out} ({len(ways)} ways, {len(nodes)} nodes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

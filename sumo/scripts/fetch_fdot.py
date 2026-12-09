"""Download FDOT GIS shapefiles (Traffic Signal Locations, AADT, On-System Roads) into
data/raw/fdot/.

Scrapes the FDOT GIS page for the current zip links (falls back to the URLs in
config/corridor.yaml), extracts each zip into its own directory and verifies the
attribute schema we rely on. Exit code 2 means FDOT was unreachable; downstream
steps then use their documented fallbacks.

Usage: python scripts/fetch_fdot.py [signals] [aadt] [on_system]
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import requests
import shapefile

from gnvsim.paths import RAW, load_config

UA = {"User-Agent": "Mozilla/5.0 (gnvsim-traffic-testbed)"}

DATASETS = {
    "signals": {
        "link_re": r'href="([^"]*traffic_signal_locations\.zip)"',
        "cfg_key": "signals_url",
        "shp": "traffic_signal_locations.shp",
        "shape_type": "POINT",
        "fields": ["RDWYID", "BEGPT", "COUNTY", "SIGNALID", "MAINTAGC", "SEC_STAT"],
    },
    "aadt": {
        "link_re": r'href="([^"]*/aadt\.zip)"',
        "cfg_key": "aadt_url",
        "shp": "aadt.shp",
        "shape_type": "POLYLINE",
        "fields": ["YEAR_", "COSITE", "ROADWAY", "DESC_FRM", "DESC_TO", "AADT",
                   "KFCTR", "DFCTR", "BEGIN_POST", "END_POST", "COUNTY"],
    },
    # State Highway System centrelines: tells whether a signal is on a road FDOT inventories
    "on_system": {
        "link_re": r'href="([^"]*/on_system\.zip)"',
        "cfg_key": "on_system_url",
        "shp": "on_system.shp",
        "shape_type": "POLYLINE",
        "fields": ["ROADWAY", "BEGSECPT", "ENDSECPT", "COUNTY"],
    },
}


def scrape_links(page: str) -> dict[str, str]:
    try:
        html = requests.get(page, headers=UA, timeout=60).text
    except Exception as e:  # noqa: BLE001
        print(f"[fetch_fdot] could not load {page}: {e}")
        return {}
    found = {}
    for k, d in DATASETS.items():
        m = re.search(d["link_re"], html, flags=re.I)
        if m:
            found[k] = m.group(1)
    return found


def verify(shp: Path, spec: dict) -> dict:
    r = shapefile.Reader(str(shp))
    fields = [f[0] for f in r.fields[1:]]
    missing = [f for f in spec["fields"] if f not in fields]
    if missing:
        raise ValueError(f"{shp.name}: missing expected fields {missing}; has {fields}")
    if r.shapeTypeName != spec["shape_type"]:
        raise ValueError(f"{shp.name}: shape type {r.shapeTypeName} != {spec['shape_type']}")
    prj = shp.with_suffix(".prj").read_text()
    if "UTM_Zone_17N" not in prj or "1983" not in prj:
        raise ValueError(f"{shp.name}: unexpected CRS {prj[:80]}")
    return {"records": len(r), "fields": fields, "crs": "NAD83 / UTM 17N (EPSG:26917)"}


def fetch(key: str, url: str, out_root: Path) -> int:
    spec = DATASETS[key]
    zpath = out_root / Path(url).name
    xdir = out_root / key
    meta = out_root / f"{key}.meta.json"
    if not (zpath.exists() and (xdir / spec["shp"]).exists()):
        print(f"[fetch_fdot] GET {url}")
        try:
            r = requests.get(url, headers=UA, timeout=300)
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            print(f"[fetch_fdot] ERROR downloading {key}: {e}", file=sys.stderr)
            return 2
        if not r.content.startswith(b"PK"):
            print(f"[fetch_fdot] ERROR: {url} did not return a zip", file=sys.stderr)
            return 2
        zpath.write_bytes(r.content)
        xdir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zpath) as z:
            for n in z.namelist():  # refuse path traversal
                if n.startswith("/") or ".." in Path(n).parts:
                    raise ValueError(f"unsafe zip member {n}")
            z.extractall(xdir)
        info = {"url": url, "sha256": hashlib.sha256(r.content).hexdigest(),
                "downloaded_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    else:
        print(f"[fetch_fdot] cached: {zpath}")
        info = json.loads(meta.read_text()) if meta.exists() else {"url": url}
    info.update(verify(xdir / spec["shp"], spec))
    meta.write_text(json.dumps(info, indent=2))
    print(f"[fetch_fdot] {key}: {info['records']} records, schema OK")
    return 0


def main(argv: list[str]) -> int:
    cfg = load_config()
    keys = argv or list(DATASETS)
    out_root = RAW / "fdot"
    out_root.mkdir(parents=True, exist_ok=True)
    need = [k for k in keys if not (out_root / k / DATASETS[k]["shp"]).exists()]
    links = scrape_links(cfg["fdot"]["page"]) if need else {}
    rc = 0
    for k in keys:
        url = links.get(k) or cfg["fdot"][DATASETS[k]["cfg_key"]]
        rc = max(rc, fetch(k, url, out_root))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

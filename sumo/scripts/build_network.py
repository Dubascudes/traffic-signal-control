"""Convert the cached OSM extract into a SUMO network (build/network/corridor.net.xml),
cropped to the study-area polygon (build/network/boundary.geojson)."""
from __future__ import annotations

import json
import subprocess
import sys

from gnvsim.paths import NET_DIR, RAW, load_config, sumo_bin


def main() -> int:
    cfg = load_config()
    osm = RAW / "osm" / "corridor.osm.xml"
    if not osm.exists():
        print("[build_network] missing OSM extract; run scripts/fetch_osm.py", file=sys.stderr)
        return 1
    NET_DIR.mkdir(parents=True, exist_ok=True)
    net = NET_DIR / "corridor.net.xml"
    n = cfg["network"]
    ring = json.loads((NET_DIR / "boundary.geojson").read_text())["features"][0][
        "geometry"]["coordinates"][0]
    poly = ",".join(f"{lon:.6f},{lat:.6f}" for lon, lat in ring)
    types = ",".join(f"highway.{t}" for t in cfg["osm"]["highway_types"])
    cmd = [
        sumo_bin("netconvert"),
        "--osm-files", str(osm),
        "--output-file", str(net),
        "--seed", "1",
        # crop and filter
        "--keep-edges.in-geo-boundary", poly,
        "--keep-edges.by-type", types,
        "--keep-edges.by-vclass", "passenger",
        "--remove-edges.isolated",
        "--keep-edges.components", "1",
        # geometry cleanup
        "--geometry.remove",
        "--roundabouts.guess",
        "--ramps.guess",
        "--edges.join",
        "--junctions.join",
        "--junctions.join-dist", str(n["junction_join_dist_m"]),
        "--junctions.corner-detail", "5",
        "--no-turnarounds.except-deadend",
        "--osm.turn-lanes",
        # signals
        "--tls.guess-signals",
        "--tls.guess-signals.dist", str(n["tls_guess_signals_dist_m"]),
        "--tls.join",
        "--tls.join-dist", str(n["tls_join_dist_m"]),
        "--tls.discard-simple",
        "--tls.default-type", n["default_tls_type"],
        "--tls.yellow.time", str(n["tls_yellow_s"]),
        "--tls.min-dur", str(n["tls_min_green_s"]),
        # metadata useful for reconciliation/plots
        "--output.street-names",
        "--output.original-names",
        "--proj.utm",
    ]
    print("[build_network] " + " ".join(cmd[:1]) + " ...")
    log = NET_DIR / "netconvert.log"
    with open(log, "w") as f:
        rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT)
    if rc != 0:
        print(log.read_text()[-3000:], file=sys.stderr)
        return rc
    warn = sum(1 for line in log.read_text().splitlines() if line.startswith("Warning"))
    print(f"[build_network] wrote {net} ({warn} netconvert warnings, see {log})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

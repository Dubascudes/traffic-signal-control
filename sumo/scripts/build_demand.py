"""Routes that reproduce the edge counts: randomTrips candidates -> routeSampler.

Inputs  build/demand/counts.edgedata.xml (build_counts.py), the net.
routeSampler runs in its plain sampling mode. Its --optimize full mode also hits every
count, but with one route per count location (236k vehicles on 242 routes), which is
not a usable traffic pattern.

Outputs build/demand/candidates.rou.xml  random candidate routes (duarouter)
        build/demand/routes.rou.xml      sampled vehicles for warm-up + measured hour
        build/demand/sampler_mismatch.xml  routeSampler's own per-edge mismatch
"""
from __future__ import annotations

import subprocess
import sys
import time

from gnvsim.paths import DEMAND_DIR, NET_FILE, load_config, sumo_home, sumo_tool


def run(cmd: list[str], log: str) -> None:
    t = time.time()
    with open(DEMAND_DIR / log, "w") as f:
        p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT)
    tail = (DEMAND_DIR / log).read_text().strip().splitlines()[-6:]
    print(f"[build_demand] {cmd[1].split('/')[-1]}: {time.time() - t:.0f} s (log: {log})")
    if p.returncode:
        print("\n".join(tail))
        raise SystemExit(p.returncode)


def main() -> int:
    cfg = load_config()
    dc = cfg["demand"]
    sumo_home()
    period = dc["warmup_s"] + dc["duration_s"]
    seed = str(dc["seed"])
    cand = DEMAND_DIR / "candidates.rou.xml"
    if "--resample" not in sys.argv or not cand.exists():
      run([sys.executable, sumo_tool("randomTrips.py"), "-n", str(NET_FILE),
         "-o", str(DEMAND_DIR / "candidates.trips.xml"), "-r", str(cand),
         "-b", "0", "-e", str(period), "-p", f"{period / dc['candidate_trips']:.6f}",
         "--fringe-factor", str(dc["fringe_factor"]), "--lanes",
         "--min-distance", str(dc["min_trip_distance_m"]), "--edge-permission", "passenger",
         "--remove-loops", "--random-routing-factor", "1.5", "--seed", seed,
         "--threads", "8", "--no-validate"], "randomTrips.log")
    run([sys.executable, sumo_tool("routeSampler.py"), "-r", str(cand),
         "--edgedata-files", str(DEMAND_DIR / "counts.edgedata.xml"),
         "--edgedata-attribute", "count", "-o", str(DEMAND_DIR / "routes.rou.xml"),
         "--mismatch-output", str(DEMAND_DIR / "sampler_mismatch.xml"),
         "-b", "0", "-e", str(period), "--seed", seed,
         "--prefix", "v", "--attributes", 'departLane="best" departSpeed="max"',
         ], "routeSampler.log")
    print((DEMAND_DIR / "routeSampler.log").read_text().strip().splitlines()[-1])
    return 0


if __name__ == "__main__":
    sys.exit(main())

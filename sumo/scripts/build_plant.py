"""Cut the controlled corridor ("plant") out of the city network.

Inputs  build/network/corridor.net.xml, tls.csv; build/demand/routes.rou.xml
Outputs build/plant/plant.net.xml      sub-network inside the box around plant.signals
        build/plant/plant.rou.xml      the city routes clipped to it (same vehicles,
                                       departure shifted to when they reach the box)
        build/plant/webster.add.xml    Webster programs for the signals in the box
        build/plant/tls.csv            the rows of tls.csv that are in the box
"""
from __future__ import annotations

import csv
import re
import subprocess
import sys

from gnvsim.paths import NET_DIR, NET_FILE, PLANT_DIR, load_config, sumo_bin, sumo_home, sumo_tool
from gnvsim.sim import PLANT_NET, PLANT_ROUTES, PLANT_WEBSTER, ROUTES


def run(cmd: list[str], log: str) -> None:
    with open(PLANT_DIR / log, "w") as f:
        rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode
    if rc:
        print((PLANT_DIR / log).read_text()[-3000:])
        raise SystemExit(rc)


def main() -> int:
    cfg = load_config()
    pc, w = cfg["plant"], cfg["webster"]
    sumo_home()
    PLANT_DIR.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(NET_DIR / "tls.csv")))
    sel = [r for r in rows if r["alias"] in pc["signals"]]
    xs, ys, m = [float(r["x"]) for r in sel], [float(r["y"]) for r in sel], pc["margin_m"]
    box = (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)

    run([sumo_bin("netconvert"), "-s", str(NET_FILE), "-o", str(PLANT_NET),
         "--keep-edges.in-boundary", ",".join(f"{v:.1f}" for v in box),
         "--no-warnings", "true"], "netconvert.log")
    run([sys.executable, sumo_tool("route/cutRoutes.py"), str(PLANT_NET), str(ROUTES),
         "--routes-output", str(PLANT_ROUTES), "--orig-net", str(NET_FILE),
         "--min-length", str(pc["min_route_edges"]), "--disconnected-action", "keep",
         "--default.departLane", "best", "--default.departSpeed", "max"], "cutRoutes.log")
    run([sys.executable, sumo_tool("tlsCycleAdaptation.py"), "-n", str(PLANT_NET),
         "-r", str(PLANT_ROUTES), "-o", str(PLANT_WEBSTER),
         "-b", str(cfg["demand"]["warmup_s"]), "-y", str(w["yellow_s"]),
         "-g", str(w["min_green_s"]), "--min-cycle", str(w["min_cycle_s"]),
         "--max-cycle", str(w["max_cycle_s"]), "-p", "webster", "--sorted"], "webster.log")

    import sumolib
    net = sumolib.net.readNet(str(PLANT_NET))
    ids = {t.getID() for t in net.getTrafficLights()}
    kept = [r for r in rows if r["tls_id"] in ids]
    with open(PLANT_DIR / "tls.csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(kept)
    missing = set(pc["signals"]) - {r["alias"] for r in kept}
    if missing:
        raise SystemExit(f"[build_plant] signals lost in the cut: {sorted(missing)}")
    nveh = len(re.findall(r"<vehicle ", PLANT_ROUTES.read_text()))
    print(f"[build_plant] box {box[2] - box[0]:.0f} x {box[3] - box[1]:.0f} m, "
          f"{len(net.getEdges())} edges, {len(ids)} signals "
          f"({', '.join(sorted(r['alias'] for r in kept))}), {nveh} vehicles")
    return 0


if __name__ == "__main__":
    sys.exit(main())

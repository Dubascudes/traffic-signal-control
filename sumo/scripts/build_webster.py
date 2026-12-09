"""Webster fixed-time programs for every signal, from the sampled demand.

Runs SUMO's tlsCycleAdaptation.py on the measured hour and writes
build/demand/webster.add.xml (programID "webster"), which every simulation loads.
"""
from __future__ import annotations

import re
import subprocess
import sys

from gnvsim.paths import DEMAND_DIR, NET_FILE, load_config, sumo_home, sumo_tool
from gnvsim.sim import ROUTES, WEBSTER


def main() -> int:
    cfg = load_config()
    w = cfg["webster"]
    sumo_home()
    cmd = [sys.executable, sumo_tool("tlsCycleAdaptation.py"), "-n", str(NET_FILE),
           "-r", str(ROUTES), "-o", str(WEBSTER), "-b", str(cfg["demand"]["warmup_s"]),
           "-y", str(w["yellow_s"]), "-g", str(w["min_green_s"]),
           "--min-cycle", str(w["min_cycle_s"]), "--max-cycle", str(w["max_cycle_s"]),
           "-p", "webster", "--sorted"]
    with open(DEMAND_DIR / "webster.log", "w") as f:
        rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode
    if rc:
        print((DEMAND_DIR / "webster.log").read_text()[-2000:])
        return rc
    n = len(re.findall(r"<tlLogic ", WEBSTER.read_text()))
    print(f"[build_webster] {n} Webster programs -> {WEBSTER}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

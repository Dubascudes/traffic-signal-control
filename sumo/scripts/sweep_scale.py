"""Find the demand scale at which the network does not jam.

    python scripts/sweep_scale.py 0.3 0.5 0.7 [--seed 1] [--jobs 8]

Runs the Webster baseline once per scale (in parallel) and writes
build/sweep/scale_<s>/{summary,stats,edgedata}.xml plus build/sweep/sweep.csv with
network-wide and corridor-approach measures over the measured hour.
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import sumolib

from gnvsim.paths import BUILD, NET_DIR, NET_FILE, load_config
from gnvsim.sim import WEBSTER, sumo_cmd

SWEEP = BUILD / "sweep"


def corridor_approaches() -> dict[str, list[str]]:
    """alias -> incoming edge ids of each corridor signal."""
    net = sumolib.net.readNet(str(NET_FILE))
    out = {}
    for r in csv.DictReader(open(NET_DIR / "tls.csv")):
        if r["on_corridor"] == "True":
            edges = {c[0].getEdge().getID() for c in net.getTLS(r["tls_id"]).getConnections()}
            out[r["alias"]] = sorted(edges)
    return out


def run(scale: float, seed: int, begin: int, end: int):
    d = SWEEP / f"scale_{scale:.2f}"
    d.mkdir(parents=True, exist_ok=True)
    add = d / "ed.add.xml"
    add.write_text(f'<additional><edgeData id="hour" file="{d / "edgedata.xml"}" '
                   f'begin="{begin}" end="{end}" excludeEmpty="true"/></additional>\n')
    cmd = sumo_cmd(seed, [WEBSTER, add], end=end, extra=[
        "--scale", str(scale), "--summary-output", str(d / "summary.xml"),
        "--summary-output.period", "300", "--statistic-output", str(d / "stats.xml")])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    return scale, d


def measure(scale: float, d, approaches, dur: float) -> dict:
    stats = ET.parse(d / "stats.xml").getroot()
    veh, tp = stats.find("vehicles").attrib, stats.find("teleports").attrib
    last = list(ET.parse(d / "summary.xml").getroot())[-1].attrib
    edges = {e.get("id"): e.attrib for e in ET.parse(d / "edgedata.xml").getroot().iter("edge")}
    row = {"scale": scale, "loaded": veh["loaded"], "inserted": veh["inserted"],
           "backlog_end": veh["waiting"], "running_end": veh["running"],
           "teleports": tp["total"], "rel_speed_end": last["meanSpeedRelative"],
           "halting_end": last["halting"]}
    for alias, ids in approaches.items():
        es = [edges[i] for i in ids if i in edges]
        # time-mean number of vehicles standing on the signal's approach edges
        row[f"{alias}_queue"] = round(sum(float(e.get("waitingTime", 0)) for e in es) /
                                      dur if es else 0.0, 1)
        row[f"{alias}_tp"] = sum(int(e.get("teleported", 0)) for e in es)
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("scales", type=float, nargs="+")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    dc = load_config()["demand"]
    begin, end = dc["warmup_s"], dc["warmup_s"] + dc["duration_s"]
    approaches = corridor_approaches()
    with ThreadPoolExecutor(a.jobs) as ex:
        done = list(ex.map(lambda s: run(s, a.seed, begin, end), a.scales))
    rows = [measure(s, d, approaches, end - begin) for s, d in done]
    with open(SWEEP / "sweep.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())

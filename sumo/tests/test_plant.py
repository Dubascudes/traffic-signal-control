"""The corridor cut exists, keeps its signals, and flows under the Webster baseline."""
import csv
import subprocess
import xml.etree.ElementTree as ET

import pytest

from gnvsim.paths import PLANT_DIR, load_config
from gnvsim.sim import PLANT_NET, PLANT_WEBSTER, sumo_cmd

pytestmark = pytest.mark.skipif(not PLANT_NET.exists(), reason="run `make plant` first")


def test_plant_keeps_its_signals():
    aliases = {r["alias"] for r in csv.DictReader(open(PLANT_DIR / "tls.csv"))}
    assert set(load_config()["plant"]["signals"]) <= aliases


def test_plant_does_not_jam_under_webster(tmp_path):
    stats = tmp_path / "stats.xml"
    subprocess.run(sumo_cmd(1, [PLANT_WEBSTER], end=4500, plant=True,
                            extra=["--statistic-output", str(stats)]), check=True)
    root = ET.parse(stats).getroot()
    assert int(root.find("teleports").get("total")) == 0
    veh = root.find("vehicles").attrib
    assert int(veh["waiting"]) < 0.01 * int(veh["inserted"])   # no entry backlog

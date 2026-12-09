"""Stage 1 checks: the network builds and its signals reconcile with FDOT."""
import csv
import subprocess
import sys

import pytest
import sumolib

from gnvsim.paths import NET_DIR, ROOT, sumo_bin

NET = NET_DIR / "corridor.net.xml"


@pytest.fixture(scope="session", autouse=True)
def built_network():
    if not NET.exists():     # the city network is not in git: `make network` rebuilds it
        pytest.skip("city network not built (run `make network`)")
    return NET


def test_net_loads_with_eight_corridor_signals():
    net = sumolib.net.readNet(str(NET), withPrograms=True)
    rows = list(csv.DictReader(open(NET_DIR / "tls.csv")))
    assert len(rows) == len(net.getTrafficLights())
    corridor = [r for r in rows if r["on_corridor"] == "True"]
    assert [r["alias"] for r in corridor] == [f"U{i}" for i in range(1, 9)]
    assert all("University" in r["streets"] for r in corridor)


def test_network_stays_inside_study_area():
    from shapely import wkt
    from shapely.geometry import Point
    import pyproj

    area = wkt.loads((NET_DIR / "boundary_utm.wkt").read_text())
    net = sumolib.net.readNet(str(NET))
    to_utm = pyproj.Transformer.from_crs(4326, 26917, always_xy=True)
    grown = area.buffer(1500)  # edges partly inside are kept whole, so allow overhang
    for nd in net.getNodes():
        lon, lat = net.convertXY2LonLat(*nd.getCoord())
        assert grown.contains(Point(*to_utm.transform(lon, lat))), nd.getID()


def test_every_tls_matches_an_fdot_signal():
    rec = NET_DIR / "signal_reconciliation.csv"
    rows = list(csv.DictReader(open(rec)))
    if not any(r["fdot_roadway"] for r in rows):
        pytest.skip("FDOT data unavailable")
    corridor = {r["alias"] for r in csv.DictReader(open(NET_DIR / "tls.csv"))
                if r["on_corridor"] == "True"}
    matched = {r["alias"] for r in rows if r["status"] == "MATCH"}
    assert corridor <= matched
    # every unmatched FDOT point must carry an explanation
    assert all(r["note"] for r in rows if r["status"] == "FDOT_ONLY")


def test_sumo_runs_headless_on_net():
    out = subprocess.run([sumo_bin("sumo"), "-n", str(NET), "--end", "30",
                          "--no-step-log", "--no-warnings"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr

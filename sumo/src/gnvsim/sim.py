"""How every SUMO run in this project is started (one place, so runs are comparable)."""
from __future__ import annotations

from gnvsim.paths import DEMAND_DIR, NET_FILE, PLANT_DIR, load_config, sumo_bin

ROUTES = DEMAND_DIR / "routes.rou.xml"
WEBSTER = DEMAND_DIR / "webster.add.xml"
# The controlled corridor cut out of the city (scripts/build_plant.py).
PLANT_NET = PLANT_DIR / "plant.net.xml"
PLANT_ROUTES = PLANT_DIR / "plant.rou.xml"
PLANT_WEBSTER = PLANT_DIR / "webster.add.xml"


def sumo_args(seed: int, additionals: list[str] | None = None, end: float | None = None,
              extra: list[str] | None = None, plant: bool = False,
              scale: float | None = None) -> list[str]:
    """Command-line options (without the binary) for a headless run with this seed.

    plant=True runs the corridor cut instead of the whole city, at the demand scale
    plant.scale from the config unless scale is given.
    """
    if plant and scale is None:
        scale = load_config()["plant"]["scale"]
    net, routes = (PLANT_NET, PLANT_ROUTES) if plant else (NET_FILE, ROUTES)
    args = ["-n", str(net), "-r", str(routes), "--seed", str(seed),
            "--step-length", "1", "--no-step-log", "true", "--no-warnings", "true",
            "--duration-log.disable", "true", "--ignore-route-errors", "true",
            "--time-to-teleport", "300", "--xml-validation", "never"]
    if additionals:
        args += ["-a", ",".join(str(a) for a in additionals)]
    if scale is not None:
        args += ["--scale", str(scale)]
    if end is not None:
        args += ["--end", str(end)]
    return args + (extra or [])


def sumo_cmd(*a, **k) -> list[str]:
    return [sumo_bin("sumo")] + sumo_args(*a, **k)

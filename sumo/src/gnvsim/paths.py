"""Project paths, config loading and SUMO tool locations."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
RAW = ROOT / "data" / "raw"
BUILD = ROOT / "build"
NET_DIR = BUILD / "network"
DEMAND_DIR = BUILD / "demand"
NET_FILE = NET_DIR / "corridor.net.xml"
PLANT_DIR = BUILD / "plant"
OUT = ROOT / "outputs"


def load_config(name: str = "corridor.yaml") -> dict:
    with open(CONFIG_DIR / name) as f:
        return yaml.safe_load(f)


def sumo_home() -> Path:
    import sumo  # eclipse-sumo wheel

    home = Path(sumo.SUMO_HOME)
    os.environ.setdefault("SUMO_HOME", str(home))
    return home


def sumo_bin(name: str) -> str:
    """Path to a SUMO binary (netconvert, sumo, ...) from the pip wheel."""
    cand = Path(sys.executable).parent / name
    if cand.exists():
        return str(cand)
    return str(sumo_home() / "bin" / name)


def sumo_tool(rel: str) -> str:
    return str(sumo_home() / "tools" / rel)

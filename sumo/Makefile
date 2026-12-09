# Rebuild everything from scripts. Raw downloads are cached under data/raw/.
PY ?= .venv/bin/python

.PHONY: setup network demand plant view sim test clean clean-raw

setup:
	uv venv --python 3.12 .venv
	uv pip install --python $(PY) -e .

network:
	$(PY) scripts/build_boundary.py
	$(PY) scripts/fetch_osm.py
	-$(PY) scripts/fetch_fdot.py signals aadt on_system   # non-fatal: reconciliation degrades gracefully
	$(PY) scripts/build_network.py
	$(PY) scripts/tls_report.py
	$(PY) scripts/plot_network_paper.py
	$(PY) scripts/plot_aadt_paper.py
	$(PY) scripts/reconcile_signals.py

demand:
	$(PY) scripts/build_counts.py
	$(PY) scripts/build_demand.py
	$(PY) scripts/build_webster.py

plant:
	$(PY) scripts/build_plant.py

# Watch the plant under the Webster baseline in the SUMO GUI (DELAY = ms per step).
DELAY ?= 50
view:
	$(PY) -c "import subprocess; from gnvsim.paths import sumo_bin; from gnvsim.sim import sumo_args, PLANT_WEBSTER; subprocess.run([sumo_bin('sumo-gui')] + sumo_args(1, [PLANT_WEBSTER], plant=True, extra=['--start', '--delay', '$(DELAY)']))"

sim:
	@echo "Stage 3 (environment) not implemented yet"; exit 1

test:
	$(PY) -m pytest -q

clean:
	rm -rf build outputs

clean-raw: clean
	rm -rf data/raw

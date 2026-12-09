# Traffic signal control under partial observability

Jordan Peper and William English, EEL 5934 Formal Methods in AI, Fall 2026.

Start with `project_walkthrough.ipynb`: it goes through the data, the SUMO simulation,
the traffic model and filter, the controller synthesis and the results, with saved
outputs.

| path | what |
|---|---|
| `multi_simulator.py` | grid traffic model and exact Bayesian filter |
| `simple_intersection.py`, `intersection_node.py` | earlier single-intersection versions |
| `belief_visualization.py`, `network_visualization.py`, `belief_figure.py`, `*.html` | belief replays |
| `belief_planner.py` | belief abstraction, specification automaton, backward induction |
| `evaluate_planner.py` | policies and Monte Carlo comparison on the model |
| `sumo_control.py` | fit the model to the SUMO plant and run the controllers on it; results in `sumo_results/` |
| `sumo/` | the SUMO testbed (package `gnvsim`): network, demand, plant, control environment; see `sumo/README.md` |
| `make_walkthrough_notebook.py`, `make_report_figures.py` | regenerate the notebook and the report figures |
| `test_belief_planner.py`, `sumo/tests/` | tests |

## Setup

```bash
cd sumo && make setup && cd ..          # sumo/.venv: SUMO 1.28, numpy, pandas, matplotlib, Jupyter (needs uv)
sumo/.venv/bin/python -m pytest -q test_belief_planner.py
(cd sumo && make test)
sumo/.venv/bin/python evaluate_planner.py             # model experiments
sumo/.venv/bin/python sumo_control.py all             # fit, plan and run on the plant (about 10 min)
```

The model code (`multi_simulator.py`, `belief_planner.py`, `evaluate_planner.py`) needs
only numpy and matplotlib.

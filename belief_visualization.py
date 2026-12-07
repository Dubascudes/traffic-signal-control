"""Export a simulation's queue beliefs as an interactive, offline chart."""

import json
from pathlib import Path

import numpy as np


def write_belief_visualization(history, signals, arrival_probabilities):
    """Save N/S/E/W beliefs, with one signal row per transition or one fixed row."""
    transitions = len(history) - 1
    signals = np.asarray(signals)
    if signals.shape == (4,):
        signals = np.broadcast_to(signals, (transitions, 4))
    elif transitions == 0 and signals.shape == (0,):
        signals = signals.reshape(0, 4)
    if signals.shape != (transitions, 4) or not np.isin(signals, (0, 1)).all():
        raise ValueError("Provide a fixed N/S/E/W vector or four binary signals per simulation transition.")

    data = json.dumps(
        {"history": history, "signalHistory": signals.astype(int).tolist(), "arrivals": arrival_probabilities},
        allow_nan=False,
    )
    output = Path(__file__).with_name("belief_distributions.html")
    output.write_text(DOCUMENT.replace("__BELIEF_DATA__", data), encoding="utf-8")
    return output


DOCUMENT = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Intersection queue beliefs</title>
  <style>
    :root {
      color-scheme: light;
      font-family: system-ui, sans-serif;
      color: #14243a;
      background: #eff3f7;
      font-variant-numeric: tabular-nums;
      --muted: #4e6075;
      --line: #dce4ee;
      --bar: #205bc7;
    }
    * { box-sizing: border-box; }
    body { margin: 0; }
    main { max-width: 68rem; margin: auto; padding: clamp(1rem, 4vw, 3rem); }
    h1, h2, p { margin: 0; }
    h1 { font-size: clamp(1.9rem, 5vw, 3rem); letter-spacing: -0.05em; }
    h2 { font-size: 1.25rem; }
    header p { margin-top: 0.3rem; color: var(--muted); }
    .timeline { display: grid; gap: 0.35rem; margin: 1.35rem 0; }
    .step-row { display: flex; justify-content: space-between; align-items: baseline; }
    label { font-weight: 650; }
    output, .ticks, .axis-label, .detail { color: var(--muted); font-size: 0.82rem; }
    input[type=range] { width: 100%; margin: 0; accent-color: var(--bar); min-height: 2rem; }
    .panels { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; }
    section {
      background: #fff;
      border: 1px solid var(--line);
      border-radius: 1rem;
      padding: clamp(0.8rem, 3vw, 1.35rem);
    }
    .panel-heading { display: flex; justify-content: space-between; align-items: start; gap: 0.5rem; }
    .detail { margin-top: 0.2rem; }
    .signal {
      padding: 0.23rem 0.55rem; border-radius: 1rem; font-size: 0.78rem; font-weight: 650;
      background: #eff3f7; color: var(--muted);
    }
    .signal[data-state="Green"] { background: #dbf4e9; color: #15563f; }
    .signal[data-state="Red"] { background: #fbe7e8; color: #862c38; }
    figure { margin: 1rem 0 0; }
    .axis-label { margin-bottom: 0.4rem; }
    .chart { display: grid; grid-template-columns: max-content minmax(0, 1fr); column-gap: 0.55rem; }
    .y-ticks { display: flex; flex-direction: column; justify-content: space-between; text-align: right; }
    .bars, .x-ticks { display: grid; grid-template-columns: repeat(var(--bins), minmax(0, 1fr)); }
    .bars {
      height: 8.5rem;
      border-block: 1px solid var(--line);
      background: repeating-linear-gradient(to bottom, transparent 0 calc(25% - 1px), var(--line) calc(25% - 1px) 25%);
    }
    .bin { display: flex; align-items: end; justify-content: center; }
    .bar {
      display: block;
      height: var(--height);
      width: 72%;
      max-width: 2.2rem;
      border-radius: 0.3rem 0.3rem 0 0;
      background: var(--bar);
      transition: height 180ms ease-out;
    }
    .x-ticks { grid-column: 2; text-align: center; margin-top: 0.3rem; }
    figcaption { text-align: center; margin: 0.35rem 0 0; }
    @media (max-width: 43rem) { .panels { grid-template-columns: minmax(0, 1fr); } }
    @media (prefers-reduced-motion: reduce) { .bar { transition: none; } }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Intersection queue beliefs</h1>
      <p>Each step shows the signals applied to reach its queue beliefs.</p>
    </header>
    <div class="timeline">
      <div class="step-row">
        <label for="step">Simulation step</label>
        <output id="step-value" for="step"></output>
      </div>
      <input id="step" type="range" min="0" step="1">
    </div>
    <div class="panels" id="panels"></div>
  </main>
  <script id="belief-data" type="application/json">__BELIEF_DATA__</script>
  <script>
    const { history, signalHistory, arrivals } = JSON.parse(document.getElementById('belief-data').textContent);
    const directions = ['North', 'South', 'East', 'West'];
    const signalLabels = ['Red', 'Green'];
    const step = document.getElementById('step');
    const stepValue = document.getElementById('step-value');
    const binCount = history.reduce((max, beliefs) => Math.max(max, ...beliefs.map(pmf => pmf.length)), 2);
    const lengths = Array.from({ length: binCount }, (_, length) => length);
    const tickInterval = binCount <= 12 ? 1 : Math.ceil((binCount - 1) / 6);
    const ticks = lengths.filter(length => length % tickInterval === 0);
    const percent = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 2 });

    const panels = directions.map((direction, index) => {
      const panel = document.createElement('section');
      panel.style.setProperty('--bins', binCount);
      panel.innerHTML = `
        <div class="panel-heading">
          <div>
            <h2>${direction}</h2>
            <p class="detail">Arrival probability ${percent.format(arrivals[index])} per step</p>
          </div>
          <span class="signal"></span>
        </div>
        <figure>
          <p class="axis-label">Belief probability</p>
          <div class="chart" role="img">
            <div class="y-ticks ticks" aria-hidden="true">
              <span>100%</span><span>75%</span><span>50%</span><span>25%</span><span>0%</span>
            </div>
            <div class="bars" aria-hidden="true">
              ${lengths.map(() => '<div class="bin"><span class="bar"></span></div>').join('')}
            </div>
            <div class="x-ticks ticks" aria-hidden="true">
              ${ticks.map(length => `<span style="grid-column: ${length + 1}">${length}</span>`).join('')}
            </div>
          </div>
          <figcaption class="axis-label">Queue length (vehicles)</figcaption>
        </figure>`;
      document.getElementById('panels').append(panel);
      return {
        chart: panel.querySelector('.chart'),
        bins: panel.querySelectorAll('.bin'),
        signal: panel.querySelector('.signal'),
      };
    });

    function renderStep() {
      const time = step.valueAsNumber;
      const appliedSignals = signalHistory[time - 1];
      stepValue.value = `${time} of ${step.max}${time === 0 ? ' · Initial belief' : ''}`;
      step.setAttribute('aria-valuetext', stepValue.value);
      panels.forEach(({ chart, bins, signal }, direction) => {
        const status = signalLabels[appliedSignals?.[direction]] ?? 'Initial';
        signal.dataset.state = status;
        signal.textContent = status;
        const belief = history[time][direction];
        const summary = [];
        bins.forEach((bin, length) => {
          const probability = belief[length] ?? 0;
          const label = probability > 0 && probability < 0.0001 ? '<0.01%' : percent.format(probability);
          const description = `${length} ${length === 1 ? 'vehicle' : 'vehicles'}: ${label}`;
          bin.title = description;
          bin.firstElementChild.style.setProperty('--height', `${100 * probability}%`);
          if (probability > 0) summary.push(description);
        });
        chart.setAttribute('aria-label', `${directions[direction]}, step ${time}. ${summary.join(', ')}`);
      });
    }

    step.max = history.length - 1;
    step.value = step.max;
    step.addEventListener('input', renderStep);
    renderStep();
  </script>
</body>
</html>
"""

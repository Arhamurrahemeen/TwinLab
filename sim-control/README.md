# TwinLab simulator control (`sim-control/`)

A small React + Vite mini-app that drives the simulator through the backend's `/sim` endpoints:
generator on/off, base-value sliders (fuel, load, temperature, humidity, vibration), fault injectors
(overheat, overload, fuel theft, consumable) and a **Demo Controls** panel with one-click demo steps
plus **Demo Reset**.

```powershell
npm ci               # first time (node_modules is gitignored)
npm run dev          # Vite picks a free port, usually http://localhost:5174
npm run build
npm run lint
```

It talks to the backend at `http://localhost:8000` (`src/api.js`, `BASE`). Start the backend and
`simulator.py` first; the simulator reads the same `sim_control` documents every tick.

- **Base values are the simulated machine's centre point.** The simulator publishes `base ± noise`
  (temperature ±1 °C, load ±2 A, humidity ±2 %), so a base set on an alert limit makes the machine flap
  between OK and CHECK. Keep a healthy machine's base inside its limits by more than the noise.
- **Demo Reset** (`POST /sim/reset`) clears alert cooldowns, switches every injector off, turns generators
  back on, zeroes run-hours and purges the last 30 minutes of alerts. It leaves base values as you set them.
- `seed_nfl.py` (repo root) re-creates the five NFL machines and resets their controls, base values included,
  to the seeded baselines.

Machines are never presented as real hardware: simulated devices carry a SIMULATED badge in both clients.

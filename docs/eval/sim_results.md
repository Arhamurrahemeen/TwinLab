# Simulator ramp test (SIMULATED data)

Pipeline check on `simulator.feature_values()`. Not evidence of accuracy on a real machine.

- Healthy run: 7 days at 1 window/min; trained on the first 70 % (7056 windows).
- Held-out healthy: 50.4 h -> **0 false P-points = 0.0 false alarms/week**.

Each fault ramps 0 to full over 6 h, then holds 6 h. RMS threshold alarm = vibration > 0.15 g.

| Fault | Engine P-point (h) | Severity at P-point | RMS threshold alarm (h) | Lead time (h) |
|---|---|---|---|---|
| imbalance | 0.37 | 0.06 | 3.47 | 3.1 |
| looseness | 0.25 | 0.04 | never | n/a |
| bearing_wear | 0.43 | 0.07 | never | n/a |

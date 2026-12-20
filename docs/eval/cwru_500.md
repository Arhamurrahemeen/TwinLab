# CWRU benchmark — 500 Hz profile

Public-dataset result (Case Western Reserve University bearing data, 12 kHz drive end, resampled). Features-only Isolation Forest, trained on healthy windows of loads 0-1 hp; test = healthy load 3 hp + all fault files. Not a claim about any real TwinLab machine.

Windows: train 236, test healthy 158, test fault 1332. Mean ± std over 5 forest seeds.

| Method | ROC-AUC | Precision | Recall | F1 | False alarms on healthy |
|---|---|---|---|---|---|
| Engine (Isolation Forest, HI < 0.5) | 1.000 ± 0.000 | 0.906 ± 0.011 | 1.000 ± 0.000 | 0.951 ± 0.006 | 0.878 ± 0.109 |
| Baseline: RMS > mean + 3σ | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |

Reference only (not re-run): Kolok et al. 2025, lab, one fault (imbalance), F1 0.715, accuracy 0.729, ROC-AUC 0.780.

## Recall by fault class (engine, mean over seeds vs RMS baseline)

| Class | Engine | RMS baseline |
|---|---|---|
| B007 | 1.000 | 0.000 |
| B014 | 1.000 | 0.000 |
| B021 | 1.000 | 0.000 |
| IR007 | 1.000 | 0.000 |
| IR014 | 1.000 | 0.000 |
| IR021 | 1.000 | 0.000 |
| OR007 | 1.000 | 0.000 |
| OR014 | 1.000 | 0.000 |
| OR021 | 1.000 | 0.000 |

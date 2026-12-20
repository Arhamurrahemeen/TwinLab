# CWRU benchmark — 500 Hz profile

Public-dataset result (Case Western Reserve University bearing data, 12 kHz drive end, resampled). Features-only Isolation Forest, trained on healthy windows of loads 0-1 hp; test = healthy load 3 hp + all fault files. Not a claim about any real TwinLab machine.

Windows: train 236, test healthy 158, test fault 1332. Mean ± std over 5 forest seeds.

| Method | ROC-AUC |
|---|---|
| Engine (Isolation Forest anomaly score) | 1.000 ± 0.000 |
| Baseline: RMS amplitude | 0.000 |

Reference only (not re-run): Kolok et al. 2025, lab, one fault (imbalance), ROC-AUC 0.780.

## Limitation: alarm threshold not reported
ROC-AUC measures how well the score separates faulty from healthy windows at any threshold. A fixed alarm threshold (health index < 0.5) is **not** reported: CWRU has almost no speed variation, so there is no twin to normalise load, and the healthy edge is set on 2 hp data while the healthy test windows are 3 hp. At that threshold the engine flags most healthy 3 hp windows, so precision/recall/F1 would be misleading. Per-machine threshold calibration is needed on a real machine and is part of the live twin path, which this benchmark does not exercise.
A 500 Hz baseline AUC below 0.5 means faults have lower low-frequency RMS than the healthy 3 hp windows.


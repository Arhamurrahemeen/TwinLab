# CWRU benchmark — 500 Hz profile

Public-dataset result (Case Western Reserve University bearing data, drive end; fault files 12 kHz, healthy baseline files 48 kHz, each resampled from its own rate). Features-only Isolation Forest (no twin), trained on healthy windows of loads 0-1 hp; test = healthy load 3 hp + all 36 fault files (drive end, fault sizes 0.007/0.014/0.021 in., inner race, ball, outer race at 6 o'clock, loads 0-3 hp; not the whole dataset). Not a claim about any real TwinLab machine.

Windows: train 54, test healthy 37, test fault 1332. Mean ± std over 5 forest seeds.

| Method | ROC-AUC |
|---|---|
| Engine (Isolation Forest anomaly score) | 0.904 ± 0.011 |
| Baseline: RMS amplitude | 0.745 |

Reference only (not re-run): Kolok et al. 2025, lab, one fault (imbalance), ROC-AUC 0.780.

## Limitation: alarm threshold not reported
ROC-AUC measures how well the score separates faulty from healthy windows at any threshold. A fixed alarm threshold (health index < 0.5) is **not** reported: CWRU has almost no speed variation, so there is no twin to normalise load, and the healthy edge is set on 2 hp data while the healthy test windows are 3 hp. At that threshold the engine flags a large share of the healthy 3 hp test windows (see the false_alarm_rate_healthy field per seed in the JSON; the healthy test set is one recording), so precision/recall/F1 would be misleading. Per-machine threshold calibration is needed on a real machine and is part of the live twin path, which this benchmark does not exercise.
Correction 2026-12-21: the first version of this script assumed 12 kHz for every file. The healthy files (97-100) are 48 kHz, so their signal was stretched four times in time and the classes could be separated by sampling rate. Those results (0.979 and 1.000) are withdrawn (docs/eval/withdrawn-single-rate/); each file is now resampled from its own rate.


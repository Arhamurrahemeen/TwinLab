"""
sim_eval.py — simulator ramp test for the twin + engine (called by `engine_eval.py --sim`).

SIMULATED data from simulator.feature_values(): this checks that the pipeline behaves (no false alarms on a long
healthy run, the engine notices ramped faults, how much earlier than an RMS threshold). It says nothing about
accuracy on a real machine.

Protocol: 7 days of healthy windows (1 per minute, load wandering 12-24 A). Train on the first 70 %.
False alarms/week: P-point onsets on the held-out 30 %. Then each fault ramps 0 -> 1 over 6 h and runs 6 h more.
Lead time = time between the engine's P-point and the first RMS-threshold alarm (limit 0.15 g, the placeholder
vibration limit used across TwinLab). "never" = the threshold never fired.
"""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import simulator as sim                                    # noqa: E402
from engine.engine_health import Tracker                   # noqa: E402
from engine.pipeline import EngineModel                    # noqa: E402

STEP_S = 60
HEALTHY_DAYS = 7
RAMP_H, HOLD_H = 6, 6
RMS_LIMIT_G = 0.15
T0_MS = 1_800_000_000_000


def load_at(i: int, rng: random.Random) -> float:
    return 18 + 5 * math.sin(2 * math.pi * i / (24 * 60)) + 2 * math.sin(2 * math.pi * i / 97) + rng.gauss(0, 0.6)


def window(i: int, ctrl: dict, rng: random.Random) -> dict:
    load = load_at(i, rng)
    f = sim.feature_values(load, ctrl, T0_MS + i * STEP_S * 1000)
    f.update(u=load, temp=28 + 0.25 * load + rng.gauss(0, 0.3))
    return f


def run_sim(out_dir: Path):
    random.seed(0)
    rng = random.Random(1)
    ctrl = {"base_values": {"vibration": 0.05}}
    n_healthy = HEALTHY_DAYS * 24 * 60
    rows = [window(i, ctrl, rng) for i in range(n_healthy)]
    n_train = int(n_healthy * 0.7)
    model = EngineModel.train(rows[:n_train], "load_current", seed=0, source="simulated")

    tr = Tracker()
    onsets, prev = 0, False
    for k, r in enumerate(rows[n_train:]):
        t = tr.update(k * STEP_S, model.assess(r)["hi_raw"])
        onsets += t["p_point"] and not prev
        prev = t["p_point"]
    held_h = (n_healthy - n_train) * STEP_S / 3600
    report = {"simulated": True, "healthy_days": HEALTHY_DAYS, "train_windows": n_train,
              "heldout_hours": round(held_h, 1), "false_p_points": int(onsets),
              "false_alarms_per_week": round(onsets / held_h * 168, 2), "faults": {}}

    for fault in sim.FAULT_NAMES:
        tr, p_at, thr_at, rho_p = Tracker(), None, None, None
        total = (RAMP_H + HOLD_H) * 3600 // STEP_S
        start_ms = T0_MS + n_healthy * STEP_S * 1000
        ctrl_f = {"base_values": {"vibration": 0.05}, "inject": {fault: {
            "active": True, "since_ts": start_ms, "until_ts": start_ms + 10**9, "ramp_s": RAMP_H * 3600}}}
        for k in range(total):
            r = window(n_healthy + k, ctrl_f, rng)
            t = tr.update(k * STEP_S, model.assess(r)["hi_raw"])
            if p_at is None and t["p_point"]:
                p_at, rho_p = k * STEP_S / 3600, min(1.0, k * STEP_S / (RAMP_H * 3600))
            if thr_at is None and r["rms"] > RMS_LIMIT_G:
                thr_at = k * STEP_S / 3600
        report["faults"][fault] = {
            "p_point_h": None if p_at is None else round(p_at, 2),
            "severity_at_p_point": None if rho_p is None else round(rho_p, 2),
            "rms_threshold_alarm_h": None if thr_at is None else round(thr_at, 2),
            "lead_time_h": None if (p_at is None or thr_at is None) else round(thr_at - p_at, 2)}

    (out_dir / "sim_results.json").write_text(json.dumps(report, indent=2))
    md = ["# Simulator ramp test (SIMULATED data)", "",
          "Pipeline check on `simulator.feature_values()`. Not evidence of accuracy on a real machine.", "",
          f"- Healthy run: {HEALTHY_DAYS} days at 1 window/min; trained on the first 70 % ({n_train} windows).",
          f"- Held-out healthy: {report['heldout_hours']} h -> **{report['false_p_points']} false P-points = "
          f"{report['false_alarms_per_week']} false alarms/week**.", "",
          f"Each fault ramps 0 to full over {RAMP_H} h, then holds {HOLD_H} h. RMS threshold alarm = vibration > {RMS_LIMIT_G} g.", "",
          "| Fault | Engine P-point (h) | Severity at P-point | RMS threshold alarm (h) | Lead time (h) |", "|---|---|---|---|---|"]
    for f, d in report["faults"].items():
        md.append(f"| {f} | {d['p_point_h'] if d['p_point_h'] is not None else 'not detected'} | {d['severity_at_p_point']} | "
                  f"{d['rms_threshold_alarm_h'] if d['rms_threshold_alarm_h'] is not None else 'never'} | "
                  f"{d['lead_time_h'] if d['lead_time_h'] is not None else 'n/a'} |")
    (out_dir / "sim_results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print(f"[OK] wrote {out_dir / 'sim_results.md'}")

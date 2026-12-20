"""
enable_engine_sim.py — add (or remove) the simulated vibration-feature sensors on a simulated machine.

    .venv\\Scripts\\python scripts\\enable_engine_sim.py                 # NFL-SITE-COMP-02, on
    .venv\\Scripts\\python scripts\\enable_engine_sim.py --off           # remove them again
    .venv\\Scripts\\python scripts\\enable_engine_sim.py OTHER-DEVICE-ID

RESTART simulator.py first (and after any update to it). An older simulator process has no feature model: it publishes
junk on vib_* topics (its generic fallback is ~50) and mixes a scalar 'vibration' in with the real one.
seed_nfl.py already includes these sensors for a fresh registry.
"""
import argparse
import json
import urllib.request

FEATURE_SENSORS = ["vibration", "vib_peak", "vib_crest", "vib_kurtosis", "vib_1x", "vib_2x", "vib_3x", "vib_resid"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("device_id", nargs="?", default="NFL-SITE-COMP-02")
    ap.add_argument("--off", action="store_true")
    ap.add_argument("--backend", default="http://localhost:8000")
    args = ap.parse_args()
    url = f"{args.backend}/devices/{args.device_id}"
    sensors = json.load(urllib.request.urlopen(url, timeout=10))["sensors"]
    if args.off:
        sensors = [s for s in sensors if s not in FEATURE_SENSORS]
    else:
        sensors = list(dict.fromkeys(sensors + FEATURE_SENSORS))
    req = urllib.request.Request(url, json.dumps({"sensors": sensors}).encode(), {"Content-Type": "application/json"}, method="PATCH")
    print(json.load(urllib.request.urlopen(req, timeout=10))["sensors"])


if __name__ == "__main__":
    main()

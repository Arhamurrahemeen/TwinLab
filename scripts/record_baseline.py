"""
record_baseline.py — train a device's twin + engine on a HEALTHY period of live data.

Run the machine healthy (rig: motor on, no added mass, tight mounts) while the stack is up, vary the speed/load
through its normal range, then:

    .venv\\Scripts\\python scripts\\record_baseline.py TL-B49244 --minutes 30

It asks the backend to fit on the last N minutes of that device's InfluxDB data (POST /devices/{id}/engine/train).
Never train on a period that contained a fault: the engine learns "healthy" from whatever it is given.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request

GUIDE = """Healthy-baseline checklist
  - the device is publishing (dashboard shows it, not NO SIGNAL)
  - no fault is injected / added mass removed / mounts tight
  - speed (rpm) or load covered its normal range: rig -> try ~4 speeds for 3-5 min each
  - at least ~100 windows (rig: ~3 min of motion; simulator: ~2 min)"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("device_id")
    ap.add_argument("--minutes", type=int, default=30)
    ap.add_argument("--backend", default="http://localhost:8000")
    args = ap.parse_args()
    print(GUIDE)
    url = f"{args.backend}/devices/{args.device_id}/engine/train?minutes={args.minutes}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="POST"), timeout=120) as r:
            body = json.load(r)
    except urllib.error.HTTPError as e:
        print(f"[ERROR] {e.code}: {e.read().decode(errors='replace')[:300]}")
        sys.exit(1)
    except OSError as e:
        print(f"[ERROR] backend unreachable at {args.backend}: {e}")
        sys.exit(1)
    if body.get("state") == "trained":
        m = body["meta"]
        print(f"[OK] trained on {body['n_rows']} windows (u={m['u_name']}, temp={'yes' if m['uses_temp'] else 'no'})")
    else:
        print(f"[NOT TRAINED] {body.get('reason')} (windows found: {body.get('n_rows', 0)})")
        sys.exit(2)


if __name__ == "__main__":
    main()

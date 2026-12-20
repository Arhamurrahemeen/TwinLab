"""
fetch_cwru.py — download the Case Western Reserve University bearing data (12 kHz drive-end set) into data/cwru/.

    .venv\\Scripts\\python scripts\\fetch_cwru.py            # all 4 loads
    .venv\\Scripts\\python scripts\\fetch_cwru.py --quick     # loads 0 and 3 hp only (about half the download)

Resumable (re-run after a dropped connection) and checked: a file counts as done only when its size matches the
server's Content-Length and it starts with the MATLAB v5 header. Source: https://engineering.case.edu/bearingdatacenter
"""
import argparse
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://engineering.case.edu/sites/default/files/{n}.mat"
OUT = Path(__file__).resolve().parent.parent / "data" / "cwru"

# file number for load 0, 1, 2, 3 hp (CWRU data centre file table, 12 kHz drive end)
NORMAL = {"normal": [97, 98, 99, 100]}
FAULTS = {
    "IR007": [105, 106, 107, 108], "B007": [118, 119, 120, 121], "OR007": [130, 131, 132, 133],
    "IR014": [169, 170, 171, 172], "B014": [185, 186, 187, 188], "OR014": [197, 198, 199, 200],
    "IR021": [209, 210, 211, 212], "B021": [222, 223, 224, 225], "OR021": [234, 235, 236, 237],
}


def file_list(quick: bool):
    out = []
    for name, nums in {**NORMAL, **FAULTS}.items():
        for load, n in enumerate(nums):
            if quick and load not in (0, 3):
                continue
            out.append((name, load, n))
    return out


def fetch(n: int, tries: int = 40) -> bool:
    dest, part = OUT / f"{n}.mat", OUT / f"{n}.mat.part"
    url = BASE.format(n=n)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            size = int(r.headers["Content-Length"])
    except (urllib.error.URLError, OSError, KeyError) as e:
        print(f"[ERROR] {n}.mat: cannot reach server ({e})")
        return False
    if dest.exists() and dest.stat().st_size == size:
        return True
    for _ in range(tries):
        have = part.stat().st_size if part.exists() else 0
        if have >= size:
            break
        req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r, open(part, "ab" if have else "wb") as f:
                if have and r.status != 206:      # server ignored the range: start again
                    f.truncate(0)
                while chunk := r.read(65536):
                    f.write(chunk)
        except (urllib.error.URLError, OSError):
            time.sleep(2)
    if not part.exists() or part.stat().st_size != size:
        print(f"[ERROR] {n}.mat incomplete — re-run to resume")
        return False
    if part.read_bytes()[:10] != b"MATLAB 5.0":
        part.unlink()
        print(f"[ERROR] {n}.mat is not a MATLAB v5 file")
        return False
    part.replace(dest)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    files = file_list(args.quick)
    ok = 0
    for name, load, n in files:
        if fetch(n):
            ok += 1
            print(f"[OK] {name} load {load} hp -> {n}.mat")
    missing_normal = [n for _, _, n in files if n in NORMAL["normal"] and not (OUT / f"{n}.mat").exists()]
    print(f"[CWRU] {ok}/{len(files)} files in {OUT}")
    sys.exit(1 if missing_normal else 0)


if __name__ == "__main__":
    main()

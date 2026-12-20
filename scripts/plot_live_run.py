"""plot_live_run.py <live-run-output.txt> [out.html] — one-page chart of a live engine run (health index over time)."""
import html, re, sys

src = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else "docs/eval/live_sim_run.html"
pts, marks = [], []
for l in open(src, encoding="utf-8").read().splitlines():
    m = re.match(r"(\S+)\s+ok\s+hi=([\d.]+) P=(\w+)", l)
    if m: pts.append((m.group(1), float(m.group(2)), m.group(3) == "True"))
    elif l.startswith("--- inject"): marks.append((len(pts), "inject " + l.split()[-1]))
    elif l.startswith("--- cleared"): marks.append((len(pts), "cleared"))
W, H, L, B = 1100, 420, 60, 50
n = len(pts)
x = lambda i: L + i * (W - L - 20) / max(n - 1, 1)
y = lambda v: H - B - v * (H - B - 30)
svg = [f'<rect x="{L}" y="{y(1)}" width="{W-L-20}" height="{y(.5)-y(1)}" fill="#e8f5e9"/>',
       f'<rect x="{L}" y="{y(.5)}" width="{W-L-20}" height="{y(0)-y(.5)}" fill="#fdecea"/>']
for v in (0, .5, 1):
    svg.append(f'<line x1="{L}" x2="{W-20}" y1="{y(v)}" y2="{y(v)}" stroke="#999" stroke-dasharray="4"/><text x="20" y="{y(v)+4}" font-size="13">{v}</text>')
def band(a, b, lab):
    svg.append(f'<rect x="{x(a)}" y="30" width="{x(b)-x(a)}" height="{H-B-30}" fill="#ffb300" opacity="0.18"/>'
               f'<text x="{x(a)+4}" y="46" font-size="13" font-weight="bold">{html.escape(lab)}</text>')
cur = None
for i, lab in marks:
    if lab.startswith("inject"): cur = (i, lab)
    elif cur: band(cur[0], i, cur[1]); cur = None
if cur: band(cur[0], n, cur[1])
svg.append('<polyline fill="none" stroke="#1f3a93" stroke-width="2" points="' + " ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v, _) in enumerate(pts)) + '"/>')
svg += [f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="3.5" fill="#c62828"/>' for i, (_, v, p) in enumerate(pts) if p]
nh = sum(1 for p in pts[:30] if p[2])
open(out, "w", encoding="utf-8").write(f'''<!doctype html><meta charset="utf-8"><title>Phase 26 live run</title><body style="font-family:system-ui;margin:24px;max-width:1150px">
<h2>Phase 26: live engine run on a SIMULATED machine (NFL-SITE-COMP-02)</h2>
<p>Blue line = health index (1 = healthy, below 0.5 = anomalous). Red dots = P-point active. Orange bands = fault injected (ramps in over 40 s).</p>
<div style="background:#fff;border:1px solid #ccc;padding:16px;display:inline-block"><svg width="{W}" height="{H}">{"".join(svg)}<text x="{W/2-60}" y="{H-12}" font-size="13">time (one point every ~2 s)</text></svg></div>
<p><b>Healthy phase:</b> {nh} P-points in the first 30 windows. <b>Training:</b> 151 healthy windows as single raw samples.</p>
<p style="color:#a00"><b>Simulated data only.</b> Not evidence of accuracy on a real machine.</p></body>''')
print(n, "points; healthy P-points in first 30:", nh)

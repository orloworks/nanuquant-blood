"""Generate a GitHub-readable speedup plot from the measured suite medians."""

import csv
import math
from pathlib import Path

root = Path(__file__).resolve().parent
with (root / "batch.csv").open() as f:
    data = {(r["dataset"], r["target"]): r for r in csv.DictReader(f)}
    rows = [r for (label, t), r in data.items() if t == "native"]
assert len(rows) == 7
pairs = [
    (
        float(r["upstream_speedup"]),
        float(data[r["dataset"], "wasm"]["upstream_speedup"]),
    )
    for r in rows
]
limit = max(1, math.ceil(max(abs(math.log2(v)) for pair in pairs for v in pair)))
svg = [
    """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 462" role="img" aria-labelledby="title desc">
<title id="title">report24 speedup by dataset</title>
<desc id="desc">Baseline elapsed time divided by hybrid time. Points right of one mean a faster hybrid package. Each suite prepares the input once.</desc>
<rect width="900" height="462" rx="12" fill="#f6f8fb"/>
<g font-family="system-ui,sans-serif" fill="#13283c">
<text x="28" y="37" font-size="21" font-weight="700">report24 speedup across 24 metrics</text>
<text x="28" y="64" font-size="14">One preparation per report · baseline time divided by hybrid time · logarithmic scale</text>"""
]
for x, title in [
    (30, "Returns"),
    (337, "Python / report24"),
    (696, "TypeScript / report24"),
]:
    svg.append(
        f'<text x="{x}" y="103" font-size="15" font-weight="700" text-anchor="{"start" if x == 30 else "middle"}">{title}</text>'
    )
for i, (r, pair) in enumerate(zip(rows, pairs)):
    y = 144 + 40 * i
    label = "SPY 8,298" if r["dataset"] == "SPY" else f"{int(r['dataset']):,}"
    svg.append(f'<text x="30" y="{y + 5}" font-size="15">{label}</text>')
    for center, v, color in zip([337, 696], pair, ["#08776b", "#5044ab"]):
        x = center + 120 * math.log2(v) / limit
        svg.append(
            f'<path d="M{center - 120} {y}h240" stroke="#d3dde6"/><path d="M{center} {y - 13}v26" stroke="#667a8c"/><path d="M{center} {y}H{x}" stroke="{color}" stroke-width="5"/><circle cx="{x}" cy="{y}" r="5" fill="{color}"/>'
        )
        svg.append(
            f'<text x="{x + (10 if v >= 1 else -10)}" y="{y + 5}" text-anchor="{"start" if v >= 1 else "end"}" font-size="14" font-weight="600" fill="{color}">{v:.2f}×</text>'
        )
for center in [337, 696]:
    for d in [-1, 0, 1]:
        svg.append(
            f'<text x="{center + d * 120}" y="421" text-anchor="middle" font-size="13">{2 ** (d * limit):g}×</text>'
        )
    svg.append(
        f'<text x="{center}" y="446" text-anchor="middle" font-size="13">← slower　　 faster →</text>'
    )
svg.append("</g></svg>")
(root / "speedup.svg").write_text("\n".join(svg) + "\n")

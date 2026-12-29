"""Regenerate the GitHub benchmark graphic and README from the measured medians."""

import csv
import json
import math
from statistics import median
from pathlib import Path

root = Path(__file__).resolve().parent
env = json.loads((root / "environment.json").read_text())
with (root / "batch.csv").open() as f:
    data = {(r["dataset"], r["target"]): r for r in csv.DictReader(f)}
datasets = [key for key in env["inputs"] if key != "stress"]
targets = ("native", "wasm")
assert set(data) == {(d, t) for d in datasets for t in targets}
assert all(float(r["upstream_speedup"]) > 0 for r in data.values())


def label(key):
    n = env["inputs"][key]["n"]
    return f"SPY · {n:,}" if key == "SPY" else f"{n:,}"


def ratio(key, target):
    return float(data[key, target]["upstream_speedup"])


def ms(value):
    n = float(value)
    return f"{n:,.3f}" if n < 10 else f"{n:,.1f}"


# The same logarithmic axis in both panels makes ratios comparable across sizes.
lo = min(0, math.floor(math.log2(min(ratio(d, t) for d, t in data))))
hi = max(1, math.ceil(math.log2(max(ratio(d, t) for d, t in data))))
svg = [
    """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 490" role="img" aria-labelledby="title desc">
<title id="title">Speedup for a complete 24-metric report</title>
<desc id="desc">Baseline median divided by report24 median, including one preparation. Exact timings appear in the benchmark table.</desc>
<rect width="960" height="490" rx="16" fill="#101d31"/>
<g font-family="system-ui,sans-serif" fill="#f1f6fc">
<text x="30" y="43" font-size="24" font-weight="700">24 metrics in one call</text>
<text x="30" y="71" font-size="15" fill="#bdccdf">Speedup over each upstream package · warm medians · one input preparation</text>
<text x="30" y="117" font-size="16" font-weight="600">Returns</text>"""
]
for i, d in enumerate(datasets):
    y = 151 + 42 * i
    if i % 2 == 0:
        svg.append(
            f'<rect x="16" y="{y - 18}" width="928" height="36" rx="6" fill="#192b44"/>'
        )
    svg.append(f'<text x="30" y="{y + 5}" font-size="16">{label(d)}</text>')
for x, target, title, color in [
    (194, "native", "Python · native Blood", "#64ddc1"),
    (586, "wasm", "TypeScript · WASM", "#b4a2ff"),
]:
    svg.append(
        f'<text x="{x}" y="117" fill="{color}" font-size="17" font-weight="700">{title}</text>'
    )

    def position(power):
        return x + 258 * (power - lo) / (hi - lo)

    for tick in range(lo, hi + 1):
        tx = position(tick)
        svg.append(
            f'<path d="M{tx} 132v290" stroke="#425572"/><text x="{tx}" y="446" text-anchor="middle" font-size="13" fill="#bdccdf">{2**tick:g}×</text>'
        )
    for i, d in enumerate(datasets):
        y = 151 + 42 * i
        speed = ratio(d, target)
        end = position(math.log2(speed))
        fill = color if speed >= 1 else "#ff9978"
        svg.append(
            f'<path d="M{position(0)} {y}H{end}" stroke="{fill}" stroke-width="8" stroke-linecap="round"/><text x="{x + 344}" y="{y + 5}" text-anchor="end" font-size="16" font-weight="600" fill="{fill}">{speed:.2f}×</text>'
        )
svg.append(
    '<text x="30" y="474" font-size="13" fill="#bdccdf">1× = equal time · each step doubles the ratio · larger is faster</text></g></svg>'
)
(root / "speedup.svg").write_text("\n".join(svg) + "\n")

largest = datasets[-1]
native, wasm = (data[largest, t] for t in targets)
section = [
    f"At **{label(largest)} returns**, one `report24` call was **{ratio(largest, 'native'):.2f}×** as fast as 24 calls in NanuQuant Python and **{ratio(largest, 'wasm'):.2f}×** as fast as 24 calls in NanuQuant TS. Both sides prepare the input once.",
    "",
    "![Native and WASM report24 speedup across seven datasets](hybrid/speedup.svg)",
    "",
    "### Median time per report (ms)",
    "",
    "| Returns | Python | Native report24 | Speedup | TypeScript | WASM report24 | Speedup |",
    "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
]
for key in datasets:
    row = f"| {label(key)} |"
    for target in targets:
        r = data[key, target]
        row += f" {ms(r['upstream_ms'])} | {ms(r['once_ms'])} | **{ratio(key, target):.2f}×** |"
    section.append(row)
section += [
    "",
    f"**What changes without a new call?** At {label(largest)} returns, 24 separate calls in the hybrid packages took {ms(native['scalar_ms'])} ms in Python and {ms(wasm['scalar_ms'])} ms in Node. The larger gains above require sharing work across metrics.",
    "",
    f"Warm medians on one logical CPU ({env['model']}, Linux x86-64, Python {env['python'].split()[0]}, Node {env['node']}). The largest case has {native['samples']} measured samples. SPY is historical. The other series are synthetic.",
]


def applications():
    observations = json.loads((root / "applications.json").read_text())
    lines = [
        "",
        "### Existing APIs with no caller changes",
        "",
        "Each row times the same function with the original package and with blood.4. Python uses 2,520 returns. Node uses four assets with 2,520 returns each. Times are medians over 50 calls on prepared inputs.",
        "",
        "| Existing call | Upstream (ms) | blood.4 (ms) | Speedup |",
        "| --- | ---: | ---: | ---: |",
    ]
    for lang, names in [
        ("Python", ("metrics_summary", "full_metrics", "generate_html_report")),
        ("Node", ("runWalkForward", "generateEfficientFrontier")),
    ]:
        for name in names:
            timings = []
            for implementation in ("upstream", "hybrid"):
                samples = observations[lang][implementation][name]
                assert len(samples) == 50 and min(samples) > 0
                timings.append(median(samples) / 1e6)
            a, b = timings
            lines.append(f"| {lang} · `{name}` | {ms(a)} | {ms(b)} | {a / b:.2f}× |")
    return lines + [
        "",
        "Ratios below 1 mean the hybrid took longer. [Workload details](hybrid/README.md#existing-api-workloads) · [Raw observations](hybrid/applications.json)",
    ]


section.extend(applications())
readme = root.parent / "README.md"
before, start, rest = readme.read_text().partition("<!-- benchmark:start -->")
_, end, after = rest.partition("<!-- benchmark:end -->")
assert start and end
readme.write_text(before + start + "\n" + "\n".join(section) + "\n" + end + after)

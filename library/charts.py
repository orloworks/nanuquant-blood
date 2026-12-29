"""Recompute the expanded-library comparison from saved observations only."""

import json
from pathlib import Path
from statistics import median

here = Path(__file__).resolve().parent
data = json.loads((here / "timings.json").read_text())
names = ["py", "native", "ts", "wasm"]
rows = []
for i in range(5):
    groups = {k: [] for k in names}
    for k, cell, j, count, ns in data["samples"]:
        idx, batch, width, metric, ready = map(int, cell.split(","))
        if idx != i:
            continue
        assert metric == ready == 0
        label = f"{batch:,} × {width:,}"
        if j >= 10:
            groups[k].append(ns / count / 1e6)
    assert all(len(v) == 50 for v in groups.values())
    py, native, ts, wasm = [median(groups[k]) for k in names]
    rows.append((label, py, native, ts, wasm, py / native, ts / wasm))
adapters = json.loads((here / "adapters.json").read_text())


def elapsed(k, n, mode):
    return (
        median(
            ns
            for target, size, method, j, ns in adapters["samples"]
            if (target, size, method) == (k, n, mode) and j >= 10
        )
        / 1e6
    )


body = ""
table = ""
for label, py, native, ts, wasm, a, b in rows:
    body += f"<section><b>{label}</b><div>"
    for name, value in [("Native", a), ("WASM", b)]:
        body += f'<div class="line"><span>{name}</span><i style="width:{value / max(r[5] for r in rows) * 75:.3f}%"></i><strong>{value:.2f}×</strong></div>'
    body += "</div></section>"
    table += (
        f"<tr><th>{label}</th>"
        + "".join(f"<td>{v:.4f}</td>" for v in [py, native, ts, wasm])
        + "</tr>"
    )
html = (
    """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NanuQuant batch benchmark</title>
<style>
body{margin:0;color:var(--foreground,inherit);font:14px/1.45 system-ui;font-variant-numeric:tabular-nums}
h2{font-size:20px;letter-spacing:-.45px;margin:0 0 4px}p{margin:0 0 13px;opacity:.8}
section{display:grid;grid-template-columns:116px 1fr;align-items:center;border-top:1px solid #8a97a84a;padding:8px 0}
.line{display:flex;align-items:center;gap:7px;font-size:12px;height:22px}
span{width:47px}i{background:#168578;height:11px;border-radius:2px;flex-shrink:1}.line+.line i{background:#6383df}
strong{min-width:48px}b,th{font-weight:550}table{width:100%;border-collapse:collapse;text-align:right;font-size:13px}td,th{padding:6px 0;border-bottom:1px solid #8a97a84a}th:first-child{text-align:left}
summary{cursor:pointer;font-weight:550;padding:9px 0}small{display:block;opacity:.76;margin-top:8px}
@media(max-width:500px){section{grid-template-columns:1fr}b{font-size:12px}table{font-size:10px}}
</style><h2>Five risk metrics in one batch</h2>
<p>Throughput relative to each baseline. Native Blood uses Python/Polars as its baseline. Blood WASM uses TypeScript. Higher is faster.</p>"""
    + body
    + """<details open><summary>Median time per batch in milliseconds</summary><table><tr><th>Series × returns</th><th>Python</th><th>Native</th><th>TS</th><th>WASM</th></tr>"""
    + table
    + """</table></details><small>One session on an Intel Core i9-13900HK. Each cell uses 50 measured blocks after 10 warmups. Includes input preparation. The two Blood targets use the fused metrics export.</small></html>"""
)
(here / "charts.html").write_text(html)
report = [
    "# Expanded library benchmark",
    "",
    "Median milliseconds per caller-inclusive batch. Each ratio divides baseline time by Blood time.",
    "",
    "| Series × returns | Python | Native | TS | WASM | Native speedup | WASM speedup |",
    "|---|---:|---:|---:|---:|---:|---:|",
]
for label, *v in rows:
    report.append(
        "| "
        + label
        + " | "
        + " | ".join(f"{x:.4f}" for x in v[:4])
        + f" | {v[4]:.2f}× | {v[5]:.2f}× |"
    )
report += [
    "",
    "## Calling the installed API",
    "",
    "Median milliseconds for the same five metrics on a single series. The adapters alternate the order of the two methods. Each measurement times one invocation, with the first ten of sixty discarded.",
    "",
    "| Target | Returns | Five calls | Batch |",
    "|---|---:|---:|---:|",
]
for k in ["native", "wasm"]:
    for n in [2520, 100000]:
        report.append(
            f"| {k} | {n:,} | {elapsed(k, n, 'separate'):.4f} | {elapsed(k, n, 'batch'):.4f} |"
        )
report += [
    "",
    f"The four-way comparison uses CPU {data['cpu']} and the original workers with the expanded native and WASM binaries. The binding diagnostic uses CPU {adapters['cpu']} on the same host. Compare within each table. The latter uses NumPy and Float64Array inputs and includes the adapter, allocation and output conversion. Neither run measures every library operation. See [scope and limitations](README.md).",
]
(here / "BENCHMARK.md").write_text("\n".join(report) + "\n")

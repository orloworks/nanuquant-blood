"""Render the measured medians as a standalone chart."""
import json
from pathlib import Path
from statistics import median

data = json.loads(Path("library/sweep.json").read_text())["samples"]
release = json.loads(Path("compat/sweep.json").read_text())["samples"]
rows = [
    ("TypeScript", "ts", "Full API"),
    ("Blood WASM", "release", "Full API"),
    ("Blood WASM", "wasm", "Packed"),
    ("Native Blood", "native", "Packed"),
]
html = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>100,000 portfolio configurations</title>
<style>
body{font:15px/1.4 system-ui,sans-serif;margin:18px;color:var(--foreground,#23364b)}
section{display:grid;grid-template-columns:8em 1fr 5em;gap:10px;align-items:center;margin:15px 0}
b{text-align:right;font-variant-numeric:tabular-nums}
small{display:block;opacity:.76}i{display:block;height:19px;border-radius:3px}
h2{font-size:19px;margin:0 0 4px}p{margin:0;font-size:13px}
@media(max-width:480px){body{font-size:13px;margin:8px}section{gap:5px}}
</style><body><h2>100,000 portfolio configurations</h2>
<p>Median elapsed time across three runs · lower is better</p>"""
for name, key, scope in rows:
    samples = release if key == "release" else [s for s in data if s["target"] == key]
    seconds = median(s["ms"] for s in samples if s["session"]) / 1000
    color = {"ts":"#8294ac","release":"#109482"}.get(key,"#5684c2")
    html += f"""<section><div>{name}<small>{scope}</small></div>
    <i style="width:{seconds/40:.3%};background:{color}"></i><b>{seconds:.2f} s</b></section>"""
html += """<p>Full API includes grid construction, ranking and sensitivity. Packed calls take
precomputed plans and return numeric arrays.</p></body></html>"""
Path("compat/chart.html").write_text(html+"\n")

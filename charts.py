from pathlib import Path
from common import shapes, targets


def charts(ms, over, labels, shape):
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Blood and NanuQuant measurements</title>
<style>
body{margin:0;font:14px/1.45 var(--font-sans,system-ui);color:var(--foreground,inherit)}
h2{font-size:16px;margin:14px 0 4px}small{opacity:.78}section{margin:0 0 17px}
.row{display:grid;grid-template-columns:105px 1fr 74px;gap:9px;align-items:center;min-height:25px}
.track{height:12px;background:var(--secondary,#8882);border-radius:3px}
.bar{height:12px;min-width:1px;border-radius:3px}
b{text-align:right;font-variant-numeric:tabular-nums;font-size:13px}
select{font:inherit;background:var(--card,Canvas);color:inherit;padding:4px;border-radius:6px;border:1px solid var(--border,#8886)}
footer{border-top:1px solid var(--border,#8886);padding-top:8px;font-size:13px}
</style><body>"""
    colors = [
        "var(--chart-1,#5379c9)",
        "var(--chart-2,#119889)",
        "var(--chart-3,#c58827)",
        "var(--chart-4,#ac67bd)",
    ]

    def chart(title, caption, values):
        block = f"<section><h2>{title}</h2><small>{caption}</small>"
        for k, x in values.items():
            block += f'<div class="row"><span>{labels[k]}</span><div class="track"><div class="bar" style="width:{100 * x / max(values.values()):.3f}%;background:{colors[targets.index(k)]}"></div></div><b>{x:,.2f}</b></div>'
        return block + "</section>"

    html += '<label>Five metrics on <select id="shape" aria-label="Workload">'
    for i in reversed(range(5)):
        html += f'<option value="{i}">{shape(i)}</option>'
    html += "</select></label>"
    for i, (a, b) in enumerate(shapes):
        html += f'<div data-index="{i}"' + (" hidden" if i != 4 else "") + ">"
        html += chart(
            "Throughput · million returns/s",
            "Higher is faster · caller inputs",
            {k: a * b / 1000 / ms(k, i) for k in targets},
        )
        unit, factor = ("µs", 1000) if i < 2 else ("ms", 1)
        html += chart(
            "Median latency · " + unit,
            "Lower is faster · caller inputs",
            {k: factor * ms(k, i) for k in targets},
        )
        html += (
            chart(
                "Median latency · " + unit,
                "Lower is faster · inputs already prepared",
                {k: factor * ms(k, i, r=1) for k in targets},
            )
            + "</div>"
        )
    html += chart(
        "Strategy risk adapter · µs",
        "2,520 daily returns · lower is faster",
        {k: ms(k, 1, 6) * 1000 for k in targets[2:]},
    )
    html += chart(
        "Peak RSS · MiB",
        "1,000 × 2,520 · maximum of three isolated runs",
        {k: over[k][3] for k in targets},
    )
    html += """<footer>Three sessions · 50 measured samples per cell per session. Both timed builds failed Sharpe and ruin drawdown parity. The follow-up fixed drawdown only.</footer>
<script>document.querySelector('select').onchange=e=>document.querySelectorAll('[data-index]').forEach(el=>el.hidden=el.dataset.index!==e.target.value)</script></body></html>"""
    Path("results/charts.html").write_text(html)

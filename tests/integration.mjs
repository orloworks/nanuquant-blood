import nq from "../dist/node.mjs";
import fs from "node:fs";
import assert from "node:assert/strict";
const data = JSON.parse(fs.readFileSync(".work/cases.json"));
const names = [
  "volatility",
  "downside_deviation",
  "max_drawdown",
  "sharpe",
  "sortino",
];
const rows = data.map((x) =>
  names.map((name) => {
    try {
      return nq.compute(name, x);
    } catch (e) {
      return e.constructor.name;
    }
  }),
);
assert.throws(() => nq.riskParity([[1], [2, 3]]), RangeError);
const cases = JSON.parse(fs.readFileSync(0));
const distribution = nq.distribution(cases[0].x);
for (const period of Object.values(distribution)) {
  assert.ok("pctPositive" in period);
  period.pct_positive = period.pctPositive;
  delete period.pctPositive;
}
const range = { start: new Date("2020-01-01"), end: new Date("2022-01-01") };
const calendars = [
  nq.fomcCalendar(range),
  nq.earningsCalendar({ ...range, symbols: ["aapl", "GOOG"] }),
].map((c) =>
  c.events.map((e) => [
    e.date.toISOString().slice(0, 10),
    e.label,
    e.symbol,
    e.afterClose,
    e.sourceUrl,
  ]),
);
const reports = cases.map(({ x, y, rate }) => [
  nq.fullMetrics(x, y, { rate }),
  nq.metricsSummary(x, y, { rate }),
]);
console.log(
  JSON.stringify({ rows, reports, distribution, calendars }, (_, v) =>
    typeof v === "number" && !Number.isFinite(v) ? String(v) : v,
  ),
);

import fs from "node:fs";
import nq from "../dist/node.mjs";
import assert from "node:assert/strict";
const read = (f) => {
  const b = fs.readFileSync(f);
  return new Float64Array(b.buffer, b.byteOffset, b.length / 8);
};
const all = [];
for (const i of [1, 2]) {
  const x = read(".work/" + i + ".bin"),
    gold = read(".work/" + i + ".gold");
  const methods = {
    separate: () => [
      nq.volatility(x),
      nq.downsideDeviation(x),
      nq.maxDrawdown(x),
      nq.sharpe(x),
      nq.sortino(x),
    ],
    batch: () => nq.batchMetrics(x),
  };
  for (let j = 0; j < 60; j++)
    for (const key of j % 2 ? ["batch", "separate"] : ["separate", "batch"]) {
      const f = methods[key];
      const t = process.hrtime.bigint();
      const result = f();
      const ns = Number(process.hrtime.bigint() - t);
      assert.equal(result.length, gold.length);
      result.forEach((v, k) =>
        assert.ok(Math.abs(v - gold[k]) <= 1e-12 + 1e-9 * Math.abs(gold[k])),
      );
      all.push(["wasm", x.length, key, j, ns]);
    }
}
console.log(JSON.stringify(all));

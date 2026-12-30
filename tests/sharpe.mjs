import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { createNanuQuant } from "../dist/_blood_bridge/adapter.mjs";
import nq from "../dist/node.mjs";

const bridge = createNanuQuant(
  new WebAssembly.Module(readFileSync("dist/nanuquant.wasm")),
);
const rows = JSON.parse(readFileSync(0, "utf8")).map((input) => {
  const x = Float64Array.from(input, (v) => v ?? NaN);
  const batch = bridge.metrics(x, x.length, 0, { length: 5, capacity: 5 });
  const single = bridge.compute(x, [], 4, 252, 0, 0, {
    length: 1,
    capacity: x.length,
  });
  assert.equal(batch.status, 1);
  assert.equal(single.status, 1);
  return [batch.values[3], single.values[0], nq.sharpe(input)];
});
bridge.dispose();
console.log(JSON.stringify(rows));

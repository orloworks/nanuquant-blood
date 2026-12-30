import { readFileSync, writeFileSync } from "node:fs";
import { strict as assert } from "node:assert";
import { createStats } from "../../../blood-stats/bindings/stats.mjs";
import { pathToFileURL } from "node:url";
const oldFile = (name) => pathToFileURL(process.env.BASELINE + "/" + name);
const { createStats: prior } = await import(
  oldFile("stats/bindings/stats.mjs")
);
const { default: oldn } = await import(oldFile("nq/dist/node.mjs"));
import newn from "../../dist/node.mjs";
const { report24: rep0 } = await import(
  oldFile("nq/.work/release-ts/dist/index.mjs")
);
import { report24 as rep1 } from "../../.work/release-ts/dist/index.mjs";
const mod = new WebAssembly.Module(
  readFileSync("../blood-stats/build/stats.wasm"),
);
const s = createStats(mod),
  old = prior(mod),
  e = new WebAssembly.Instance(mod).exports;
e.__wasm_call_ctors();
const rows = [];
for (const n of [252, 2520, 100000, 1000000]) {
  const buf = readFileSync(".work/timing/" + n + ".bin"),
    x = new Float64Array(buf.buffer, buf.byteOffset, n);
  const p = s.prepare(x),
    ptr = e.blood_alloc(8 * n, 16);
  new Float64Array(e.memory.buffer, ptr, n).set(x);
  function test(method, methods, reps) {
    const inputs = Object.entries(methods),
      samples_us = Object.fromEntries(inputs.map(([k]) => [k, []]));
    const expected = methods.old();
    for (const [k, fn] of inputs) assert.deepEqual(fn(), expected);
    for (let r = 0; r < 18; r++) {
      let j = r % inputs.length;
      for (const [k, fn] of inputs.slice(j).concat(inputs.slice(0, j))) {
        let value;
        const t = process.hrtime.bigint();
        for (let z = 0; z < reps; z++) value = fn();
        const elapsed = Number(process.hrtime.bigint() - t) / reps / 1000;
        assert.deepEqual(value, expected);
        if (r >= 3) samples_us[k].push(elapsed);
      }
    }
    const median_us = Object.fromEntries(
      inputs.map(([k]) => [k, samples_us[k].slice().sort((a, b) => a - b)[7]]),
    );
    console.log(n, method, JSON.stringify(median_us));
    rows.push({ n, method, median_us, samples_us, reps });
  }
  const reps = { 252: 1500, 2520: 250, 100000: 8, 1000000: 2 }[n];
  test(
    "variance",
    {
      old: () => old.variance(x),
      bridge: () => s.variance(x),
      prepared: () => s.variance(p),
      raw: () => e.variance_fast(ptr, n),
    },
    reps,
  );
  test(
    "median",
    {
      old: () => old.quantile(x, 0.5),
      bridge: () => s.quantile(x, 0.5),
      prepared: () => s.quantile(p, 0.5),
    },
    Math.max(1, Math.floor(reps / 8)),
  );
  test(
    "batch5",
    { old: () => oldn.batchMetrics(x), bridge: () => newn.batchMetrics(x) },
    reps,
  );
  for (const name of ["mean", "sharpe"])
    test(
      name,
      { old: () => oldn.compute(name, x), bridge: () => newn.compute(name, x) },
      reps,
    );
  test(
    "cumulative",
    {
      old: () => oldn.compute("cumulative_returns", x),
      bridge: () => newn.compute("cumulative_returns", x),
    },
    Math.max(1, Math.floor(reps / 10)),
  );
  test(
    "report24",
    { old: () => rep0(x), bridge: () => rep1(x) },
    Math.max(1, Math.floor(reps / 4)),
  );
  p.dispose();
  e.blood_free(ptr, 8 * n);
}
writeFileSync(".work/timing/wasm.json", JSON.stringify(rows, null, 2));

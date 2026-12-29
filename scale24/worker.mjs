import fs from "node:fs";
const [target, label, mode, warm, reps] = process.argv.slice(2);
const read = (p) => fs.readFileSync(p);
const names = JSON.parse(read("scale24/metrics.json"));
const buf = read(".work/scale24/" + label + ".bin");
const a = new Float64Array(buf.buffer, buf.byteOffset, buf.byteLength / 8),
  n = a.length;
let call,
  prepare = () => {};
if (target === "ts" || process.env.NQ_HYBRID) {
  const api = await import(target === "ts" ? "../.work/ts/dist/index.mjs" : "../.work/release-check/node_modules/nanuquant-ts/dist/index.mjs");
  const funcs = names.map(
    (k) =>
      api[
        k === "var"
          ? "varMetric"
          : k.replace(/_(.)/g, (_, s) => s.toUpperCase())
      ],
  );
  let x = null;
  if (mode === "ready")
    prepare = () => {
      x = Array.from(a);
    };
  call = (i) => funcs[i](x ?? Array.from(a));
} else if (mode === "ready") {
  const ops = JSON.parse(read("dist/operations.json"));
  const e = new WebAssembly.Instance(
    new WebAssembly.Module(read("dist/nanuquant.wasm")),
  ).exports;
  e.__wasm_call_ctors();
  const ptr = e.blood_alloc(16 * n, 16) >>> 0,
    end = ptr + 8 * n;
  if (!ptr) throw Error("allocation");
  prepare = () => new Float64Array(e.memory.buffer, ptr, n).set(a);
  const bound = names.map((k) => {
    const [op, q = 0] = ops[k];
    return op <= 5
      ? () => e.metrics(ptr, n, BigInt(n), op, end, 1)
      : () => e.nq(ptr, n, end, 0, op, 252, q, 0, end, n);
  });
  call = (i) => {
    if (bound[i]() !== 1) throw Error(names[i]);
    return new Float64Array(e.memory.buffer, end, 1)[0];
  };
} else {
  const { default: api } = await import("../dist/node.mjs");
  call = (i) => api.compute(names[i], a);
}
function run() {
  const times = [],
    values = [],
    outer = process.hrtime.bigint();
  prepare();
  const start = process.hrtime.bigint();
  for (let i = 0; i < 24; i++) {
    const t = process.hrtime.bigint(),
      v = call(i);
    times.push(Number(process.hrtime.bigint() - t));
    values.push(v);
  }
  times.push(Number(process.hrtime.bigint() - start));
  times.push(Number(process.hrtime.bigint() - outer));
  return [
    times,
    values.map((v) =>
      Number.isFinite(v)
        ? v
        : String(v).toLowerCase().replace("infinity", "inf"),
    ),
  ];
}
if (process.argv.includes("--blocked")) {
  prepare();
  const results = [];
  for (let i = 0; i < 24; i++) {
    for (let j = 0; j < +warm; j++) call(i);
    const samples = [];
    for (let j = 0; j < +reps; j++) {
      const t = process.hrtime.bigint();
      const v = call(i);
      samples.push([Number(process.hrtime.bigint() - t), v]);
    }
    results.push(samples);
  }
  console.log(JSON.stringify(results));
} else {
  for (let j = 0; j < +warm; j++) run();
  const samples = Array.from({ length: +reps }, run);
  console.log(JSON.stringify({ samples, rss: process.resourceUsage().maxRSS }));
}

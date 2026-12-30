import { readFileSync } from "node:fs";
import { report24 } from "../.work/release-check/node_modules/nanuquant-ts/dist/index.mjs";
const [label, mode, warm, reps] = process.argv.slice(2);
const buf = readFileSync(".work/scale24/" + label + ".bin");
const a = new Float64Array(buf.buffer, buf.byteOffset, buf.byteLength / 8);
const statuses = [];
if (+warm === 0) {
  WebAssembly.Instance = class extends WebAssembly.Instance {
    get exports() {
      const e = super.exports;
      return {
        ...e,
        nq_report24(a, b, c, d) {
          const status = e.nq_report24(a, b, c, d);
          statuses.push(status);
          return status;
        },
      };
    }
  };
}
function run() {
  const start = process.hrtime.bigint();
  const x = mode === "once" ? Array.from(a) : a;
  const prepared = process.hrtime.bigint();
  const report = report24(x);
  const end = process.hrtime.bigint();
  return [
    [Number(end - prepared), Number(end - start)],
    Object.values(report).map((v) =>
      Number.isFinite(v)
        ? v
        : String(v).toLowerCase().replace("infinity", "inf"),
    ),
  ];
}
for (let i = 0; i < +warm; i++) run();
const samples = Array.from({ length: +reps }, run);
if (
  +warm === 0 &&
  (statuses.length !== 1 || statuses[0] !== (label === "stress" ? 0 : 1))
)
  throw Error("Unexpected dispatch " + statuses);
console.log(JSON.stringify({ samples, rss: process.resourceUsage().maxRSS }));

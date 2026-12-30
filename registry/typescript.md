# nanuquant-blood-ts

Install with `npm install nanuquant-blood-ts` on Node.js 18+.

```ts
import { report24 } from "nanuquant-blood-ts";

console.log(report24([0.01, -0.02, 0.015, 0.004]));
```

This independent package uses the NanuQuant TypeScript 3.2.0 API with embedded Blood WebAssembly for supported calculations and TypeScript fallbacks elsewhere. It includes CommonJS, ES modules and type declarations.

Use `strategyFragilityReport` with after-cost returns and absolute fills or with bar-by-asset signed positions and returns. The [strategy report guide](https://github.com/orloworks/nanuquant-blood/blob/plan/benchmark/docs/strategy-fragility.md) covers execution delay, break-even costs and risk by horizon.

Use [`strategyReplay`](https://github.com/orloworks/nanuquant-blood/blob/plan/benchmark/docs/strategy-replay.md) to rerun a strategy that reacts to equity and previous fills. It compares changed decisions with the original decisions under the same execution conditions.

Blood is pre-1.0. Validate numerical results and performance against your workloads before deployment. See the [benchmarks and limitations](https://github.com/orloworks/nanuquant-blood).

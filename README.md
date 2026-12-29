# NanuQuant Blood

## Kickoff prompt

Build a reproducible benchmark in orloworks/nanuquant-blood so we can decide whether to adopt Blood for batched strategy risk calculations.

Port std, downsideDeviation and maxDrawdown to native Blood and WebAssembly. Match orloworks/nanuquant-ts at e840385a48a212bd727a957432acede842069764 on seeded and historical inputs, including edge cases. Document tolerances and fail on mismatches. Exercise the market-regimes measureStrategyRisk interface through a TypeScript adapter.

Provide one command to check parity and benchmark all three implementations. Report cold startup, warmed median and p95 latency, throughput, memory and artifact sizes across single windows and batches. Include JS/WASM transfer costs. Save raw results, toolchain versions, hardware details and a recommendation in the repo. Identify any unverified targets and reproduce blockers.

Keep production consumers unchanged and private data out of Git. A measured slowdown is a valid result.

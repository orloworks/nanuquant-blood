# Where the time goes

Use the [installed package measurements](../hybrid/RESULTS.md) for migration decisions. The [standalone study](../scale24/RESULTS.md) measures specialized functions with reusable buffers. The [original risk study](../REPORT.md) measured five metrics on batches of independent series. Those workloads have different inputs, call counts and outputs.

## Shared calculations in blood.4

The first hybrid release with all 24 scalar functions performed a read-only buffer copy on each native call. The current [binding](../bindings/nanuquant_blood.py) can borrow an aligned, contiguous Float64 input. The NumPy view keeps the input alive until the native call returns. A compatible Arrow-backed Series can expose its original storage. A strided or multi-chunk input may still need a conversion.

For reports, the new [Blood function](../library/report24.blood) receives a single series. A shared scan validates returns and produces gain, loss, wealth, drawdown and downside totals. The variance calculation uses the same reduction order that passed the Sharpe checks. Skewness, kurtosis and conditional loss share a pass. Both tail metrics reuse the same pair of quantiles. Input order stays intact because selection partitions a separate scratch buffer.

The Python wrapper retains that scratch allocation per thread. JavaScript copies input once into reusable linear memory and reads back 24 values. Both wrappers create a fresh result object on every call. This design trades retained workspace for fewer repeated allocations.

## The effect of fusion

The [batch table](../hybrid/RESULTS.md#one-report24-call-versus-24-public-calls) compares the original API, the same scalar calls through blood.4 and one report24 call. Use the first and third columns for a migration from upstream. Use [scalar_speedup](../hybrid/batch.csv) to measure the benefit of batching within the hybrid package. The batch calculation changes validation, data movement and the number of passes over each series.

For Node, compare the ready and buffer timings before changing input formats. A plain number array must be converted from the benchmark's typed input and then copied into WASM. Passing a Float64Array directly skips the intermediate array. It still transfers data to WASM.

At ten million returns the fused native report took 213 ms, essentially unchanged from the prior 213 ms. WASM took 498 ms including preparation and 244 ms directly from a Float64Array. The native ratio rose from 8.12× to 9.29× because the Python baseline took longer in this run. This does not establish a kernel improvement between releases.

## What existing callers get

With one preparation and ten million returns, 24 independent calls took 1,196 ms in hybrid Python against 1,978 ms upstream. Skewness fell from 575 to 91 ms and kurtosis from 548 to 71 ms. Individual Sharpe went the other way, from 16.2 to 49.0 ms. The hybrid took 10.4 ms at 100,000 returns against 9.2 ms upstream for the suite with repeated preparation. Which metrics you compute and how you prepare the input both matter.

In Node, the same set of 24 calls took 3,085 ms against 4,455 ms upstream at ten million returns. Kelly criterion fell from 463 to 121 ms, while Sharpe went from 165 to 205 ms. Scalar calls still run eligibility checks and copy each series into WASM.

The [existing API workloads](../hybrid/README.md#existing-api-workloads) measure complete reports, a walk-forward simulation and a frontier calculation with unchanged call sites. The summary improved 4.69×, while full and HTML reports improved 1.20×. Walk-forward evaluation improved 1.10×. The frontier took 59.4 ms versus 56.8 ms upstream, a small regression in this run. The optimizer and other work outside the kernel remain in the timing. This single session cannot isolate the cause of the gap.

## Comparing releases

At ten million returns the [blood.3 study](https://github.com/orloworks/nanuquant-blood/blob/7245bb3/hybrid/RESULTS.md) measured 1,730 ms for the original Python implementation. The same pinned source took 1,978 ms in this session. Compare against the current session's baseline. A change in a speedup ratio across runs can reflect movement in either implementation.

## Reading the comparisons

- Use [batch.csv](../hybrid/batch.csv) for upstream versus report24 and hybrid scalar calls versus report24. Compare the same input boundary. A Float64Array handed directly to the package avoids an array conversion that the ordinary JS API requires.
- Use [comparisons.csv](../hybrid/comparisons.csv) for individual calls. Per-metric medians need not sum to the median suite time.
- The [integration control](../hybrid/RESULTS.md#integration-control) compares 24 independent calls with prepared public inputs, typed buffers and resident memory. These runs vary validation, allocation, dispatch and data movement together. They cannot isolate a precise percentage for one copy or scan.
- Full reports use warm workers on one CPU. The largest case has three measured suites. Worker RSS includes runtime, allocator high-water marks and input. The benchmark excludes browser execution, startup and concurrent users.

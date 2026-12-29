# Where the time goes

Use the [installed package measurements](../hybrid/RESULTS.md) for migration decisions. The [standalone study](../scale24/RESULTS.md) measures specialized functions with reusable buffers. The [original risk study](../REPORT.md) measured five metrics on batches of independent series. Those workloads have different inputs, call counts and outputs.

## What changed in blood.3

The first hybrid release with all 24 scalar functions performed a read-only buffer copy on each native call. The current [binding](../bindings/nanuquant_blood.py) can borrow an aligned, contiguous Float64 input. The NumPy view keeps the input alive until the native call returns. A compatible Arrow-backed Series can expose its original storage. A strided or multi-chunk input may still need a conversion.

For reports, the new [Blood function](../library/report24.blood) receives a single series. A shared scan validates returns and produces gain, loss, wealth, drawdown and downside totals. The variance calculation uses the same reduction order that passed the Sharpe checks. Skewness, kurtosis and conditional loss share a pass. Both tail metrics reuse the same pair of quantiles. Input order stays intact because selection partitions a separate scratch buffer.

The Python wrapper retains that scratch allocation per thread. JavaScript copies input once into reusable linear memory and reads back 24 values. Both wrappers create a fresh result object on every call. This design trades retained workspace for fewer repeated allocations.

## The effect of fusion

On the ten-million-return input, using report24 instead of 24 scalar calls within blood.3 reduced Python latency from 1,206 to 213 ms (5.66×) and Node latency from 3,124 to 494 ms (6.32×). Against the original upstream libraries the ratios were 8.12× and 8.93×. These measure the combined advantage of shared computation, fewer conversions and a different kernel implementation.

In Node, the median report on an already prepared number array was 256 ms. Including conversion from Float64Array brought the median to 494 ms. Passing Float64Array directly took 245 ms in a separate worker. Applications that already hold typed data can avoid the extra conversion.

The fused report won at all seven measured sizes in both packages. The ten-million-point report spanned 213–214 ms for native and 490–499 ms for WASM across three samples. Run a representative consumer trial on each platform before deployment.

## What existing callers get

At ten million returns, 24 individual hybrid Python calls took 1,206 ms against 1,730 ms upstream, including one input preparation. The largest savings came from skewness and kurtosis. Individual Sharpe calls still took 50.8 ms against 17.6 ms upstream. Select the ordinary scalar API for one statistic and compare that metric directly before switching.

The [previous hybrid benchmark](../hybrid/previous.md) measured 2,106 ms for the same Python scalar workload and 1,935 ms upstream. The unchanged upstream time moved as well. These are separate sessions. Use the current run's upstream measurements when quoting gains.

At the same size, 24 individual hybrid TypeScript calls took 3,124 ms against 4,414 ms upstream. Each ordinary call still checks eligibility and copies input into WASM. The new batch path avoids repeating those steps when the caller requests all 24 metrics together.

## Reading the comparisons

- Use [batch.csv](../hybrid/batch.csv) for upstream versus report24 and hybrid scalar calls versus report24. Compare the same input boundary. A Float64Array handed directly to the package avoids an array conversion that the ordinary JS API requires.
- Use [comparisons.csv](../hybrid/comparisons.csv) for individual calls. Per-metric medians need not sum to the median suite time.
- The [integration control](../hybrid/RESULTS.md#integration-control) compares 24 independent calls with prepared public inputs, typed buffers and resident memory. These runs vary validation, allocation, dispatch and data movement together. They cannot isolate a precise percentage for one copy or scan.
- Full reports use warm workers on one CPU. The largest case has three measured suites. Worker RSS includes runtime, allocator high-water marks and input. The benchmark excludes browser execution, startup and concurrent users.

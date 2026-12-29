# Where the time goes

The package benchmark measures the cost of preserving existing API behavior. Use the [public API report](../hybrid/RESULTS.md) for migration decisions. The [standalone study](../scale24/RESULTS.md) answers a different question about specialized calls with reusable buffers.

## Python

At ten million returns, native Blood won on four of the 24 prepared calls. Skewness and kurtosis each saved more than 400 ms against SciPy. Maximum drawdown and Calmar also improved. Those savings were outweighed by slower calls elsewhere. For example, the maximum return took 60.5 ms through the hybrid wheel against 7.5 ms on Polars. VaR took 120.0 ms against 13.5 ms.

The [Python dispatch code](../compat/dispatch.py) checks finiteness and sometimes scans for the minimum and maximum. The [binding](../bindings/nanuquant_blood.py) converts a Series with `to_numpy()` and copies read-only buffers into writable ctypes storage. At ten million Float64 values, one complete copy moves 80 MB of input. A cheap reduction can spend more time validating and moving data than computing the result. Each public call starts over.

Keep Polars for simple reductions. A useful next experiment is to validate once for a group of metrics and give the native kernel a reusable read-only buffer. Measure that change against the existing API with the same data and numerical checks.

## TypeScript

For a prepared ten-million-row array, the largest time savings came from Kelly criterion, common sense ratio, payoff ratio, Calmar and tail ratio. These computations involve multiple statistics or quantile selection. Blood's [selection routine](../library/selection.blood) can find interpolated ranks without fully sorting the input. The [TypeScript dispatcher](../compat/metric.ts) still scans the array and the [WASM binding](../bindings/index.mjs) copies values to linear memory for each call. Sharpe also goes through upstream risk-free alignment before dispatch.

When every call converted its own input, the upstream suite took 9.24 s and the hybrid took 8.63 s. Reusing the array reduced those times to 4.39 s and 3.11 s. Reuse the JavaScript array when requesting a report. A future batch entry point could keep data in WASM memory between calculations. Preserve the public fallback rules for unsupported options and input types.

## Limits of attribution

At one million returns, 24 calls through the Python package took 139.3 ms versus 60.1 ms through the typed buffer binding and 58.2 ms with resident memory. The equivalent WASM measurements were 287.5, 127.5 and 116.2 ms. The largest gap in both cases occurs between the public API and the typed buffer binding.

The [integration control](../hybrid/RESULTS.md#integration-control) compares prepared public inputs, standalone typed buffers and resident memory. It changes several costs together. The measured gaps include validation, dispatch, allocation and data movement. They cannot establish a precise percentage for a particular copy or scan. Individual metric medians need not add up to the median suite time. No production traffic, browser load, network transfer or cold startup is included.

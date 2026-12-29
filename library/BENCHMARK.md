# Expanded library benchmark

Median milliseconds per caller-inclusive batch. Each ratio divides baseline time by Blood time.

| Series × returns | Python | Native | TS | WASM | Native speedup | WASM speedup |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 252 | 0.1675 | 0.0039 | 0.0106 | 0.0015 | 42.48× | 7.09× |
| 1 × 2,520 | 0.2171 | 0.0154 | 0.1458 | 0.0150 | 14.09× | 9.73× |
| 1 × 100,000 | 1.8463 | 0.5083 | 5.5322 | 0.9320 | 3.63× | 5.94× |
| 100 × 2,520 | 19.4757 | 1.3447 | 12.8301 | 2.4135 | 14.48× | 5.32× |
| 1,000 × 2,520 | 198.8835 | 13.4914 | 127.2923 | 24.9959 | 14.74× | 5.09× |

## Calling the installed API

Median milliseconds for the same five metrics on a single series. The adapters alternate the order of the two methods. Each measurement times one invocation, with the first ten of sixty discarded.

| Target | Returns | Five calls | Batch |
|---|---:|---:|---:|
| native | 2,520 | 0.1284 | 0.0335 |
| native | 100,000 | 2.5147 | 0.9324 |
| wasm | 2,520 | 0.0897 | 0.0394 |
| wasm | 100,000 | 3.6207 | 1.7107 |

The four-way comparison uses CPU 2 and the original workers with the expanded native and WASM binaries. The binding diagnostic uses CPU 19 on the same host. Compare within each table. The latter uses NumPy and Float64Array inputs and includes the adapter, allocation and output conversion. Neither run measures every library operation. See [scope and limitations](README.md).

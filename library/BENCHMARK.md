# Expanded library benchmark

Median milliseconds per caller-inclusive batch. Each ratio divides baseline time by Blood time.

| Series × returns | Python | Native | TS | WASM | Native speedup | WASM speedup |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 252 | 0.1638 | 0.0039 | 0.0103 | 0.0015 | 42.18× | 7.08× |
| 1 × 2,520 | 0.2089 | 0.0151 | 0.0961 | 0.0168 | 13.81× | 5.74× |
| 1 × 100,000 | 1.7428 | 0.4966 | 5.3433 | 0.9174 | 3.51× | 5.82× |
| 100 × 2,520 | 19.5764 | 1.2878 | 12.5662 | 2.4044 | 15.20× | 5.23× |
| 1,000 × 2,520 | 200.3253 | 13.1197 | 123.6540 | 24.6598 | 15.27× | 5.01× |

## Calling the installed API

Median milliseconds for the same five metrics on a single series. The adapters alternate the order of the two methods. Each measurement times one invocation, with the first ten of sixty discarded.

| Target | Returns | Five calls | Batch |
|---|---:|---:|---:|
| native | 2,520 | 0.1171 | 0.0335 |
| native | 100,000 | 2.5178 | 0.9293 |
| wasm | 2,520 | 0.0909 | 0.0401 |
| wasm | 100,000 | 3.5962 | 1.6970 |

The four-way comparison uses CPU 2 and the original workers with the expanded native and WASM binaries. The binding diagnostic uses CPU 19 on the same host. Compare within each table. The latter uses NumPy and Float64Array inputs and includes the adapter, allocation and output conversion. Neither run measures every library operation. See [scope and limitations](README.md).

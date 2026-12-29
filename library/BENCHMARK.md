# Expanded library benchmark

Median milliseconds per caller-inclusive batch. Each ratio divides baseline time by Blood time.

| Series × returns | Python | Native | TS | WASM | Native speedup | WASM speedup |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 252 | 0.1686 | 0.0039 | 0.0105 | 0.0015 | 43.11× | 7.17× |
| 1 × 2,520 | 0.2097 | 0.0153 | 0.1010 | 0.0169 | 13.67× | 5.99× |
| 1 × 100,000 | 1.8273 | 0.5011 | 5.8300 | 0.9281 | 3.65× | 6.28× |
| 100 × 2,520 | 19.6792 | 1.3287 | 13.0643 | 2.4206 | 14.81× | 5.40× |
| 1,000 × 2,520 | 204.1051 | 15.6230 | 160.8279 | 28.3335 | 13.06× | 5.68× |

## Calling the installed API

Median milliseconds for the same five metrics on a single series. The adapters alternate the order of the two methods. Each measurement times one invocation, with the first ten of sixty discarded.

| Target | Returns | Five calls | Batch |
|---|---:|---:|---:|
| native | 2,520 | 0.1407 | 0.0367 |
| native | 100,000 | 2.6837 | 0.9888 |
| wasm | 2,520 | 0.0938 | 0.0419 |
| wasm | 100,000 | 3.7266 | 1.7492 |

The four-way comparison uses CPU 2 and the original workers with the expanded native and WASM binaries. The binding diagnostic uses CPU 19 on the same host. Compare within each table. The latter uses NumPy and Float64Array inputs and includes the adapter, allocation and output conversion. Neither run measures every library operation. See [scope and limitations](README.md).

# nanuquant-blood

Install with `pip install nanuquant-blood` on Linux x86-64 with glibc 2.36 or newer and Python 3.10+.

```python
import nanuquant_blood as nq
import numpy as np

print(nq.report24(np.array([0.01, -0.02, 0.015, 0.004])))
```

This independent package uses the NanuQuant 0.17.0 Python API with native Blood kernels for supported calculations and upstream fallbacks elsewhere. Polars expressions use `.blood_metrics` and `.blood_ind` so you can also import the original NanuQuant.

Use `strategy_fragility_report` with after-cost returns and absolute fills or with bar-by-asset signed positions and returns. The [strategy report guide](https://github.com/orloworks/nanuquant-blood/blob/plan/benchmark/docs/strategy-fragility.md) covers execution delay, break-even costs and risk by horizon.

Use [`strategy_replay`](https://github.com/orloworks/nanuquant-blood/blob/plan/benchmark/docs/strategy-replay.md) to rerun a strategy that reacts to equity and previous fills. It compares changed decisions with the original decisions under the same execution conditions.

Blood is pre-1.0. Validate numerical results and performance against your workloads before deployment. See the [benchmarks and limitations](https://github.com/orloworks/nanuquant-blood).

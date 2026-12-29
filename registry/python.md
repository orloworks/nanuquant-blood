# nanuquant-blood

Install with `pip install nanuquant-blood` on Linux x86-64 with glibc 2.36 or newer and Python 3.10+.

```python
import nanuquant_blood as nq
import numpy as np

print(nq.report24(np.array([0.01, -0.02, 0.015, 0.004])))
```

This independent package uses the NanuQuant 0.17.0 Python API with native Blood kernels for supported calculations and upstream fallbacks elsewhere. Polars expressions use `.blood_metrics` and `.blood_ind` so you can also import the original NanuQuant.

Blood is pre-1.0. Validate numerical results and performance against your workloads before deployment. See the [benchmarks and limitations](https://github.com/orloworks/nanuquant-blood).

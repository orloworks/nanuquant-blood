# Binding overhead

Run `./hybrid/bridge/run.sh` from the NanuQuant Blood root after building
the standalone and hybrid packages and running `./compat/check.sh`. Build
[Blood Stats](https://github.com/orloworks/blood-stats/commit/88b2fd2800850be03756293d4fa750c23c88868b)
in the adjacent `../blood-stats` directory first. Both repositories need
local history containing the old commits below. Use Python 3.10+ for the
build scripts. Set `BLOOD` to an absolute compiler path outside Linux.

The script extracts the old adapters from [NanuQuant Blood](https://github.com/orloworks/nanuquant-blood/commit/70586b5467a0f0887749b3395a48aaf207bc7918)
and [Blood Stats](https://github.com/orloworks/blood-stats/commit/e113df29843a9e4b70e14839df7603bd235ad82c).
It runs the old and migrated adapters over identical native and Wasm
binaries, using the same inputs in one process for each host. The Python
report benchmark binds the respective native providers directly to avoid
loading two upstream packages under the same module name. Both providers
must accept the input. Wasm uses the built ESM reports.

For each length, seed 72 generates centered log returns with a total drift
of 0.15. Python writes the same binary64 values used by Node. The timed
portion includes a public method call and result materialization. It
excludes setup, imports, data generation, training and assertions. The
host inputs are NumPy arrays and Float64Arrays, with Polars Series for
the Python report. Each session rotates the order of implementations,
warms up three rounds and records 15 rounds. Results in
`.work/timing/native.json` and `.work/timing/wasm.json` retain all samples,
repetition counts and the median of three session medians in microseconds.

| Case | Operation |
| --- | --- |
| variance | Sample variance with ddof 1. Raw uses a pointer to resident data without adapter checks. |
| median | Exact 0.5 quantile. NumPy uses quantile with linear interpolation. |
| batch5 | One series, five metrics per call |
| mean and sharpe | Registered scalar operations with default options |
| cumulative | Cumulative returns, one host result per observation |
| report24 | One fused report with all 24 named fields |

Prepared Wasm timings reuse an immutable input copied into module memory
before the timer starts. Raw and prepared numbers only describe workloads
that can keep the same data resident. Compare the old and bridge columns
for ordinary calls. Measurements are wall-clock estimates on the machine
running the script. Small deltas can vary across sessions.

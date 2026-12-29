# Hybrid release and rollout

**Status** — blood.4 is a deployment candidate. This repository builds and tests replacement packages. It does not change downstream services, publish to registries or enable traffic.

## Compiler risk

[Blood 0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26) is pre-alpha. Its release notes document breaking changes, including changes that can compile with different behavior. The [upstream project](https://github.com/anomalyco/blood#readme) also identifies gaps in ownership checking. Treat a compiler change as a port. Review the migration notes, rebuild both outputs from the same sources, verify the native ABI and WASM exports against the bindings, and rerun the correctness and performance suites. Never swap in a newer shared library or WASM module under older bindings.

The native wheel loads code into the Python process. A crash can terminate the worker. A silent numerical error can produce a plausible result on either platform. Neither is handled by ordinary eligibility checks. The [benchmark](../hybrid/RESULTS.md) measured blood.4 on Linux and Node. The [existing API workloads](../hybrid/README.md#existing-api-workloads) cover fixed examples of HTML generation, frontier optimization and walk-forward evaluation. Recheck the configurations and input sizes used by each consumer.

## Build a verified bundle

Run the release script from a clean standalone checkout with the [prerequisites](quickstart.md).

```sh
./compat/release.sh
```

The script verifies the pinned compiler archive, builds Linux x86-64 and wasm32 release targets, installs both archives in isolated environments, runs the compatibility checks and emits a versioned directory under `dist/releases/`. It records Git revisions, compiler identity and artifact checksums. A failed check stops packaging. Use the checksums from the trusted build together with the exact wheel and npm tarball. Retain the previous lockfiles, original packages and the previous known-good deployment.

## What changes automatically

- Python `metrics_summary` and `full_metrics` share one native call per eligible input series. HTML generation delegates to `full_metrics`. Fields outside the fused set, including benchmark comparisons and statistical tests, keep the original calculations.
- TypeScript walk-forward and efficient-frontier calculations reuse the fused metrics for each eligible portfolio series. The original ulcer index calculation, optimizer, window selection and result structure stay in place.
- The [explicit report API](report24.md) remains available. Independent scalar calls keep their existing interfaces. Nondefault annualization, risk-free rates, unsupported data and unavailable runtimes use the original scalar path where needed.

## Roll out and recover

1. Install the archived candidates in a separate worker pool using the same dependencies as the evaluation environment. Run the [quickstart](quickstart.md) and reproduce the [benchmark](../hybrid/README.md) on the destination hardware.
2. Compare representative reports with an isolated, unmodified upstream worker. Check every field, ordering, missing and nonfinite classifications, exception behavior and portfolio decisions. The benchmark tolerance for finite metrics is `1e-12 + 1e-9 * abs(reference)`. Include custom settings, nulls, constant series, losing periods, multi-chunk inputs and peak production sizes.
3. Before expanding traffic, check cold starts, peak memory and sustained concurrency. Native scratch space is retained per thread and WASM memory per instance. A throughput win on a single warm CPU does not cover these costs.
4. On divergence, traps, crashes or unacceptable resource use, return traffic to the previous pool. For Python, `NANUQUANT_BLOOD=0` disables Blood dispatch in the hybrid wheel. For a full rollback restore the original packages and lockfiles, then restart workers or redeploy the JS bundle. Recheck a known report and investigate affected outputs before retrying.

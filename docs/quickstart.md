# Try the hybrid packages

The compatibility builds in `dist/compat` keep the upstream import names. Use a separate environment since both distributions replace their upstream counterparts. The Linux wheel includes a native shared object. The npm archive includes ESM, CommonJS, type declarations and an embedded WASM module. Neither consumer needs the Blood compiler.

## Separate Python and npm packages

To keep upstream installed, run the build steps below and then create and verify the independent archives.

```sh
python3 registry/build.py
./registry/check.sh
python -m pip install dist/registry/pypi/*.whl
npm install ./dist/registry/npm/*.tgz
```

Use [`import nanuquant_blood as nq`](../registry/python.md) or [`import { report24 } from "nanuquant-blood-ts"`](../registry/typescript.md). The Python package registers `.blood_metrics` and `.blood_ind` on Polars expressions. Check the wheel filename for the minimum glibc version. Both packages use the same blood.4 calculations as the compatibility builds.

## Build and verify

Work from the repository root on Linux x86-64 with glibc. Install Git, Bash, Python 3.12, uv, Node.js with npm, GitHub CLI, tar, sha256sum, Clang and LLD 19 including wasm-ld, and a C development toolchain. The measured Node version was 26.14.0. You need read access to [NanuQuant](https://github.com/orloworks/nanuquant), [NanuQuant TS](https://github.com/orloworks/nanuquant-ts) and the [Blood compiler release](https://github.com/anomalyco/blood/releases/tag/v0.0.26). The setup script verifies the compiler archive and checks out pinned revisions. No market data account is required for this benchmark.

```sh
./setup.sh --hybrid
./library/build.sh
python3 compat/build.py
./compat/check.sh
```

The checks install the generated packages under `.work/`, run both upstream suites and check dispatch. Five optional Composer integration tests need external access and skip without it. The Python suite skips one undefined sample deviation case. A failed check should block a consumer trial.

## Python

The following example uses daily fractional returns. A value of 0.01 represents a 1% gain.

```sh
uv venv .work/demo --python 3.12
uv pip install --python .work/demo/bin/python dist/compat/nanuquant-0.17.0+blood.4-*.whl
.work/demo/bin/python - <<'PY'
import polars as pl
import nanuquant as nq

returns = pl.Series("returns", [0.01, -0.02, 0.015, 0.004])
report = nq.report24(returns)
print(report["sharpe"], report["max_drawdown"])
PY
```

Set `NANUQUANT_BLOOD=0` to run upstream calculations inside the wheel, or `NANUQUANT_BLOOD_SHARPE=0` to disable only the native Sharpe path. The wheel uses the original dependencies. The demo resolves current dependencies. For benchmark comparisons use the frozen environment created by the checks.

## JavaScript and TypeScript

```sh
npm install --prefix .work/demo-js "$PWD"/dist/compat/nanuquant-ts-3.2.0-blood.4.tgz
(
  cd .work/demo-js
  node --input-type=module <<'JS'
import { report24 } from "nanuquant-ts";

const returns = [0.01, -0.02, 0.015, 0.004];
const report = report24(returns);
console.log(report.sharpe, report.maxDrawdown);
JS
)
```

WASM loads on the first eligible call. Hosts without WASM use the original TypeScript implementation. Check [dispatch and fallback rules](../compat/README.md) before interpreting application timings.

See [report24](report24.md) for all fields and the conditions for fusion.

## Rollback

Keep the original lockfiles and installed package versions. Restore them and rebuild the consumer environment to remove the hybrid packages. The examples use disposable directories and do not modify another repository.

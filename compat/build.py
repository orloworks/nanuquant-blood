"""Build API-compatible release candidates from the pinned, unmodified inputs."""

import base64
import json
import shutil
import subprocess
from pathlib import Path

from install import install_python, install_ts
import replay

root = Path.cwd()
work = root / ".work"
dist = root / "dist"
out = dist / "compat"
out.mkdir(exist_ok=True)


def stage(name, files):
    src = work / name
    sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=src, text=True
    ).strip()
    repo = "nanuquant" if name == "py" else "nanuquant-ts"
    if f"fetch {name} {repo} {sha}" not in Path("setup.sh").read_text():
        raise ValueError(f"Unpinned {name} checkout")
    subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=src, check=True)
    dst = work / ("release-" + name)
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir()
    for item in [*files, "README.md", "LICENSE", "LICENSE-gs-quant", "NOTICE"]:
        path = src / item
        if path.is_dir():
            shutil.copytree(
                path, dst / item, ignore=shutil.ignore_patterns("__pycache__")
            )
        else:
            shutil.copy(path, dst)
    readme = dst / "README.md"
    readme.write_text(
        Path("compat/README.md").read_text() + "\n\n" + readme.read_text()
    )
    return dst


def replace(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"Unexpected upstream source in {path}: {old}")
    path.write_text(source.replace(old, new))


def build_python():
    dst = stage("py", ["pyproject.toml", "nanuquant"])
    pkg = dst / "nanuquant"
    binding = pkg / "_blood"
    binding.mkdir()
    shutil.copy(dist / "nanuquant_blood.py", binding / "__init__.py")
    shutil.copytree(
        dist / "_blood_bridge",
        binding / "_blood_bridge",
        ignore=shutil.ignore_patterns("__pycache__", "*.so", "_accelerated.c"),
    )
    for item in [
        "nanuquant.h",
        "polars-profile.json",
        "libnanuquant.so",
        "event_calendars.py",
        "_exact.py",
        "LICENSE-scipy",
        "LICENSE-ts",
        "NOTICE",
        *[p.name for p in dist.glob("*.json") if p.name != "package.json"],
    ]:
        shutil.copy(dist / item, binding)
    project = dst / "pyproject.toml"
    replace(project, 'dynamic = ["version"]', 'version = "0.17.0+blood.4"')
    replace(
        project,
        'requires = ["hatchling", "hatch-vcs"]',
        'requires = ["hatchling==1.27.0"]',
    )
    replace(
        project,
        '    "Operating System :: OS Independent",',
        '    "Operating System :: POSIX :: Linux",',
    )
    replace(
        project,
        '''[tool.hatch.version]
source = "vcs"

[tool.hatch.build.hooks.vcs]
version-file = "nanuquant/_version.py"''',
        """[tool.hatch.build.hooks.custom]""",
    )
    shutil.copy("compat/hatch_build.py", dst)
    (pkg / "_version.py").write_text("""__version__ = version = '0.17.0+blood.4'
__version_tuple__ = version_tuple = (0, 17, 0, 'blood.4')
__commit_id__ = commit_id = None
""")
    install_python(pkg)
    replay.install_python(pkg)
    replace(
        pkg / "indicators/core.py",
        "    if arr.shape[0] >= period:\n        windows = sliding_window_view(arr, period)\n        rows = max(1, _MDD_BLOCK_FLOATS // period)",
        """    from nanuquant._dispatch import backend
    if len(arr) >= period and (_blood := backend()) is not None and np.isfinite(arr).all() and (arr > 0).all():
        return pl.Series(s.name, _blood.compute("window_max_drawdown", arr, param=period),
                         dtype=pl.Float64)
    if arr.shape[0] >= period:\n        windows = sliding_window_view(arr, period)\n        rows = max(1, _MDD_BLOCK_FLOATS // period)""",
    )
    subprocess.run([work / "py/.venv/bin/python", "compat/wheels.py", dst, out], check=True)


def build_ts():
    dst = stage(
        "ts",
        [
            "src",
            "tests",
            "tsconfig.json",
            "vitest.config.ts",
            "package.json",
            "API.md",
            "CHANGELOG.md",
        ],
    )
    (dst / "node_modules").symlink_to(work / "ts/node_modules")
    manifest = dst / "package.json"
    data = json.loads(manifest.read_text())
    assert data["version"] == "3.2.0"
    data["version"] += "-blood.4"
    data["private"] = True
    data["files"].extend(["LICENSE-scipy", "NOTICE-blood"])
    manifest.write_text(json.dumps(data, indent=2))
    shutil.copy(dist / "LICENSE-scipy", dst)
    shutil.copy(dist / "NOTICE", dst / "NOTICE-blood")
    src = dst / "src"
    install_ts(src)
    replay.install_ts(src)
    shutil.copy("compat/blood.ts", src)
    encoded = base64.b64encode((dist / "nanuquant.wasm").read_bytes()).decode()
    (dst / "adapter.mjs").write_text(f"""
import {{createNanuQuant}} from '../../dist/index.mjs'
let api
function instance() {{
  api ??= createNanuQuant(Uint8Array.from(atob('{encoded}'), c => c.charCodeAt(0)))
  return api
}}
export function packedReport(x) {{ return instance().packedReport(x) }}
export function packedSign(x) {{ return instance().compute('sharpe_relation',x) }}
export function packedMoves(x,param,periods) {{
  return instance().compute('move_drawdowns',x,[],{{param,periods}})
}}
export function packedStress(x,y,param,rate) {{
  return instance().compute('stress_interval',x,y,{{param,rate}})
}}
export function packedHorizon(x,param,rate) {{
  return instance().compute('horizon_risk',x,[],{{param,rate}})
}}
export function scalar(name,x,periods,param) {{
  return instance().compute(name,x,[],{{periods,param,rate:0}})
}}
export function scores(x, plans) {{
  return instance().compute('run_plateau_sweep', x, plans)
}}
""")
    subprocess.run(
        [
            "node_modules/.bin/esbuild",
            "adapter.mjs",
            "--bundle",
            "--format=esm",
            "--outfile=src/adapter.js",
        ],
        cwd=dst,
        check=True,
    )
    (src / "adapter.d.ts").write_text(
        "export function packedMoves(x:number[],source:number,attempts:number):number[];\n"
        "export function packedSign(x:number[]):[number,number];\n"
        "export function packedStress(x:Float64Array,y:Float64Array,param:number,rate:number):[number,number];\nexport function packedHorizon(x:number[],param:number,rate:number):number[];\nexport function packedReport(x:number[]|Float64Array): Float64Array | undefined;\nexport function scalar(name:string,x:number[],periods:number,param?:number):number;\nexport function scores(x:number[][], plans:number[][]):number[];\n"
    )
    holdings = src / "portfolio/holdings.ts"
    replace(
        holdings,
        'import { getConfig } from "../config";',
        'import { getConfig } from "../config";\nimport { tryReport24 } from "../report24";',
    )
    replace(
        holdings,
        "  return {\n    annualizedReturn: cagr(rets, { periodsPerYear }),",
        """  const packed = periodsPerYear === 252 ? tryReport24(rets) : undefined;
  if (packed) return {
    annualizedReturn: packed.cagr,
    volatility: packed.volatility,
    maxDrawdown: packed.maxDrawdown,
    sharpe: packed.sharpe,
    sortino: packed.sortino,
    calmar: packed.calmar,
    ulcerIndex: ulcerIndex(rets),
  };
  return {
    annualizedReturn: cagr(rets, { periodsPerYear }),""",
    )
    plateau = src / "portfolio/plateau.ts"
    replace(
        plateau,
        "  for (const config of configs) {",
        """  const packed = bloodSweep(configs, strategyReturns, backtestReturns);
  let index = 0;
  for (const config of configs) {
    const offset = 4 * index++;""",
    )
    replace(
        plateau,
        "const result = runRebalanceBacktest(",
        """const result = packed ? {
        sharpe: packed[offset], maxDrawdown: packed[offset + 1],
        calmar: packed[offset + 2], totalReturn: packed[offset + 3],
      } : runRebalanceBacktest(""",
    )
    plateau.write_text('import { bloodSweep } from "../blood";\n' + plateau.read_text())
    subprocess.run(["npm", "run", "build"], cwd=dst, check=True)
    subprocess.run(
        ["npm", "pack", "--silent", "--pack-destination", out], cwd=dst, check=True
    )


build_python()
build_ts()

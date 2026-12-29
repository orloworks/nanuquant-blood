"""Build API-compatible release candidates from the pinned, unmodified inputs."""

import base64
import json
from pathlib import Path
import shutil
import subprocess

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
    for item in [
        "libnanuquant.so",
        "event_calendars.py",
        "LICENSE-scipy",
        "LICENSE-ts",
        "NOTICE",
        *[p.name for p in dist.glob("*.json") if p.name != "package.json"],
    ]:
        shutil.copy(dist / item, binding)
    project = dst / "pyproject.toml"
    replace(project, 'dynamic = ["version"]', 'version = "0.17.0+blood.1"')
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
    (pkg / "_version.py").write_text("""__version__ = version = '0.17.0+blood.1'
__version_tuple__ = version_tuple = (0, 17, 0, 'blood.1')
__commit_id__ = commit_id = None
""")
    replace(
        pkg / "core/performance.py",
        "import math",
        'import math\nimport os\n\n_BLOOD_SHARPE = os.environ.get("NANUQUANT_BLOOD_SHARPE") == "1"',
    )
    replace(
        pkg / "core/performance.py",
        "    mean_excess = excess.mean()",
        """    if (_BLOOD_SHARPE and config.ddof == 1 and ann_factor == 252 and excess.dtype == pl.Float64
            and len(excess) >= 2 and excess.is_finite().all()
            and excess.max() - excess.min() > 1e-8 * max(1, excess.abs().max())):
        from nanuquant import _blood
        return _blood.compute("sharpe", excess, periods=252, rate=0)
    mean_excess = excess.mean()""",
    )
    replace(
        pkg / "indicators/core.py",
        "    if arr.shape[0] >= period:\n        windows = sliding_window_view(arr, period)\n        rows = max(1, _MDD_BLOCK_FLOATS // period)",
        """    if len(arr) >= period and np.isfinite(arr).all() and (arr > 0).all():
        from nanuquant import _blood
        return pl.Series(s.name, _blood.compute("window_max_drawdown", arr, param=period),
                         dtype=pl.Float64)
    if arr.shape[0] >= period:\n        windows = sliding_window_view(arr, period)\n        rows = max(1, _MDD_BLOCK_FLOATS // period)""",
    )
    subprocess.run(["uv", "build", "--wheel", "--out-dir", out], cwd=dst, check=True)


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
    data["version"] += "-blood.1"
    data["private"] = True
    data["files"].extend(["LICENSE-scipy", "NOTICE-blood"])
    manifest.write_text(json.dumps(data, indent=2))
    shutil.copy(dist / "LICENSE-scipy", dst)
    shutil.copy(dist / "NOTICE", dst / "NOTICE-blood")
    src = dst / "src"
    shutil.copy("compat/blood.ts", src)
    encoded = base64.b64encode((dist / "nanuquant.wasm").read_bytes()).decode()
    (dst / "adapter.mjs").write_text(f"""
import {{createNanuQuant}} from '../../dist/index.mjs'
let api
export function scores(x, plans) {{
  api ??= createNanuQuant(Uint8Array.from(atob('{encoded}'), c => c.charCodeAt(0)))
  return api.compute('run_plateau_sweep', x, plans)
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
        "export function scores(x:number[][], plans:number[][]):number[];\n"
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

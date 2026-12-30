"""Package the blood.4 hybrid builds under independent registry names."""

import json
import re
import shutil
import subprocess
from pathlib import Path

version = "0.4.0"
url = "https://github.com/orloworks/nanuquant-blood"
out = Path("dist/registry").resolve()
stage = Path(".work/registry").resolve()
for directory in (stage, out):
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir()
(out / "npm").mkdir()
py = stage / "python"
shutil.copytree(".work/release-py", py, ignore=shutil.ignore_patterns("__pycache__"))
pkg = (py / "nanuquant").rename(py / "nanuquant_blood")
for file in pkg.rglob("*.py*"):
    if file.suffix not in (".py", ".pyi"):
        continue
    source = re.sub(
        r"(?<![\w/-])nanuquant\b(?!\.h\b)", "nanuquant_blood", file.read_text()
    )
    if file.name == "namespace.py":
        source = source.replace(".metrics.", ".blood_metrics.").replace(
            ".ind.", ".blood_ind."
        )
    if file.name == "namespace.py" or file == pkg / "_blood/__init__.py":
        source = source.replace('"metrics"', '"blood_metrics"').replace(
            '"ind"', '"blood_ind"'
        )
    file.write_text(source)
(pkg / "_version.py").write_text(
    f"__version__ = version = {version!r}\n"
    f"__version_tuple__ = version_tuple = {tuple(map(int, version.split('.')))!r}\n"
    "__commit_id__ = commit_id = None\n"
)
meta = py / "pyproject.toml"
header, extras = meta.read_text().split("[project.urls]")
assert "0.17.0+blood.4" in header
header = header.replace('"nanuquant"', '"nanuquant-blood"').replace(
    "0.17.0+blood.4", version
)
header = header.replace(
    "Institutional quantitative analytics at Polars speed.",
    "NanuQuant with native Blood kernels and Polars fallbacks.",
)
extras = extras[
    extras.index("[project.optional-dependencies]") : extras.index(
        "[tool.hatch.build.targets.wheel]"
    )
]
meta.write_text(
    header
    + f'[project.urls]\nRepository = "{url}"\nIssues = "{url}/issues"\n\n'
    + extras.replace("nanuquant[", "nanuquant-blood[")
    + '[tool.hatch.build.targets.wheel]\npackages = ["nanuquant_blood"]\n\n[tool.hatch.build.hooks.custom]\n'
)
shutil.copy("registry/python.md", py / "README.md")
subprocess.run([".work/py/.venv/bin/python", "compat/wheels.py", py, stage], check=True)
subprocess.run(
    [
        "uvx",
        "--with",
        "patchelf",
        "auditwheel",
        "repair",
        *stage.glob("*.whl"),
        "-w",
        out / "pypi",
    ],
    check=True,
)

ts = stage / "typescript"
ts.mkdir()
src = Path(".work/release-ts")
data = json.loads((src / "package.json").read_text())
assert data["version"] == "3.2.0-blood.4"
for key in ("scripts", "private", "devDependencies"):
    data.pop(key, None)
data.update(
    name="nanuquant-blood-ts",
    version=version,
    homepage=url,
    description="NanuQuant with embedded Blood WebAssembly and TypeScript fallbacks",
    repository={"type": "git", "url": f"git+{url}.git"},
    bugs={"url": f"{url}/issues"},
)
data["files"] = [f for f in data["files"] if f not in ("CHANGELOG.md", "API.md")]
for name in data["files"]:
    if name == "dist":
        shutil.copytree(src / name, ts / name)
    elif name != "README.md":
        shutil.copy(src / name, ts / name)
shutil.copy("registry/typescript.md", ts / "README.md")
(ts / "package.json").write_text(json.dumps(data, indent=2) + "\n")
subprocess.run(
    ["npm", "pack", "--silent", "--ignore-scripts", "--pack-destination", out / "npm"],
    cwd=ts,
    check=True,
)

"""Run pinned tests with no reference implementation in either package tree."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
work = root / ".work"
dist = root / "dist"
stage = work / "pure-audit"
stage.mkdir(exist_ok=True)
subprocess.run(
    [
        "uv",
        "sync",
        "--frozen",
        "--extra",
        "dev",
        "--extra",
        "reports",
        "--no-install-project",
        "--python",
        "3.12.16",
    ],
    cwd=work / "py",
    env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(work / "pure-venv")},
    check=True,
)
results = {}
for lang in ("py", "ts"):
    src = work / lang
    dst = stage / lang
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir()
    shutil.copytree(
        src / "tests", dst / "tests", ignore=shutil.ignore_patterns("__pycache__")
    )
    if lang == "py":
        shutil.copytree(src / "scripts", dst / "scripts")
        shutil.copy(src / "pyproject.toml", dst)
        with ZipFile(next(dist.glob("nanuquant_blood-*.whl"))) as archive:
            archive.extractall(dst)
        pkg = dst / "nanuquant"
        next(dst.rglob("nanuquant_blood")).rename(pkg)
        cmd = [
            work / "pure-venv/bin/python",
            "-m",
            "pytest",
            "-o",
            "addopts=",
            "--continue-on-collection-errors",
            "-q",
            "--tb=line",
            "--junitxml=report.xml",
            "tests/test_indicators.py" if "--indicators" in sys.argv else "tests",
        ]
    else:
        (dst / "node_modules").symlink_to(src / "node_modules")
        shutil.copy(src / "vitest.config.ts", dst)
        (dst / "blood").mkdir()
        subprocess.run(
            [
                "tar",
                "-xzf",
                next(dist.glob("nanuquant-blood-*.tgz")),
                "-C",
                dst / "blood",
                "--strip-components=1",
            ],
            check=True,
        )
        for path in (src / "src").rglob("*.ts"):
            stub = dst / path.relative_to(src)
            stub.parent.mkdir(exist_ok=True, parents=True)
            entry = os.path.relpath(dst / "blood/node.mjs", stub.parent)
            stub.write_text(f'export * from "{entry}";\n')
        cmd = [
            "node_modules/.bin/vitest",
            "run",
            "--minWorkers=1",
            "--maxWorkers=4",
            "--reporter=junit",
            "--outputFile=report.xml",
        ]
        if "--indicators" in sys.argv:
            cmd.append("tests/indicators.test.ts")
    with (dst / "log").open("w") as log:
        proc = subprocess.run(
            cmd,
            cwd=dst,
            stdout=log,
            stderr=subprocess.STDOUT,
            env={
                **os.environ,
                "PYTHONPATH": "",
                "POLARS_MAX_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
            },
        )
    report = ET.parse(dst / "report.xml")
    cases = report.findall(".//testcase")
    counts = {
        tag: sum(c.find(tag) is not None for c in cases)
        for tag in ("failure", "error", "skipped")
    }
    counts["passed"] = len(cases) - sum(counts.values())
    counts["exit"] = proc.returncode
    counts["suite_errors"] = [
        suite.get("name")
        for suite in report.findall(".//testsuite")
        if suite.find("failure") is not None or suite.find("error") is not None
    ]
    failures = {}
    for case in cases:
        if case.find("failure") is not None or case.find("error") is not None:
            name = case.get("classname", "") or case.get("name")
            failures[name] = failures.get(name, 0) + 1
    if "--indicators" not in sys.argv:
        (root / f"pure/{lang}-failures.json").write_text(
            json.dumps(failures, indent=2, sort_keys=True) + "\n"
        )
    results[lang] = counts
    print(lang, counts, flush=True)
if "--indicators" not in sys.argv:
    (root / "pure/audit.json").write_text(json.dumps(results, indent=2) + "\n")
sys.exit(
    any(r["exit"] or r["suite_errors"] or not r["passed"] for r in results.values())
)

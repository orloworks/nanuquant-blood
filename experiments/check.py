"""Compare installed Python, Node, native and WASM against a saved P6 witness."""

import importlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from history import blocks
from propose import propose
from scenarios import evaluate, prepare

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REGISTRY = "--registry" in sys.argv
PACKAGE = "nanuquant_blood" if REGISTRY else "nanuquant"
JS = "nanuquant-blood-ts" if REGISTRY else "nanuquant-ts"
api = importlib.import_module(PACKAGE)
native = importlib.import_module(PACKAGE + "._blood")
consumer = ROOT / ".work" / ("registry-check" if REGISTRY else "release-check")
subprocess.run(
    [
        ROOT / ".work/ts/node_modules/.bin/esbuild",
        HERE / "scenarios.ts",
        "--platform=node",
        "--format=cjs",
        f"--outfile={consumer / 'scenarios.cjs'}",
    ],
    check=True,
)
js = """
const {prepare, evaluate} = require('./scenarios.cjs');
const [input, replies] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const api = require(process.argv[1]);
const enabled = replies.map(reply => evaluate(input, reply, api));
globalThis.WebAssembly = undefined;
const disabled = replies.map(reply => evaluate(input, reply, api));
console.log(JSON.stringify([prepare(input), enabled, disabled]));
"""


def compare(actual, expected, path="root"):
    if isinstance(expected, dict):
        assert actual.keys() == expected.keys(), path
        for key in expected:
            compare(actual[key], expected[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert len(actual) == len(expected), path
        for i, (a, e) in enumerate(zip(actual, expected, strict=True)):
            compare(a, e, f"{path}[{i}]")
    elif isinstance(expected, float):
        assert type(actual) in (int, float) and math.isfinite(actual), path
        assert abs(actual - expected) <= 1e-12 + 1e-9 * abs(expected), path
    else:
        assert type(actual) is type(expected) and actual == expected, path


def verify(case, replies):
    request = prepare(case)
    js_request, enabled, disabled = json.loads(
        subprocess.check_output(
            ["node", "-e", js, JS],
            cwd=consumer,
            input=json.dumps([case, replies]),
            text=True,
        )
    )
    assert js_request == request
    with patch.object(native, "compute", wraps=native.compute) as compute:
        reports = [evaluate(case, reply, api) for reply in replies]
        assert sum(
            c.args[0] == "move_drawdowns" for c in compute.call_args_list
        ) == len(replies)
        compute.reset_mock()
        with patch.dict(os.environ, NANUQUANT_BLOOD="0"):
            scalar = [evaluate(case, reply, api) for reply in replies]
        compute.assert_not_called()
    for output in [scalar, enabled, disabled]:
        compare(output, reports)
    return reports


case = json.loads((HERE / "example.json").read_text())
witness = json.loads((HERE / "witness.json").read_text())
request = prepare(case)
replies = [json.loads((HERE / "proposals.json").read_text()), propose(request)]
reports = verify(case, replies)
compare(reports[0], witness)
for report in reports:
    assert report["matched_attempts"]
    assert report["baseline"]["verified"] == 0 and report["proposed"]["verified"] == 2

# A delay of one session can join two long spells below the same peak.
spy = next(
    case for ticker, start, case in blocks() if (ticker, start) == ("SPY", "1994-01-04")
)
request = prepare(spy)
assert (
    request["returns_sha256"]
    == "4b89a27e454887cd8041958c99fc1fa087f6a5febe5a9bcc78a26d40a919b657"
)
(report,) = verify(spy, [propose(request)])
assert report["matched_attempts"] and report["baseline"]["verified"] == 0
assert report["proposed"]["verified"] == 5 and report["proposed"]["best"] == 0
first = report["proposed"]["candidates"][0]
assert first["order"][165:167] == [166, 165] and first["changed_metrics"] == []
before, after = report["before"], first["after"]
assert (before["longest_underwater"], after["longest_underwater"]) == (143, 185)
assert (before["deepest"]["recovery_index"], after["deepest"]["recovery_index"]) == (
    165,
    207,
)
compare(
    after["horizons"][0]["expected_shortfall"],
    before["horizons"][0]["expected_shortfall"],
)
print(
    f"Offline proposals and all replay fields matched in {PACKAGE} and {JS} with and without Blood"
)

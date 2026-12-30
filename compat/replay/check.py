"""Check the portable fixture and temporary backports while the host pins predate replay."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path("tests/fixtures/risk_diagnostics_v1.json")
STRATEGY = Path("tests/fixtures/strategy_fragility_v1.json")
REPLAY = Path("tests/fixtures/strategy_replay_v1.json")
MANIFEST = ROOT / "tests/fixtures/risk_diagnostics_v1.manifest.json"


def check(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Digest mismatch for {path}")


def verify(hosts=None):
    manifest = json.loads(MANIFEST.read_text())
    check(ROOT / REPLAY, manifest["strategy_replay_sha256"])
    check(ROOT / STRATEGY, manifest["strategy_fragility_sha256"])
    check(ROOT / FIXTURE, manifest["fixture_sha256"])
    corpus = json.loads((ROOT / FIXTURE).read_text())
    if corpus["profile"]["metrics"] != json.loads(
        (ROOT / "scale24/metrics.json").read_text()
    ):
        raise ValueError("Unexpected daily metric order")
    spy = json.loads((ROOT / "hybrid/environment.json").read_text())["inputs"]["SPY"]
    if spy != {"sha256": corpus["spy"]["returns_sha256"], "n": corpus["spy"]["rows"]}:
        raise ValueError("Unexpected SPY source")
    for name, host in manifest["hosts"].items():
        for module, digest in host["modules"].items():
            check(ROOT / "compat/replay" / Path(module).name, digest)
            if hosts:
                check(hosts / host["repository"] / module, digest)
        for file, digest in host["experiments"].items():
            check(ROOT / "experiments" / file, digest)
            if hosts:
                check(hosts / host["repository"] / "experiments" / file, digest)
        pinned = ROOT / ".work" / name / FIXTURE
        if pinned.exists():
            check(pinned, manifest["fixture_sha256"])
        if hosts:
            source = hosts / host["repository"]
            check(source / REPLAY, manifest["strategy_replay_sha256"])
            check(source / STRATEGY, manifest["strategy_fragility_sha256"])
            check(source / FIXTURE, manifest["fixture_sha256"])
    print("Risk diagnostics fixtures and replay modules verified")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else None)

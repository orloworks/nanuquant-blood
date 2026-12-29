"""Check reproducibility metadata against the prepared checkout."""

import hashlib
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / "scale24"
manifest = json.loads((out / "environment.json").read_text())
for directory, commit in manifest["commits"].items():
    repo = root / ".work" / directory
    assert (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()
        == commit
    )
    subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=repo, check=True)
for name, h in manifest["hashes"].items():
    assert hashlib.sha256((root / name).read_bytes()).hexdigest() == h, name
for name, meta in manifest["inputs"].items():
    f = root / ".work" / "scale24" / (name + ".bin")
    assert f.stat().st_size == 8 * meta["n"]
    assert hashlib.sha256(f.read_bytes()).hexdigest() == meta["sha256"], name
print("Verified pinned checkouts, target binaries and dataset hashes")

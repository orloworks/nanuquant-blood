"""Check that measurements, archives, and the binary files in dist agree."""

from pathlib import Path
import hashlib
import json
import sys
import tarfile
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


dist = Path("dist")
record = json.loads(Path("library/timings.json").read_text())
assert len(record["samples"]) == 1200
for i, h in record["inputs"].items():
    assert digest(Path(f".work/{i}.bin").read_bytes()) == h
# Match the compiled Bridge wheel selected by tests/packages.sh.
tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
[archive] = dist.glob(f"nanuquant_blood-0.1.0-{tag}-*.whl")
with zipfile.ZipFile(archive) as wheel:
    [lib] = [
        entry
        for entry in wheel.namelist()
        if entry.endswith("nanuquant_blood/libnanuquant.so")
    ]
    native = wheel.read(lib)
with tarfile.open(dist / "nanuquant-blood-0.1.0.tgz") as archive:
    wasm = archive.extractfile("package/nanuquant.wasm").read()
for name, data in [("libnanuquant.so", native), ("nanuquant.wasm", wasm)]:
    assert data == (dist / name).read_bytes()
    assert digest(data) == record["binaries"][name]
    print(name, len(data), "bytes", digest(data))

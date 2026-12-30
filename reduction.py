"""Select the Polars arithmetic used by a native and Wasm artifact pair."""

import json
import os
from pathlib import Path
import platform
import sys


def stage_reduction(destination, metadata):
    host = (platform.system(), platform.machine())
    default = "apple-arm64" if host == ("Darwin", "arm64") else "x86-64"
    profile = os.environ.get("NQ_POLARS_PROFILE", default)
    if profile not in {"apple-arm64", "x86-64"}:
        raise ValueError("NQ_POLARS_PROFILE must be apple-arm64 or x86-64")
    source = Path(__file__).with_name("risk").joinpath("lib.blood")
    data = source.read_text()
    selector = "priv fn apple_arm64() -> bool { false }"
    if data.count(selector) != 1:
        raise ValueError("Missing or ambiguous Polars reduction selector")
    if profile == "apple-arm64":
        data = data.replace(selector, selector.replace("false", "true"))
    destination.write_text(data)
    metadata.write_text(json.dumps({"polars": "1.37.1", "profile": profile}) + "\n")
    print("Polars reduction profile", profile, flush=True)


if __name__ == "__main__":
    stage_reduction(Path(sys.argv[1]), Path(sys.argv[2]))

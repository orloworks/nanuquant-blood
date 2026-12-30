"""Build a portable wheel plus an ABI-specific wheel from the same staged package."""

from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
import zipfile


def build(source, output):
    (adapter,) = source.glob("*/_blood/_blood_bridge")
    binary = "_accelerated" + sysconfig.get_config_var("EXT_SUFFIX")
    compiled = Path("dist/_blood_bridge", binary)
    if not compiled.is_file():
        raise RuntimeError(f"Rebuild the native adapter with {sys.executable}")
    target = adapter / binary
    command = [
        "uv",
        "build",
        "--wheel",
        "--python",
        sys.executable,
        "--out-dir",
    ]
    for accelerated in (False, True):
        with TemporaryDirectory(dir=output) as temp:
            if accelerated:
                target.write_bytes(compiled.read_bytes())
            try:
                subprocess.run([*command, temp], cwd=source, check=True)
            finally:
                target.unlink(missing_ok=True)
            tag = (
                f"cp{sys.version_info.major}{sys.version_info.minor}"
                if accelerated
                else "py3"
            )
            (wheel,) = Path(temp).glob(f"*-{tag}-*.whl")
            with zipfile.ZipFile(wheel) as archive:
                modules = [p for p in archive.namelist() if "/_accelerated." in p]
                if modules != (
                    [str(target.relative_to(source))] if accelerated else []
                ):
                    raise RuntimeError(f"Incorrect adapter files in {wheel}: {modules}")
            wheel.replace(output / wheel.name)


if __name__ == "__main__":
    build(*[Path(p).resolve() for p in sys.argv[1:]])

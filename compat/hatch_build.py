from pathlib import Path
import platform
import re
import subprocess
import sys
from sysconfig import get_platform
from hatchling.builders.hooks.plugin.interface import BuildHookInterface
from packaging.tags import sys_tags


class PlatformWheel(BuildHookInterface):
    def initialize(self, version, build_data):
        build_data["pure_python"] = False
        target = get_platform().replace("-", "_").replace(".", "_")
        (native,) = Path(self.root).glob("*/_blood/libnanuquant.so")
        if sys.platform == "darwin":
            info = subprocess.check_output(["otool", "-l", native], text=True)
            major, minor = re.search(r"minos (\d+)\.(\d+)", info).groups()
            target = f"macosx_{major}_{minor}_{platform.machine()}"
        tag = "py3-none"
        if any(native.parent.glob("_blood_bridge/_accelerated.*.so")):
            python = next(sys_tags())
            tag = f"{python.interpreter}-{python.abi}"
        build_data["tag"] = f"{tag}-{target}"

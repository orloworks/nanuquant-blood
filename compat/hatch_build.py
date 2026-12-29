from sysconfig import get_platform
from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class PlatformWheel(BuildHookInterface):
    def initialize(self, version, build_data):
        build_data["pure_python"] = False
        build_data["tag"] = "py3-none-" + get_platform().replace("-", "_").replace(
            ".", "_"
        )

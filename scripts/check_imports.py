import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
PROJECT_FILES = [
    "adapter/pyproject.toml",
    "plugins/*/pyproject.toml",
    "speech/*/pyproject.toml",
]
CONTRACT = """
[tool.importlinter]
root_packages = {packages}

[[tool.importlinter.contracts]]
name = "Plugins, speech layer and adapter never import each other"
type = "independence"
modules = {packages}
"""


def package_of(project: Path) -> str:
    markers = list(project.glob("src/*/__init__.py"))
    if len(markers) != 1:
        sys.exit(f"{project}: expected exactly one package in src")
    return markers[0].parent.name


def main() -> int:
    projects = [file.parent for pattern in PROJECT_FILES for file in ROOT.glob(pattern)]
    packages = json.dumps(sorted(package_of(project) for project in projects))
    with tempfile.TemporaryDirectory() as folder:
        config = Path(folder) / "importlinter.toml"
        config.write_text(CONTRACT.format(packages=packages))
        command = ["lint-imports", "--no-logo", "--no-cache", str(config)]
        return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())

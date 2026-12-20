"""Check package, runtime, manifest and release tag together on Python 3.11+."""
import json
import os
import runpy
import tomllib
from pathlib import Path


root = Path(__file__).resolve().parents[1]
project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
version = project["version"]
manifest = json.loads((root / "server.json").read_text())
runtime = runpy.run_path(str(root / "src/topicboard/__init__.py"))["__version__"]
if runtime != version or manifest["version"] != version:
    raise SystemExit("Version mismatch across package, server and runtime")
for package in manifest["packages"]:
    if package["version"] != version or package["identifier"] != project["name"]:
        raise SystemExit("Unexpected registry package or version")
if os.environ.get("GITHUB_EVENT_NAME") == "release" and os.environ.get("GITHUB_REF_NAME") != "v" + version:
    raise SystemExit("Release tag must match the package version")
print(project["name"], version)

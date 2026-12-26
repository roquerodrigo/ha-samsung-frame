import json
import tomllib
from pathlib import Path

import homeassistant
import samsungtvws
from packaging.requirements import Requirement

ROOT = Path(__file__).parent.parent
MANIFEST = ROOT / "custom_components" / "samsung_frame" / "manifest.json"
LIBRARY = samsungtvws.__name__


def _requirement(requirements: list[str]) -> Requirement:
    [requirement] = [
        parsed for parsed in map(Requirement, requirements) if parsed.name == LIBRARY
    ]
    return requirement


def _manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _version_of_home_assistant() -> str:
    components = Path(homeassistant.__file__).parent / "components"
    core = _manifest(components / "samsungtv" / "manifest.json")
    [pin] = _requirement(core["requirements"]).specifier
    assert pin.operator == "=="
    return pin.version


def test_the_tests_run_on_the_version_home_assistant_pins():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    tested = _requirement(pyproject["dependency-groups"]["dev"])
    assert str(tested.specifier) == f"=={_version_of_home_assistant()}"


def test_the_manifest_asks_for_at_least_that_version():
    """An exact pin of a library of Home Assistant is refused by hassfest."""
    requirement = _requirement(_manifest(MANIFEST)["requirements"])
    assert str(requirement.specifier) == f">={_version_of_home_assistant()}"


def test_the_debug_log_includes_the_library():
    assert _manifest(MANIFEST)["loggers"] == [LIBRARY]

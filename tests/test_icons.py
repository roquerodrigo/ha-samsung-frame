import json
from pathlib import Path

COMPONENT_DIR = Path(__file__).parent.parent / "custom_components" / "samsung_frame"


def _read(name: str) -> dict:
    return json.loads((COMPONENT_DIR / name).read_text(encoding="utf-8"))


def test_every_action_has_an_icon():
    icons = _read("icons.json")
    assert icons["services"].keys() == _read("translations/en.json")["services"].keys()
    for action, icon in icons["services"].items():
        assert icon["service"].startswith("mdi:"), action

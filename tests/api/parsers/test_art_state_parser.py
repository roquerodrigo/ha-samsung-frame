import pytest

from custom_components.samsung_frame.api import SamsungFrameApiClientError
from custom_components.samsung_frame.api.parsers import parse_art_state
from custom_components.samsung_frame.models import SamsungFrameArtState


@pytest.mark.parametrize(
    ("reported", "art_mode"),
    [("on", True), ("off", False), ("standby", None), (None, None), ({}, None)],
)
def test_only_on_and_off_are_known_art_modes(reported, art_mode):
    assert parse_art_state(reported, {"content_id": "MY_F0001"}) == (
        SamsungFrameArtState(art_mode=art_mode, current_artwork_id="MY_F0001")
    )


@pytest.mark.parametrize("artwork", [{}, {"content_id": ""}, {"content_id": None}])
def test_no_artwork_selected(artwork):
    assert parse_art_state("on", artwork).current_artwork_id is None


@pytest.mark.parametrize("artwork", [None, "MY_F0001", []])
def test_an_unexpected_artwork_is_an_error(artwork):
    with pytest.raises(SamsungFrameApiClientError):
        parse_art_state("on", artwork)

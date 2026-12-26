import pytest

from custom_components.samsung_frame.api import SamsungFrameApiClientError
from custom_components.samsung_frame.api.parsers import parse_photo_list


def test_the_content_ids_keep_their_order():
    listed = [{"content_id": "MY_F0002"}, {"content_id": "MY_F0001"}]
    assert parse_photo_list(listed) == ("MY_F0002", "MY_F0001")


def test_an_empty_list_is_valid():
    assert parse_photo_list([]) == ()


def test_a_photo_without_an_id_does_not_hide_the_others():
    listed = [{}, "MY_F0003", {"content_id": None}, {"content_id": "MY_F0001"}]
    assert parse_photo_list(listed) == ("MY_F0001",)


@pytest.mark.parametrize("listed", [None, {}, [{}], ["MY_F0001"]])
def test_an_unexpected_answer_is_an_error(listed):
    with pytest.raises(SamsungFrameApiClientError):
        parse_photo_list(listed)

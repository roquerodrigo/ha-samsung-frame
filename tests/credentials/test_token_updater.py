import pytest
from homeassistant.config_entries import ConfigEntryState

from custom_components import samsung_frame

from ..conftest import HOST, TOKEN


@pytest.fixture
def report_token(setup_integration):
    """Return what the client calls when the TV changes its token."""
    return samsung_frame.SamsungFrameApiClient.call_args.kwargs["on_token_changed"]


@pytest.mark.parametrize("token", ["renewed-token", None])
async def test_a_changed_token_is_stored_without_a_reload(
    hass, setup_integration, report_token, token
):
    report_token(token)
    await hass.async_block_till_done()
    assert dict(setup_integration.data) == {"host": HOST, "token": token}
    assert setup_integration.state is ConfigEntryState.LOADED
    samsung_frame.SamsungFrameApiClient.assert_called_once()


async def test_every_renewal_is_stored(setup_integration, report_token):
    report_token("second-token")
    report_token("third-token")
    assert setup_integration.data["token"] == "third-token"


async def test_the_token_of_a_new_pairing_is_kept(
    hass, setup_integration, report_token
):
    """The old client may still find its own token revoked while it closes."""
    assert setup_integration.data["token"] == TOKEN
    hass.config_entries.async_update_entry(
        setup_integration, data={"host": HOST, "token": "paired-again"}
    )
    report_token(None)
    assert setup_integration.data["token"] == "paired-again"

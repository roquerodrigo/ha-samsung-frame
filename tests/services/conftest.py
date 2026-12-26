import pytest

from custom_components.samsung_frame.const import DOMAIN


@pytest.fixture
def call_action(hass):
    """Call an action of the integration and wait for its response."""

    async def call(action, data, *, return_response=False):
        return await hass.services.async_call(
            DOMAIN, action, data, blocking=True, return_response=return_response
        )

    return call

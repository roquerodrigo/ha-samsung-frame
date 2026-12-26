"""Config flow for samsung_frame."""

from typing import TYPE_CHECKING, cast

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.core import callback

from .api import (
    SamsungFrameApiClient,
    SamsungFrameApiClientAuthenticationError,
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)
from .const import DOMAIN, LOGGER
from .flows import SamsungFrameOptionsFlow, build_host_schema
from .identity import SamsungFrameDeviceIdentity

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .models import (
        SamsungFrameConfigData,
        SamsungFrameConfigEntry,
        SamsungFrameDeviceInfo,
        SamsungFrameHostInput,
    )


class SamsungFrameFlowHandler(ConfigFlow, domain=DOMAIN):
    """
    Config flow for Samsung The Frame.

    Setup happens in two steps: the host is checked over REST first, then the
    remote control channel is opened for the user to approve on the TV screen,
    which is what hands out the token every later Art Mode connection presents.
    """

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow state shared between the steps."""
        self._host: str | None = None
        self._device_name: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: SamsungFrameConfigEntry,  # noqa: ARG004 -- part of the signature Home Assistant calls
    ) -> SamsungFrameOptionsFlow:
        """Return the options flow handler."""
        return SamsungFrameOptionsFlow()

    # Home Assistant declares ``dict[str, Any] | None`` for the input of the
    # steps; the narrower type is what the form schema guarantees.
    async def async_step_user(  # type: ignore[override]
        self,
        user_input: SamsungFrameHostInput | None = None,
    ) -> ConfigFlowResult:
        """Ask for the address of the TV."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            device_info, errors = await self._async_read_device_info(host)
            if device_info is not None:
                await self.async_set_unique_id(device_info.device_id)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                self._host = host
                self._device_name = device_info.name
                return await self.async_step_pair()

        return self.async_show_form(
            step_id="user",
            data_schema=build_host_schema(
                user_input[CONF_HOST] if user_input else None
            ),
            errors=errors,
        )

    async def async_step_pair(
        self,
        user_input: Mapping[str, str] | None = None,
    ) -> ConfigFlowResult:
        """Pair with the TV once the user is ready to approve the request."""
        errors: dict[str, str] = {}
        host = cast("str", self._host)
        device_name = cast("str", self._device_name)

        if user_input is not None:
            token, errors = await self._async_pair(host)
            if not errors:
                data: SamsungFrameConfigData = {"host": host, "token": token}
                return self.async_create_entry(title=device_name, data=dict(data))

        return self.async_show_form(
            step_id="pair",
            description_placeholders={"name": device_name},
            errors=errors,
        )

    async def async_step_reauth(
        self,
        entry_data: Mapping[str, str],  # noqa: ARG002 -- part of the signature Home Assistant calls
    ) -> ConfigFlowResult:
        """Pair again when the TV stops accepting the stored token."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input: Mapping[str, str] | None = None,
    ) -> ConfigFlowResult:
        """
        Ask the user to approve a new pairing request on the TV.

        The address may have passed to another TV, whose token would replace the
        one of the entry, so who answers there is checked first.
        """
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        existing = cast("SamsungFrameConfigData", entry.data)

        if user_input is not None:
            device_info, errors = await self._async_read_device_info(existing["host"])
            if device_info is not None:
                if not SamsungFrameDeviceIdentity(self.hass, entry).is_same_tv(
                    device_info
                ):
                    return self.async_abort(reason="unique_id_mismatch")
                token, errors = await self._async_pair(existing["host"])
                if not errors:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={"token": token},
                    )

        return self.async_show_form(
            step_id="reauth_confirm",
            description_placeholders={"name": entry.title},
            errors=errors,
        )

    async def async_step_reconfigure(
        self,
        user_input: SamsungFrameHostInput | None = None,
    ) -> ConfigFlowResult:
        """Point an existing entry at the new address of the same TV."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        existing = cast("SamsungFrameConfigData", entry.data)

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            device_info, errors = await self._async_read_device_info(host)
            if device_info is not None:
                if not SamsungFrameDeviceIdentity(self.hass, entry).is_same_tv(
                    device_info
                ):
                    return self.async_abort(reason="unique_id_mismatch")
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={CONF_HOST: host},
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=build_host_schema(existing["host"]),
            errors=errors,
        )

    async def _async_read_device_info(
        self,
        host: str,
    ) -> tuple[SamsungFrameDeviceInfo | None, dict[str, str]]:
        """Return the device information, or the form errors explaining why not."""
        client = SamsungFrameApiClient(self.hass, host=host, token=None)
        try:
            device_info = await client.async_get_device_info()
        except SamsungFrameApiClientCommunicationError as exception:
            LOGGER.debug("Failed to reach the TV: %s", exception)
            return None, {"base": "cannot_connect"}
        except SamsungFrameApiClientError:
            LOGGER.exception("Failed to read the device information")
            return None, {"base": "unknown"}
        finally:
            await client.async_close()
        if not device_info.frame_tv_support:
            return None, {"base": "not_supported"}
        return device_info, {}

    async def _async_pair(self, host: str) -> tuple[str | None, dict[str, str]]:
        """Return the token the TV issued, or the form errors explaining why not."""
        client = SamsungFrameApiClient(self.hass, host=host, token=None)
        try:
            return await client.async_pair(), {}
        except SamsungFrameApiClientAuthenticationError as exception:
            LOGGER.debug("The TV refused the pairing request: %s", exception)
            return None, {"base": "pairing_refused"}
        except SamsungFrameApiClientCommunicationError as exception:
            LOGGER.debug("Failed to pair with the TV: %s", exception)
            return None, {"base": "pairing_timeout"}
        except SamsungFrameApiClientError:
            LOGGER.exception("Failed to pair with the TV")
            return None, {"base": "unknown"}
        finally:
            await client.async_close()

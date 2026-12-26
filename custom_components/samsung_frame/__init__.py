"""Samsung The Frame integration for Home Assistant."""

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, cast

from homeassistant.const import CONF_SCAN_INTERVAL, Platform
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv

from .api import (
    SamsungFrameApiClient,
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)
from .const import DEFAULT_SCAN_INTERVAL_SECONDS, DOMAIN, LOGGER
from .coordinators import SamsungFrameArtStateCoordinator
from .identity import SamsungFrameDeviceIdentity
from .models import SamsungFrameData
from .services import async_register_services
from .storage import SamsungFrameArtworkNames

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import AnyDeviceEntry
    from homeassistant.helpers.typing import ConfigType

    from .models import (
        SamsungFrameConfigData,
        SamsungFrameConfigEntry,
        SamsungFrameOptionsData,
    )

PLATFORMS: tuple[Platform, ...] = (Platform.BUTTON, Platform.SENSOR, Platform.SWITCH)

# Longer than the time limits of an upload together: two attempts to connect and
# the upload itself, of a minute each.
UPLOAD_GRACE_SECONDS = 200

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(
    hass: HomeAssistant,
    config: ConfigType,  # noqa: ARG001 -- part of the signature Home Assistant calls
) -> bool:
    """Register the integration-level actions."""
    async_register_services(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungFrameConfigEntry,
) -> bool:
    """Set up Samsung The Frame from a config entry."""
    config = cast("SamsungFrameConfigData", entry.data)
    options = cast("SamsungFrameOptionsData", entry.options)
    client = SamsungFrameApiClient(hass, host=config["host"], token=config["token"])
    entry.async_on_unload(client.async_close)
    try:
        device_info = await client.async_get_device_info()
    except SamsungFrameApiClientCommunicationError as exception:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="tv_unreachable",
            translation_placeholders={"error": str(exception)},
        ) from exception
    except SamsungFrameApiClientError as exception:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="unexpected_answer",
            translation_placeholders={"error": str(exception)},
        ) from exception

    identity = SamsungFrameDeviceIdentity(hass, entry)
    if not identity.is_same_tv(device_info):
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="another_tv",
        )
    if identity.is_taken(device_info):
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="tv_in_another_entry",
        )
    identity.async_adopt(device_info)

    artwork_names = SamsungFrameArtworkNames(hass, entry.entry_id)
    await artwork_names.async_load()

    coordinator = SamsungFrameArtStateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
        scan_interval=timedelta(
            seconds=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_SECONDS),
        ),
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = SamsungFrameData(
        client=client,
        artwork_names=artwork_names,
        coordinator=coordinator,
        device_info=device_info,
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: SamsungFrameConfigEntry,
) -> bool:
    """
    Unload a config entry, letting an upload that is running finish.

    A reload sets the entry up only afterwards, so the TV gets no second
    connection meanwhile and the name of the new artwork is there to be loaded.
    """
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    data = entry.runtime_data
    try:
        async with asyncio.timeout(UPLOAD_GRACE_SECONDS), data.upload_lock:
            await data.client.async_close()
    except TimeoutError:
        LOGGER.warning("Interrupting an upload to the TV that did not finish")
    return True


async def async_remove_entry(
    hass: HomeAssistant,
    entry: SamsungFrameConfigEntry,
) -> None:
    """Delete the stored artwork names together with the entry."""
    await SamsungFrameArtworkNames(hass, entry.entry_id).async_delete_storage()


async def async_remove_config_entry_device(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: SamsungFrameConfigEntry,
    device_entry: AnyDeviceEntry,
) -> bool:
    """
    Allow deleting every device except the TV this entry was set up for.

    The unique id of the entry follows the identifier of the TV, and unlike the
    runtime data it exists while the TV is off and the entry is not loaded.
    """
    return (DOMAIN, entry.unique_id) not in device_entry.identifiers

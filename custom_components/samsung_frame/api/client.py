"""Client for the Art Mode API of Samsung The Frame televisions."""

import asyncio
from contextlib import contextmanager
from typing import TYPE_CHECKING

from samsungtvws import SamsungTVArt, SamsungTVWS
from samsungtvws import exceptions as samsung_exceptions
from samsungtvws.rest import SamsungTVRest

from ..const import LOGGER
from .deadline import deadline
from .error_translation import is_channel_timeout, translated_errors
from .exceptions import SamsungFrameApiClientError
from .parsers import parse_art_state, parse_device_info, parse_photo_list

if TYPE_CHECKING:
    from collections.abc import Iterator

    from homeassistant.core import HomeAssistant

    from ..models import (
        SamsungFrameArtState,
        SamsungFrameArtworkImage,
        SamsungFrameDeviceInfo,
    )

# The TV grants access per client name; sharing the name used by the core
# Samsung TV integration reuses an authorization the user already accepted.
CLIENT_NAME = "HomeAssistant"
WEBSOCKET_PORT = 8002

# My Photos: the pictures the user added, as opposed to the Art Store.
MY_PHOTOS_CATEGORY = "MY-C0002"

REQUEST_TIMEOUT_SECONDS = 10
PAIRING_TIMEOUT_SECONDS = 30
UPLOAD_TIMEOUT_SECONDS = 60
DELETE_TIMEOUT_SECONDS = 60


class SamsungFrameApiClient:
    """
    Talk to the Art Mode channel of a Samsung The Frame TV.

    The upstream library is synchronous, so every operation runs in the
    executor. Each operation opens its own connection and the lock keeps them
    from overlapping, because the TV handles concurrent art sessions poorly.
    """

    def __init__(self, hass: HomeAssistant, host: str, token: str | None) -> None:
        """Initialize the client for the TV at ``host``."""
        self._hass = hass
        self._host = host
        self._token = token
        self._lock = asyncio.Lock()

    @property
    def token(self) -> str | None:
        """Return the token the client presents, ``None`` once the TV revoked it."""
        return self._token

    async def async_get_device_info(self) -> SamsungFrameDeviceInfo:
        """Read the identity and capabilities the TV reports over REST."""
        async with self._lock:
            return await self._hass.async_add_executor_job(self._get_device_info)

    async def async_pair(self) -> str | None:
        """Open a connection the user approves on the TV and return its token."""
        async with self._lock:
            token = await self._hass.async_add_executor_job(self._pair)
        self._token = token
        return token

    async def async_get_art_state(self) -> SamsungFrameArtState:
        """Read the art mode status and the selected artwork."""
        async with self._lock:
            return await self._hass.async_add_executor_job(self._get_art_state)

    async def async_set_art_mode(self, *, enabled: bool) -> None:
        """Turn art mode on or off."""
        async with self._lock:
            await self._hass.async_add_executor_job(self._set_art_mode, enabled)

    async def async_upload_artwork(
        self,
        image: SamsungFrameArtworkImage,
        matte: str,
        *,
        show: bool,
    ) -> str:
        """Upload an image to the art collection and return its content id."""
        async with self._lock:
            return await self._hass.async_add_executor_job(
                self._upload_artwork, image, matte, show
            )

    async def async_select_artwork(self, content_id: str, *, show: bool) -> None:
        """Select an artwork from the collection."""
        async with self._lock:
            await self._hass.async_add_executor_job(
                self._select_artwork, content_id, show
            )

    async def async_delete_artwork(self, content_id: str) -> None:
        """Delete an artwork from the collection."""
        async with self._lock:
            await self._hass.async_add_executor_job(self._delete_artwork, content_id)

    async def async_delete_photos(self, content_ids: frozenset[str]) -> tuple[str, ...]:
        """Delete those of the given photos still on the TV, returning them."""
        async with self._lock:
            return await self._hass.async_add_executor_job(
                self._delete_photos, content_ids
            )

    async def async_delete_all_photos(self) -> tuple[str, ...]:
        """Delete every photo under My Photos and return their content ids."""
        async with self._lock:
            return await self._hass.async_add_executor_job(self._delete_photos, None)

    def _get_device_info(self) -> SamsungFrameDeviceInfo:
        with translated_errors("read the device information"):
            rest = SamsungTVRest(self._host, WEBSOCKET_PORT, REQUEST_TIMEOUT_SECONDS)
            return parse_device_info(rest.rest_device_info()["device"])

    def _pair(self) -> str | None:
        action = "pair with the TV"
        remote = SamsungTVWS(
            self._host,
            token=None,
            port=WEBSOCKET_PORT,
            timeout=PAIRING_TIMEOUT_SECONDS,
            key_press_delay=0,
            name=CLIENT_NAME,
        )
        with (
            translated_errors(action, pairing=True),
            deadline(remote, PAIRING_TIMEOUT_SECONDS, action),
        ):
            try:
                remote.open()
            finally:
                remote.close()
        return remote.token

    def _get_art_state(self) -> SamsungFrameArtState:
        with self._art_connection("read the art mode state") as art:
            return parse_art_state(art.get_artmode(), art.get_current())

    def _set_art_mode(self, enabled: bool) -> None:  # noqa: FBT001 -- positional for the executor
        with self._art_connection("change the art mode") as art:
            if (art.get_artmode() == "on") != enabled:
                art.set_artmode(enabled)

    def _upload_artwork(
        self,
        image: SamsungFrameArtworkImage,
        matte: str,
        show: bool,  # noqa: FBT001 -- positional for the executor
    ) -> str:
        with self._art_connection(
            "upload the artwork", timeout=UPLOAD_TIMEOUT_SECONDS
        ) as art:
            content_id = str(
                art.upload(
                    image.content,
                    matte=matte,
                    portrait_matte=matte,
                    file_type=image.file_type,
                )
            )
            if show:
                art.select_image(content_id, show=True)
        return content_id

    def _select_artwork(self, content_id: str, show: bool) -> None:  # noqa: FBT001 -- positional for the executor
        with self._art_connection("select the artwork") as art:
            art.select_image(content_id, show=show)

    def _delete_artwork(self, content_id: str) -> None:
        with self._art_connection("delete the artwork") as art:
            deleted = art.delete(content_id)
        if not deleted:
            msg = f"Failed to delete the artwork: the TV kept {content_id}"
            raise SamsungFrameApiClientError(msg)

    def _delete_photos(self, content_ids: frozenset[str] | None) -> tuple[str, ...]:
        """
        Delete the photos in ``content_ids``, or all of them when ``None``.

        Only what the TV still lists is sent, so an artwork removed on the TV
        itself does not make the whole deletion fail.
        """
        with self._art_connection(
            "delete the artworks", timeout=DELETE_TIMEOUT_SECONDS
        ) as art:
            doomed = tuple(
                content_id
                for content_id in parse_photo_list(art.available(MY_PHOTOS_CATEGORY))
                if content_ids is None or content_id in content_ids
            )
            deleted = not doomed or art.delete_list(doomed)
        if not deleted:
            msg = "Failed to delete the artworks: the TV kept them"
            raise SamsungFrameApiClientError(msg)
        return doomed

    @contextmanager
    def _art_connection(
        self,
        action: str,
        *,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
    ) -> Iterator[SamsungTVArt]:
        with translated_errors(action):
            art = self._open_art_channel(action, timeout)
            with deadline(art, timeout, action):
                try:
                    yield art
                finally:
                    art.close()

    def _open_art_channel(self, action: str, timeout: float) -> SamsungTVArt:
        """
        Open the Art Mode channel, without the stored token once the TV revoked it.

        The TV keeps one valid token per client and revokes it whenever it
        issues another one, which the core Samsung TV integration does on every
        reconnection, while it still accepts a trusted client without a token.
        """
        try:
            return self._open_art_channel_with(self._token, action, timeout)
        except samsung_exceptions.ConnectionFailure as exception:
            if self._token is None or not is_channel_timeout(exception):
                raise
        LOGGER.debug("The TV revoked the stored token, connecting without it")
        art = self._open_art_channel_with(None, action, timeout)
        self._token = None
        return art

    def _open_art_channel_with(
        self, token: str | None, action: str, timeout: float
    ) -> SamsungTVArt:
        art = SamsungTVArt(
            self._host,
            token=token,
            port=WEBSOCKET_PORT,
            timeout=timeout,
            key_press_delay=0,
            name=CLIENT_NAME,
        )
        with deadline(art, timeout, action):
            try:
                art.open()
            except BaseException:
                art.close()
                raise
        return art

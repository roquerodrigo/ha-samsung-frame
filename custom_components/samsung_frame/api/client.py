"""Client for the Art Mode API of Samsung The Frame televisions."""

import asyncio
import threading
from contextlib import contextmanager
from typing import TYPE_CHECKING

from samsungtvws import SamsungTVArt, SamsungTVWS
from samsungtvws import exceptions as samsung_exceptions
from samsungtvws.rest import SamsungTVRest

from ..const import LOGGER
from ..models import SamsungFrameUploadedArtwork
from .deadline import abort, deadline
from .error_translation import is_channel_timeout, translated_errors
from .exceptions import (
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)
from .parsers import parse_art_state, parse_device_info, parse_photo_list

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from homeassistant.core import HomeAssistant
    from samsungtvws.connection import SamsungTVWSConnection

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

    def __init__(
        self,
        hass: HomeAssistant,
        host: str,
        token: str | None,
        on_token_changed: Callable[[str | None], None] | None = None,
    ) -> None:
        """
        Initialize the client for the TV at ``host``.

        ``on_token_changed`` receives the token to present from then on, or
        ``None`` once the TV revoked the one in use.
        """
        self._hass = hass
        self._host = host
        self._token = token
        self._reported_token = token
        self._on_token_changed = on_token_changed
        self._lock = asyncio.Lock()
        self._channel: SamsungTVWSConnection | None = None
        self._interrupted = threading.Event()
        self._is_closed = False

    async def async_get_device_info(self) -> SamsungFrameDeviceInfo:
        """Read the identity and capabilities the TV reports over REST."""
        return await self._async_run(self._get_device_info)

    async def async_pair(self) -> str | None:
        """Open a connection the user approves on the TV and return its token."""
        return await self._async_run(self._pair)

    async def async_get_art_state(self) -> SamsungFrameArtState:
        """Read the art mode status and the selected artwork."""
        return await self._async_run(self._get_art_state)

    async def async_set_art_mode(self, *, enabled: bool) -> None:
        """Turn art mode on or off."""
        await self._async_run(self._set_art_mode, enabled)

    async def async_upload_artwork(
        self,
        image: SamsungFrameArtworkImage,
        matte: str,
        *,
        show: bool,
    ) -> SamsungFrameUploadedArtwork:
        """
        Upload an image to the art collection, optionally showing it.

        Only the upload raises: an artwork that is on the TV is returned even
        when the TV would not show it.
        """
        return await self._async_run(self._upload_artwork, image, matte, show)

    async def async_select_artwork(self, content_id: str, *, show: bool) -> None:
        """Select an artwork from the collection."""
        await self._async_run(self._select_artwork, content_id, show)

    async def async_delete_artwork(self, content_id: str) -> None:
        """Delete an artwork from the collection."""
        await self._async_run(self._delete_artwork, content_id)

    async def async_delete_photos(self, content_ids: frozenset[str]) -> tuple[str, ...]:
        """Delete those of the given photos still on the TV, returning them."""
        return await self._async_run(self._delete_photos, content_ids)

    async def async_delete_all_photos(self) -> tuple[str, ...]:
        """Delete every photo under My Photos and return their content ids."""
        return await self._async_run(self._delete_photos, None)

    async def async_close(self) -> None:
        """
        Interrupt the operation in flight and refuse any other.

        It returns once the TV has no connection of this client left.
        """
        self._is_closed = True
        self._interrupt()
        async with self._lock:
            LOGGER.debug("Closed the client of the TV")

    async def _async_run[*Arguments, Result](
        self, operation: Callable[[*Arguments], Result], *arguments: *Arguments
    ) -> Result:
        """
        Run an operation in the executor, one at a time.

        A cancelled caller leaves at once, but its thread does not: the lock is
        released by the job, so no other connection opens until it is over.
        """
        await self._lock.acquire()
        if self._is_closed:
            self._lock.release()
            msg = "Failed to talk to the TV: the client is closed"
            raise SamsungFrameApiClientCommunicationError(msg)
        self._interrupted.clear()
        job = self._hass.async_add_executor_job(operation, *arguments)
        job.add_done_callback(self._async_finish)
        try:
            await asyncio.wait({job})
        except asyncio.CancelledError:
            self._interrupt()
            raise
        return job.result()

    def _async_finish[Result](self, job: asyncio.Future[Result]) -> None:
        """Let the next operation run and report a change of the token."""
        self._lock.release()
        if not job.cancelled():
            # Nobody else reads the error of a job whose caller was cancelled.
            job.exception()
        if self._token == self._reported_token:
            return
        self._reported_token = self._token
        if self._on_token_changed is not None:
            self._on_token_changed(self._token)

    def _interrupt(self) -> None:
        """Make the operation in flight fail and close its connection."""
        self._interrupted.set()
        if self._channel is not None:
            abort(self._channel)

    def _get_device_info(self) -> SamsungFrameDeviceInfo:
        with translated_errors("read the device information"):
            rest = SamsungTVRest(self._host, WEBSOCKET_PORT, REQUEST_TIMEOUT_SECONDS)
            return parse_device_info(rest.rest_device_info())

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
        self._channel = remote
        with (
            translated_errors(action, pairing=True),
            deadline(remote, PAIRING_TIMEOUT_SECONDS, action),
        ):
            try:
                remote.open()
            finally:
                remote.close()
        self._token = remote.token
        return self._token

    def _get_art_state(self) -> SamsungFrameArtState:
        with self._art_connection("read the art mode state") as art:
            return parse_art_state(art.get_artmode(), art.get_current())

    def _set_art_mode(self, enabled: bool) -> None:  # noqa: FBT001 -- positional for the executor
        with self._art_connection("change the art mode") as art:
            if art.get_artmode() != ("on" if enabled else "off"):
                art.set_artmode(enabled)

    def _upload_artwork(
        self,
        image: SamsungFrameArtworkImage,
        matte: str,
        show: bool,  # noqa: FBT001 -- positional for the executor
    ) -> SamsungFrameUploadedArtwork:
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
            is_shown = show and self._show_uploaded(art, content_id)
        return SamsungFrameUploadedArtwork(content_id=content_id, is_shown=is_shown)

    @staticmethod
    def _show_uploaded(art: SamsungTVArt, content_id: str) -> bool:
        try:
            with translated_errors("show the uploaded artwork"):
                art.select_image(content_id, show=True)
        except SamsungFrameApiClientError as exception:
            LOGGER.debug("%s", exception)
            return False
        return True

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
        Open the Art Mode channel, keeping up with the token the TV accepts.

        The TV keeps one valid token per client and revokes it whenever it
        issues another one, which the core Samsung TV integration does on every
        reconnection, while it still accepts a trusted client without a token.
        Once that happens the client stays without one: presenting a revoked
        token makes the TV revoke the one the core integration holds as well.
        """
        token = self._token
        try:
            art = self._open_art_channel_with(token, action, timeout)
        except samsung_exceptions.ConnectionFailure as exception:
            if token is None or not is_channel_timeout(exception):
                raise
        else:
            if token is not None and art.token and art.token != token:
                LOGGER.debug("The TV renewed the token")
                self._token = art.token
            return art
        LOGGER.debug("The TV revoked the stored token, connecting without it")
        art = self._open_art_channel_with(None, action, timeout)
        self._token = None
        return art

    def _open_art_channel_with(
        self, token: str | None, action: str, timeout: float
    ) -> SamsungTVArt:
        self._raise_if_interrupted(action)
        art = SamsungTVArt(
            self._host,
            token=token,
            port=WEBSOCKET_PORT,
            timeout=timeout,
            key_press_delay=0,
            name=CLIENT_NAME,
        )
        self._channel = art
        with deadline(art, timeout, action):
            try:
                art.open()
                # An interruption finds no connection to abort until this point.
                self._raise_if_interrupted(action)
            except BaseException:
                art.close()
                raise
        return art

    def _raise_if_interrupted(self, action: str) -> None:
        if self._interrupted.is_set():
            msg = f"Failed to {action}: interrupted"
            raise SamsungFrameApiClientCommunicationError(msg)

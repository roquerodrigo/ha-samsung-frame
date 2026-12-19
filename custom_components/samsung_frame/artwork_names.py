"""Names of the artworks uploaded to a TV."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.storage import Store

from .const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Iterable

    from homeassistant.core import HomeAssistant

    from .data import SamsungFrameArtworkNamesData

STORAGE_VERSION = 1


class SamsungFrameArtworkNames:
    """
    Keep a human-readable name for each artwork of one TV.

    The TV identifies personal photos only by the content id it assigns
    (``MY_F0017``) and its Art API has no field for a title, so the names
    live in Home Assistant storage, one file per config entry.
    """

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Bind the names to the storage file of a config entry."""
        self._store: Store[SamsungFrameArtworkNamesData] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.artwork_names"
        )
        self._names: dict[str, str] = {}

    async def async_load(self) -> None:
        """Read the stored names."""
        stored = await self._store.async_load()
        self._names = dict(stored["names"]) if stored else {}

    def get(self, content_id: str) -> str | None:
        """Return the name of an artwork, if it has one."""
        return self._names.get(content_id)

    def content_ids_named(self, name: str) -> tuple[str, ...]:
        """Return the artworks that carry ``name``."""
        return tuple(
            content_id
            for content_id, artwork_name in self._names.items()
            if artwork_name == name
        )

    async def async_set(self, content_id: str, name: str) -> None:
        """Name an artwork and persist it."""
        self._names[content_id] = name
        await self._async_save()

    async def async_remove(self, content_id: str) -> None:
        """Forget the name of an artwork that no longer exists."""
        await self.async_remove_many((content_id,))

    async def async_remove_many(self, content_ids: Iterable[str]) -> None:
        """Forget the names of artworks that no longer exist."""
        removed = [
            content_id
            for content_id in content_ids
            if self._names.pop(content_id, None) is not None
        ]
        if removed:
            await self._async_save()

    async def async_delete_storage(self) -> None:
        """Delete the storage file once the entry is removed."""
        await self._store.async_remove()

    async def _async_save(self) -> None:
        await self._store.async_save({"names": dict(self._names)})

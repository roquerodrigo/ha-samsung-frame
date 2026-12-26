"""One connection at a time, closed whatever happens to who asked for it."""

import asyncio
import threading
from contextlib import suppress
from unittest.mock import patch

import pytest
from websocket import WebSocketConnectionClosedException

from custom_components.samsung_frame.api import (
    SamsungFrameApiClient,
    SamsungFrameApiClientCommunicationError,
)

WAIT_SECONDS = 5


class FakeConnection:
    """Socket whose abort wakes up the thread that waits for the TV."""

    def __init__(self) -> None:
        self.aborted = threading.Event()

    def abort(self) -> None:
        self.aborted.set()


class FakeTv:
    """TV that keeps every answer to itself while it is ``stuck``."""

    def __init__(self) -> None:
        self.opened = 0
        self.connected = 0
        self.most_connected = 0
        self.stuck = True
        self.waiting = threading.Event()
        self.accept = threading.Event()
        self.accept.set()

    def channel(self, *_, token, **__) -> FakeChannel:
        return FakeChannel(self, token)


class FakeChannel:
    """The part of the channel of the library the client uses."""

    def __init__(self, tv: FakeTv, token: str | None) -> None:
        self.tv = tv
        self.token = token
        self.connection: FakeConnection | None = None

    def open(self) -> None:
        self.tv.opened += 1
        if not self.tv.accept.is_set():
            self.tv.waiting.set()
        assert self.tv.accept.wait(WAIT_SECONDS)
        self.connection = FakeConnection()
        self.tv.connected += 1
        self.tv.most_connected = max(self.tv.most_connected, self.tv.connected)

    def close(self) -> None:
        if self.connection is not None:
            self.tv.connected -= 1
        self.connection = None

    def get_artmode(self) -> str:
        self.tv.waiting.set()
        if self.tv.stuck:
            assert self.connection.aborted.wait(WAIT_SECONDS)
            raise WebSocketConnectionClosedException
        return "on"

    def get_current(self) -> dict:
        return {"content_id": "MY_F0001"}


@pytest.fixture
def tv():
    tv = FakeTv()
    with patch(
        "custom_components.samsung_frame.api.client.SamsungTVArt",
        side_effect=tv.channel,
    ):
        yield tv


@pytest.fixture
def client(hass, tv):
    return SamsungFrameApiClient(hass, host="192.0.2.10", token="test-token")


async def reading(hass, tv, client):
    """Return a read that is waiting for the TV."""
    tv.waiting.clear()
    task = asyncio.create_task(client.async_get_art_state())
    await asyncio.sleep(0)
    assert await hass.async_add_executor_job(tv.waiting.wait, WAIT_SECONDS)
    return task


async def cancel(task):
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_a_cancelled_call_closes_its_connection(hass, tv, client):
    await cancel(await reading(hass, tv, client))
    tv.stuck = False
    async with asyncio.timeout(WAIT_SECONDS):
        assert (await client.async_get_art_state()).art_mode is True
    assert tv.connected == 0


async def test_a_cancelled_call_does_not_wait_for_its_thread(hass, tv, client):
    tv.accept.clear()
    task = await reading(hass, tv, client)
    await cancel(task)
    assert not tv.accept.is_set()
    tv.accept.set()
    await client.async_close()
    assert tv.connected == 0


async def test_the_next_call_waits_for_the_connection_of_the_cancelled_one(
    hass, tv, client
):
    tv.accept.clear()
    await cancel(await reading(hass, tv, client))
    tv.stuck = False
    following = asyncio.create_task(client.async_get_art_state())
    await asyncio.sleep(0.05)
    assert tv.opened == 1
    tv.accept.set()
    await following
    assert tv.most_connected == 1


async def test_concurrent_calls_take_turns(tv, client):
    tv.stuck = False
    await asyncio.gather(*(client.async_get_art_state() for _ in range(3)))
    assert tv.opened == 3
    assert tv.most_connected == 1


async def test_closing_interrupts_the_call_in_flight(hass, tv, client):
    task = await reading(hass, tv, client)
    waiting = asyncio.create_task(client.async_get_art_state())
    await asyncio.sleep(0)
    async with asyncio.timeout(WAIT_SECONDS / 2):
        await client.async_close()
    assert tv.connected == 0
    for call in (task, waiting):
        with pytest.raises(SamsungFrameApiClientCommunicationError):
            await call
    assert tv.opened == 1


async def test_closing_during_the_handshake_closes_what_it_opens(hass, tv, client):
    tv.stuck = False
    tv.accept.clear()
    task = await reading(hass, tv, client)
    closing = asyncio.create_task(client.async_close())
    await asyncio.sleep(0)
    tv.accept.set()
    await closing
    assert tv.connected == 0
    with pytest.raises(SamsungFrameApiClientCommunicationError, match="interrupted"):
        await task


async def test_a_closed_client_opens_nothing(tv, client):
    await client.async_close()
    with pytest.raises(SamsungFrameApiClientCommunicationError, match="is closed"):
        await client.async_get_art_state()
    assert tv.opened == 0


async def test_the_error_of_a_cancelled_call_is_not_reported_as_forgotten(
    hass, tv, client, caplog
):
    await cancel(await reading(hass, tv, client))
    await client.async_close()
    with suppress(SamsungFrameApiClientCommunicationError):
        await client.async_get_art_state()
    assert "never retrieved" not in caplog.text


async def test_a_late_cancellation_leaves_the_next_call_alone(hass, tv, client):
    """The job is over and its lock went to the next call before the caller ran."""
    jobs = []
    add_executor_job = hass.async_add_executor_job

    def track(*arguments):
        jobs.append(add_executor_job(*arguments))
        return jobs[-1]

    tv.stuck = False
    tv.accept.clear()
    with patch.object(hass, "async_add_executor_job", side_effect=track):
        first = asyncio.create_task(client.async_get_art_state())
        following = asyncio.create_task(client.async_get_art_state())
        await asyncio.sleep(0)

        def cancel_first(_job):
            tv.stuck = True
            first.cancel()

        jobs[0].add_done_callback(cancel_first)
        tv.waiting.clear()
        tv.accept.set()
        with pytest.raises(asyncio.CancelledError):
            await first
        assert await asyncio.to_thread(tv.waiting.wait, WAIT_SECONDS)
        await asyncio.sleep(0.05)
        assert not following.done()
        await client.async_close()
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await following

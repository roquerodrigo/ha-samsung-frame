# CLAUDE.md

Guidance for Claude Code (claude.ai/code) agents working in this repository.

## Always read `CODE_STYLE.md` first

Before creating, renaming or restructuring any file/class/function, **read [`CODE_STYLE.md`](./CODE_STYLE.md)**. It is the single source of truth for conventions: language, file organisation, naming, typing, properties vs `__init__`, imports, docstrings, comments, coordinator pattern, diagnostics and actions layout, translations, lint workflow.

For user-facing topics (features, installation, configuration, entities, actions), see [`README.md`](./README.md); for the development setup and commands, see [`CONTRIBUTING.md`](./CONTRIBUTING.md).

This file deliberately avoids restating those rules — it only adds:

1. The verification workflow agents must run after every change.
2. The architectural reasoning that is not obvious from `CODE_STYLE.md` alone.
3. Where the repository came from.

## Origin

This repository was generated from `ha-integration-blueprint`. The copy was one-time and one-directional: blueprint changes do not flow here automatically, so a convention or CI change made there only arrives if it is ported by hand.

## Verification workflow

**After every code change, always run lint then tests, in that order, before declaring the task done. Either run `scripts/lint` (a thin wrapper that only chains the four commands) or run them directly:**

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest
```

- Lint runs `ruff format`, `ruff check` and `mypy` — all configured in `pyproject.toml`. Fix any failure and re-run before moving on.
- `pytest` enforces a **90 % coverage gate** (`--cov-fail-under` in `pyproject.toml`).

Both gates mirror CI (`.github/workflows/ci.yml`). Skip this only when the change literally cannot affect lint or tests (e.g., README-only edits).

## Home Assistant version

The repository always runs on the **latest stable** Home Assistant. Check PyPI and bump before any other change. The version is written in three places that must be equal, and `tests/test_versions.py` fails when they are not:

1. `pyproject.toml` `[dependency-groups] dev`: `homeassistant==<X.Y.Z>`.
2. The same group: `pytest-homeassistant[bluetooth]==<X.Y.Z>`. Home Assistant publishes the harness with its own version number. The `bluetooth` extra pins `habluetooth`, which the harness patches: without it, a new lock resolves an incompatible release and every test fails.
3. `hacs.json`: `"homeassistant": "<X.Y.Z>"`, the minimum HACS enforces.

`pytest` and `pytest-asyncio` are not pinned directly, because the harness pins them; `pytest-cov` is, because it does not.

A bump may also move `samsungtvws`, which the core `samsungtv` integration pins. `tests/test_manifest.py` reads that pin from the installed Home Assistant and requires the `dev` group to have it with `==` and `manifest.json` with `>=`. Never write `==` in the manifest: hassfest refuses an exact pin of a library Home Assistant uses. Dependabot ignores the library, since it moves only with Home Assistant.

## Conventions not obvious from the code

The integration follows the HA `DataUpdateCoordinator` pattern. A few choices are not evident from reading a single file:

- State lives on `entry.runtime_data` (auto-discarded on unload), **never** on `hass.data`.
- Each package re-exports in its `__init__.py` what the outside uses, and the rest of the code imports from the package. `models/` never imports `api/`, `coordinators/` or `storage/` at runtime, only under `TYPE_CHECKING`, which is what keeps the packages free of import cycles.
- `samsungtvws` is synchronous. `SamsungFrameApiClient` runs every operation in the executor, opens a fresh Art Mode connection per operation, and serialises them because the TV handles concurrent art sessions poorly. `_async_run` is the only place that does it: a thread cannot be cancelled, so **the lock is released by the job and never by the caller**. A cancelled caller aborts the socket and leaves at once, and the next operation still waits for that thread. `async_close` does the same and refuses anything else. An upload is the exception: `async_unload_entry` waits for `upload_lock`, up to `UPLOAD_GRACE_SECONDS`, before closing the client, so a reload sets up the new client only when the picture is on the TV and its name is stored; a cancelled action leaves its upload running for the same reason. Past that limit the upload is interrupted and, since the socket that carries the picture cannot be aborted, a second connection may open; `entry.async_on_unload` registers it before the first request, and the config flow calls it in a `finally`.
- Known limits of `samsungtvws` 3.0.7: its `open()` only publishes `connection` once the TV accepted the channel. Until then nothing can abort the socket, a TV that pings without answering outlives every timeout, and the socket of a refused handshake stays open until it is garbage collected. The fix belongs in the library.
- There are no credentials. The config flow reads the device information over REST (no authentication), then opens the `samsung.remote.control` channel for the user to approve on the TV: recent firmware no longer shows the prompt on the Art Mode channel, and only a token issued through the remote control channel opens it. The token is stored on the entry; a TV that already trusts the client name may issue none, and `token: None` is a valid state. The client name is `HomeAssistant`, the same one the core `samsungtv` integration uses, so a TV already paired with core accepts it without a new prompt. The TV keeps a single valid token per client — whatever the name — and revokes it whenever it issues another one, which core does on every reconnection; a revoked token gets `ms.channel.timeOut` on the Art Mode channel while a trusted client without a token is still accepted. `_open_art_channel` in `api/client.py` therefore retries without the token after that timeout and keeps going without it; only when the tokenless connection is refused too does the timeout map to `SamsungFrameApiClientAuthenticationError` and start the reauth. Presenting a revoked token is not harmless: the TV then revokes the token core holds as well, so core asks for approval on the next start and the cycle repeats on every restart. The coordinator therefore writes `token: None` to the entry once the client dropped it (`revoked_token`), and never presents it again. That is the only change a poll can make: it needs the TV to accept the client without the token, so a TV that refuses both attempts keeps it, and a token that a new pairing stored meanwhile is left alone. A token received on the Art Mode channel is ignored, since only one issued through the remote control channel opens it. During pairing the same timeout only means the prompt was not accepted.
- The TV pings the Art Mode channel every six seconds, which restarts the per-read socket timeout of `websocket-client`, and its art service can wedge until the TV is power cycled — it then never sends `ms.channel.ready`. `deadline` in `api/deadline.py` aborts the socket once an operation outlives its timeout, so a wedged TV fails the first refresh with `ConfigEntryNotReady` instead of blocking the bootstrap of Home Assistant.
- Firmware updates can change the identifier the TV reports over REST (the entry's `unique_id`). `SamsungFrameDeviceIdentity` treats a new identifier as the same TV when the MAC address matches the registered device, and `async_setup_entry` moves the entry, the device and the entity unique ids to it. Reconfigure and reauth use the same check instead of `_abort_if_unique_id_mismatch`; reauth checks before pairing, or the token of another TV that took the address would replace the one of the entry.
- An `UnauthorizedError` from the TV maps to `SamsungFrameApiClientAuthenticationError`; the coordinator turns it into `ConfigEntryAuthFailed`, which starts the reauth flow — a new pairing, not a password prompt.
- The TV is off most of the day. A poll it does not answer raises `UpdateFailedUnreachable`, with no grace period: the entities become unavailable at once, which is what automations read as "off", and nothing is logged as an error.
- The `upload_artwork` action accepts any media source or an HTTP(S) URL. Local media resolves to a file path and is read from disk; other media sources resolve to a URL served by Home Assistant and are downloaded. Only JPEG and PNG are accepted, detected from the file signature, up to `MAX_IMAGE_BYTES`; a download is read in chunks and stops at the limit.
- Since HA 2026.10 the device registry no longer merges devices across config entries by connection, so this integration's device stays separate from the one created by the core `samsungtv` integration even though both declare the same MAC address.
- Never share a log with the `samsungtvws` logger at `debug` or `info`: at debug it writes the WebSocket URL, token included, and at info every new token (`New token ...`). `default: info` in `logger:` is enough for that one.
- `reframed/media_source.py` exposes Reframed Gallery in the media browser; the `media_source.py` at the root only builds it for Home Assistant. The site has no public API and `robots.txt` disallows `/api/`, so `reframed/` reads the public HTML pages. Every listing (recent, collections, collection, artist index, artist) renders the same tile — a link around a CDN image whose `alt` is the caption — and `ReframedPageParser` only reads `href`, `src`, `alt` and the first text of the `h1`, never the generated CSS class names. Pages are cached in memory for an hour in `ReframedGalleryClient`; keep it that way, the site is run by a single person.
- An artwork is identified by its percent-encoded file name on the CDN (`artwork/<file>`), which resolves to `https://cdn.reframed.gallery/originals/<file>` without fetching any page. `async_resolve_media` only accepts a single path segment ending in `.jpg`, `.jpeg` or `.png`, so a crafted identifier cannot point the download anywhere else.
- The Art API has no title field: personal photos are only known by the content id the TV assigns (`MY_F0017`). `SamsungFrameArtworkNames` keeps the names in a `Store` per config entry (`samsung_frame.<entry_id>.artwork_names`), deleted in `async_remove_entry`. `upload_artwork` names the upload (`name` field → `metadata.title` from the media selector → file name via `suggested_artwork_name`). An artwork that was uploaded but not shown is named before the error is raised, or no later upload could replace it. `delete_artwork` forgets the name, and `rename_artwork` calls `coordinator.async_update_listeners()` so the sensor shows the new name without a TV round trip.
- `upload_artwork` with `replace` (on by default) deletes the artworks that carried the same name only after the new one is uploaded (and selected, with `show`), so a dashboard refreshed in a loop never leaves the screen blank. The button `delete_all_photos` and `replace` share `_delete_photos` in `api/client.py`: it lists the `MY-C0002` category (pictures the user added; the Art Store is never touched) and sends `delete_image_list` only for the ids the TV still lists, so an artwork removed on the TV itself does not fail the whole deletion. The button is `EntityCategory.CONFIG` so auto-generated dashboards leave it out.

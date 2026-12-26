# Changelog

## [2.0.0](https://github.com/roquerodrigo/ha-samsung-frame/compare/v1.1.0...v2.0.0) (2026-12-26)

This release requires Home Assistant 2026.12.3 or newer and improves connection handling, uploads, diagnostics and error messages.

### Breaking changes

- Home Assistant 2026.12.3 or newer is now required, so update Home Assistant before installing this version. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))

### Improvements

- The samsungtvws library is now required in version 3.0.7 or newer. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- Actions now reject invalid content IDs, overlong names and images over 50 MB before contacting the TV, and explain the problem. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- Setup, TV connection and Reframed Gallery errors are now translated and explain what happened. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- A TV that is switched off is now logged once per outage as information rather than as an error. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- Diagnostics no longer include the TV's address, name or identifier. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- Reframed Gallery pages now have a size limit, and expired pages are removed from memory. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- Entities now have the icon attribute. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- The polling interval option now has a description of what it does. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))

### Bug fixes

- Cancelled actions, failed setups and reloads no longer leave connections behind that overlap with new ones to the TV. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- An upload now finishes and keeps its name when the integration is reloaded or the action is cancelled. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- An artwork that was uploaded but could not be shown now keeps its name, and the error gives its content ID. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- A TV that refuses the connection while waking up no longer makes the integration forget the pairing. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- Pairing again is now refused when another TV answers at the configured address, instead of replacing the stored pairing. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- An art mode the TV does not report now shows as unknown instead of off, and turning it off now works. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- Unexpected answers from the TV are now reported as errors instead of being accepted or causing unknown errors. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- The pairing token can no longer appear in the tracebacks of the integration's errors. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- A TV added twice whose identifier changes now reports that another entry controls it, instead of an unknown error. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- Leftover devices can now be deleted even when the integration could not start. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- Diagnostics can now be downloaded when the integration could not start, such as while the TV is off. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))
- A missing media file or unknown media source now shows a specific message instead of an unknown error. ([#36](https://github.com/roquerodrigo/ha-samsung-frame/pull/36))

## [1.1.0](https://github.com/roquerodrigo/ha-samsung-frame/compare/v1.0.2...v1.1.0) (2026-12-19)

Uploading under an existing artwork name now replaces the previous one, and a new button deletes all your photos from the TV.

### New features

- The upload_artwork action has a new replace option, on by default, that deletes earlier artworks with the same name once the new one is on the TV, so a picture refreshed repeatedly no longer fills its storage. ([#33](https://github.com/roquerodrigo/ha-samsung-frame/pull/33))
- A new Delete all photos button removes every picture under My Photos on the TV, together with the names Home Assistant keeps for them, and leaves Art Store artworks untouched. ([#33](https://github.com/roquerodrigo/ha-samsung-frame/pull/33))

## [1.0.2](https://github.com/roquerodrigo/ha-samsung-frame/compare/v1.0.1...v1.0.2) (2026-11-16)

### Bug fixes

- Home Assistant no longer asks for approval on the TV after every restart when the TV is also set up with the core Samsung Smart TV integration. ([#17](https://github.com/roquerodrigo/ha-samsung-frame/pull/17))

## [1.0.1](https://github.com/roquerodrigo/ha-samsung-frame/compare/v1.0.0...v1.0.1) (2026-11-15)

### Bug fixes

- Home Assistant no longer hangs at startup when the TV's Art Mode service stops answering; requests now give up after their timeout and the entry retries in the background. ([#14](https://github.com/roquerodrigo/ha-samsung-frame/pull/14))
- The integration keeps working when the TV revokes its pairing token, for example after the core Samsung Smart TV integration reconnects; it asks to pair again only if the TV refuses the connection. ([#14](https://github.com/roquerodrigo/ha-samsung-frame/pull/14))
- Pairing works on recent firmware, because the approval request now goes through the channel where the TV still shows the prompt. ([#14](https://github.com/roquerodrigo/ha-samsung-frame/pull/14))
- A firmware update that changes the TV identifier no longer breaks the entry; the TV is recognised by its MAC address and its device and entities keep their history. ([#14](https://github.com/roquerodrigo/ha-samsung-frame/pull/14))
- Reconfiguring the entry no longer reports a different TV after the TV identifier changes. ([#14](https://github.com/roquerodrigo/ha-samsung-frame/pull/14))
- Turning Art Mode on or off when it is already in that state no longer fails. ([#14](https://github.com/roquerodrigo/ha-samsung-frame/pull/14))

## 1.0.0 (2026-10-25)


### Features

* add the Samsung The Frame integration ([02e5b65](https://github.com/roquerodrigo/ha-samsung-frame/commit/02e5b6503f83b2040b92c19376e06fe3784339ed))

## Changelog

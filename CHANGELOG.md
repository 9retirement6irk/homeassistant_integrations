# Changelog

## Unreleased

- Zero Remote moved to its own repository, [homeassistant_flipper](https://github.com/9retirement6irk/homeassistant_flipper), so HACS can install it.

## Zero Remote 0.1.0 — 2026-12-10

- New integration and Flipper app: control Home Assistant entities from a Flipper Zero through any Bluetooth proxy, paired with a PIN, entities picked in the options.

## 0.2.0 — 2026-11-28

- `parfumo.update_todo_item` no longer overwrites an item's `Accords`, `Notes` or `Image` with `unknown` or an empty value when the Parfumo page has none of them. The item keeps what it had.
- Added a test suite: parser, client (throttling, caching, vote chart request, errors, picture saving) and the `update_todo_item` service on a minimal Home Assistant core.

## 0.1.1 — 2026-11-28

- Re-looking an item up removes `Season votes`, `Occasion votes` and `Type votes` lines from an earlier match when the new page has no votes.

## 0.1.0 — 2026-11-28

- First release: `parfumo.search`, `parfumo.lookup` and `parfumo.update_todo_item`, with bottle pictures saved to `www/parfumo` and community votes read in the same session as the perfume page.

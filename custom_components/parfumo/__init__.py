"""Parfumo: look perfumes up on Parfumo's public pages, save bottle pictures, and fill in todo-list items."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.typing import ConfigType

from .client import ParfumoClient, ParfumoError
from .const import DOMAIN, IMAGE_SUBDIR, NOT_FOUND
from .parser import Perfume, path_of

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SEARCH_SCHEMA = vol.Schema({vol.Required("query"): cv.string, vol.Optional("limit", default=5): vol.All(vol.Coerce(int), vol.Range(min=1, max=20))})
LOOKUP_SCHEMA = vol.Schema({
    vol.Optional("url"): cv.string,
    vol.Optional("query"): cv.string,
    vol.Optional("save_image", default=True): cv.boolean,
    vol.Optional("votes", default=True): cv.boolean,
})
UPDATE_SCHEMA = vol.Schema({
    vol.Required("entity_id"): cv.entity_id,
    vol.Required("item"): cv.string,
    vol.Optional("url"): cv.string,
    vol.Optional("save_image", default=True): cv.boolean,
    vol.Optional("votes", default=True): cv.boolean,
})


def _client(hass: HomeAssistant) -> ParfumoClient:
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
    if not entries:
        raise ServiceValidationError("Parfumo isn't set up: add it under Settings > Devices & services")
    return entries[0].runtime_data


async def _result(hass: HomeAssistant, client: ParfumoClient, p: Perfume, save_image: bool) -> dict[str, Any]:
    data = p.as_dict()
    data["image_local"] = ""
    if save_image and p.image:
        try:
            data["image_local"] = await client.save_image(p.image, hass.async_add_executor_job)
        except ParfumoError as err:
            _LOGGER.warning("Could not save the picture for %s: %s", p.name, err)
    return data


def _set_lines(desc: str, lines: dict[str, str], defaults: dict[str, str]) -> str:
    """Replace or append 'Key: value' lines, keeping every other line as it was."""
    out = desc or ""
    for key, value in lines.items():
        text = f"{key}: {value}".replace("\n", " ")
        pattern = re.compile(rf"(?m)^{re.escape(key)}:[^\n]*")
        out = pattern.sub(lambda _m: text, out, count=1) if pattern.search(out) else f"{out}\n{text}".strip()
    for key, value in defaults.items():
        if not re.search(rf"(?m)^{re.escape(key)}:", out):
            out = f"{out}\n{key}: {value}".strip()
    return out


def _fmt(v: float | None) -> str:
    return "?" if v is None else f"{v:g}"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def search(call: ServiceCall) -> ServiceResponse:
        client = _client(hass)
        try:
            hits = await client.search(call.data["query"], call.data["limit"])
        except ParfumoError as err:
            raise HomeAssistantError(str(err)) from err
        return {"results": [h.__dict__ for h in hits]}

    async def lookup(call: ServiceCall) -> ServiceResponse:
        client = _client(hass)
        url, query = call.data.get("url", ""), call.data.get("query", "")
        if not url and not query:
            raise ServiceValidationError("Give a Parfumo url or a query")
        try:
            if url:
                if not path_of(url):
                    raise ServiceValidationError(f"Not a Parfumo perfume page: {url}")
                p = await client.perfume(url, call.data["votes"])
            else:
                hits = await client.search(query, 1)
                p = await client.perfume(hits[0].url, call.data["votes"]) if hits else None
        except ParfumoError as err:
            raise HomeAssistantError(str(err)) from err
        if p is None:
            return {"found": False, "perfume": None}
        return {"found": True, "perfume": await _result(hass, client, p, call.data["save_image"])}

    async def update_todo_item(call: ServiceCall) -> ServiceResponse:
        client = _client(hass)
        entity_id, want = call.data["entity_id"], call.data["item"].strip()
        resp = await hass.services.async_call(
            "todo", "get_items", {"status": ["needs_action", "completed"]},
            target={"entity_id": entity_id}, blocking=True, return_response=True,
        )
        items = (resp or {}).get(entity_id, {}).get("items", [])
        item = next((i for i in items if i.get("uid") == want or str(i.get("summary", "")).strip().lower() == want.lower()), None)
        if item is None:
            raise ServiceValidationError(f"{want} is not on {entity_id}")
        desc = item.get("description") or ""
        m = re.search(r"(?m)^Parfumo:\s*(\S+)", desc)
        url = call.data.get("url") or (m.group(1) if m and path_of(m.group(1)) else "")
        try:
            if url:
                p = await client.perfume(url, call.data["votes"])
            else:
                hits = await client.search(item["summary"], 1)
                p = await client.perfume(hits[0].url, call.data["votes"]) if hits else None
        except ParfumoError as err:
            raise HomeAssistantError(str(err)) from err

        defaults = {"Stars": "unrated", "Last used": "unknown"}
        if p is None:
            new = _set_lines(desc, {"Parfumo": NOT_FOUND}, defaults)
            found, result = False, None
        else:
            result = await _result(hass, client, p, call.data["save_image"])
            lines = {
                "Brand": p.brand,
                "Parfumo": p.url,
                "Image": result["image_local"] or p.image,
                "Accords": ", ".join(p.accords),
                "Notes": ", ".join(p.notes),
                "Parfumo score": f"{_fmt(p.rating)}/10",
                "Longevity": f"{_fmt(p.longevity)}/10",
                "Sillage": f"{_fmt(p.sillage)}/10",
            }
            # Keep what the item already says when Parfumo has nothing for a line (new or sparse pages).
            for key in ("Image", "Accords", "Notes"):
                if not lines[key]:
                    del lines[key]
            for key, label in (("Season", "Season votes"), ("Occasion", "Occasion votes"), ("Type", "Type votes")):
                if p.votes.get(key):
                    lines[label] = p.votes[key]
            new = _set_lines(desc, lines, defaults)
            # Drop vote lines a previous (possibly wrong) match left behind when this page has none.
            for label in ("Season votes", "Occasion votes", "Type votes"):
                if label not in lines:
                    new = re.sub(rf"(?m)^{re.escape(label)}:[^\n]*\n?", "", new).strip()
            found = True
        if new != desc:
            await hass.services.async_call(
                "todo", "update_item", {"item": item["uid"], "description": new}, target={"entity_id": entity_id}, blocking=True,
            )
        return {"found": found, "item": item["summary"], "perfume": result}

    hass.services.async_register(DOMAIN, "search", search, schema=SEARCH_SCHEMA, supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "lookup", lookup, schema=LOOKUP_SCHEMA, supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "update_todo_item", update_todo_item, schema=UPDATE_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # A cookie jar of its own: Parfumo ties the vote charts to the session the page was read in.
    session = async_create_clientsession(hass, auto_cleanup=False, cookie_jar=aiohttp.CookieJar())
    entry.runtime_data = ParfumoClient(session, Path(hass.config.path(*IMAGE_SUBDIR)))
    entry.async_on_unload(lambda: hass.async_create_task(session.close()))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return True

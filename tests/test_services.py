"""The parfumo.update_todo_item service against a real (minimal) Home Assistant core."""

import asyncio

import pytest

from .conftest import HAS_HA

pytestmark = pytest.mark.skipif(not HAS_HA, reason="Home Assistant is not installed")


def run_in_hass(body):
    async def main(tmp):
        from homeassistant.core import HomeAssistant, SupportsResponse
        from homeassistant.setup import async_setup_component
        from homeassistant import loader

        hass = HomeAssistant(tmp)
        hass.config.skip_pip = True
        loader.async_setup(hass)
        from homeassistant import config_entries
        from homeassistant.helpers import area_registry, category_registry, device_registry, entity_registry, floor_registry, label_registry

        for reg in (area_registry, floor_registry, label_registry, category_registry, device_registry, entity_registry):
            await reg.async_load(hass)
        hass.config_entries = config_entries.ConfigEntries(hass, {})
        await hass.config_entries.async_initialize()
        await hass.async_start()
        try:
            import custom_components.parfumo as integ
            from custom_components.parfumo import client as client_mod
            from custom_components.parfumo.client import ParfumoClient
            from .test_client import ROUTES, FakeSession

            client_mod.MIN_INTERVAL = 0
            session = FakeSession(ROUTES)
            integ._client = lambda _hass: ParfumoClient(session)
            store = []

            async def get_items(call):
                return {"todo.fragrances": {"items": store}}

            async def update_item(call):
                next(i for i in store if i["uid"] == call.data["item"])["description"] = call.data["description"]

            hass.services.async_register("todo", "get_items", get_items, supports_response=SupportsResponse.ONLY)
            hass.services.async_register("todo", "update_item", update_item)
            assert await async_setup_component(hass, "parfumo", {})
            await body(hass, store, session)
        finally:
            await hass.async_stop(force=True)

    return main


@pytest.fixture
def hass_run(tmp_path):
    def go(body):
        asyncio.run(run_in_hass(body)(str(tmp_path)))
    return go


async def call(hass, item, **extra):
    return await hass.services.async_call(
        "parfumo", "update_todo_item", {"entity_id": "todo.fragrances", "item": item, "save_image": False, **extra},
        blocking=True, return_response=True,
    )


def test_set_lines_replaces_and_appends():
    from custom_components.parfumo import _set_lines

    desc = "Brand: Old\nStars: 4/5\nInspired by: Le Labo Santal 33"
    out = _set_lines(desc, {"Brand": "New", "Accords": "Woody"}, {"Stars": "unrated", "Last used": "unknown"})
    assert out == "Brand: New\nStars: 4/5\nInspired by: Le Labo Santal 33\nAccords: Woody\nLast used: unknown"


def test_update_fills_lines_and_keeps_the_rest(hass_run):
    async def body(hass, store, session):
        store.append({"uid": "u1", "summary": "Woody Sandalwood", "status": "needs_action",
                      "description": "Inspired by: Le Labo Santal 33\nStars: 4/5\nParfumo: https://www.parfumo.com/Perfumes/Test_House/test-one"})
        res = await call(hass, "woody sandalwood")
        assert res["found"] and res["item"] == "Woody Sandalwood"
        d = store[0]["description"]
        assert "Inspired by: Le Labo Santal 33" in d and "Stars: 4/5" in d and "Last used: unknown" in d
        assert "Accords: Woody, Spicy" in d and "Notes: Bergamot, Cardamom, Iris, Sandalwood" in d
        assert "Parfumo score: 7.9/10" in d and "Season votes: Fall 40%" in d
        assert session.calls[0][1].endswith("/Perfumes/Test_House/test-one"), "uses the item's own Parfumo link"
    hass_run(body)


def test_sparse_page_keeps_accords_and_drops_stale_votes(hass_run):
    from .pages import SPARSE
    from .test_client import ROUTES, FakeResponse

    async def body(hass, store, session):
        session.routes = {**ROUTES, "https://www.parfumo.com/Perfumes/": FakeResponse(text=SPARSE)}
        store.append({"uid": "u2", "summary": "Frutiger Aero", "status": "needs_action", "description":
                      "Accords: Aquatic, Fresh\nNotes: Aloe\nImage: /local/parfumo/old.jpg\nSeason votes: Winter 100%\n"
                      "Parfumo: https://www.parfumo.com/Perfumes/New_Brand/fresh-release"})
        await call(hass, "u2")
        d = store[0]["description"]
        assert "Accords: Aquatic, Fresh" in d and "Notes: Aloe" in d and "Image: /local/parfumo/old.jpg" in d
        assert "unknown" not in d.split("Last used")[0]
        assert "Season votes" not in d and "Parfumo score: ?/10" in d
    hass_run(body)


def test_not_found_and_unknown_item(hass_run):
    from homeassistant.exceptions import ServiceValidationError
    from .test_client import ROUTES, FakeResponse

    async def body(hass, store, session):
        session.routes = {**ROUTES, "https://www.parfumo.com/s_perfumes_x.php": FakeResponse(text="<div class=pgrid></div>")}
        store.append({"uid": "u3", "summary": "Mystery oil", "status": "needs_action", "description": "Type: Roll-on"})
        res = await call(hass, "Mystery oil")
        assert res["found"] is False and store[0]["description"].startswith("Type: Roll-on\nParfumo: not found")
        with pytest.raises(ServiceValidationError):
            await call(hass, "Nope")
    hass_run(body)

"""A small, polite client for Parfumo's public pages: one request at a time, a pause between them, and a cache."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
from pathlib import Path
from urllib.parse import quote_plus

import aiohttp

from .const import CACHE_SECONDS, MIN_INTERVAL, USER_AGENT
from .parser import BASE, Perfume, SearchHit, parse_classification, parse_perfume, parse_search, path_of

_LOGGER = logging.getLogger(__name__)


class ParfumoError(Exception):
    """Parfumo could not be reached, refused the request, or the page was not what we expected."""


class ParfumoClient:
    def __init__(self, session: aiohttp.ClientSession, image_dir: Path | None = None) -> None:
        self._session = session
        self._image_dir = image_dir
        self._lock = asyncio.Lock()
        self._last = 0.0
        self._cache: dict[str, tuple[float, object]] = {}

    async def _request(self, method: str, url: str, *, data: dict | None = None, referer: str = "", raw: bool = False):
        async with self._lock:
            wait = MIN_INTERVAL - (time.monotonic() - self._last)
            if wait > 0:
                await asyncio.sleep(wait)
            headers = {"User-Agent": USER_AGENT, "Accept-Language": "en"}
            if referer:
                headers["Referer"] = referer
            if data is not None:
                headers["X-Requested-With"] = "XMLHttpRequest"
            try:
                async with self._session.request(method, url, data=data, headers=headers, timeout=aiohttp.ClientTimeout(total=25)) as resp:
                    self._last = time.monotonic()
                    if resp.status == 429:
                        raise ParfumoError("Parfumo is rate-limiting requests; try again later")
                    if resp.status >= 400:
                        raise ParfumoError(f"Parfumo answered HTTP {resp.status} for {url}")
                    return await resp.read() if raw else await resp.text()
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                self._last = time.monotonic()
                raise ParfumoError(f"Could not reach Parfumo: {err}") from err

    def _cached(self, key: str):
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
            return hit[1]
        return None

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        query = " ".join(str(query or "").split())
        if not query:
            return []
        key = f"s:{query.lower()}:{limit}"
        if (hit := self._cached(key)) is not None:
            return hit
        html = await self._request("GET", f"{BASE}/s_perfumes_x.php?v=grid&filter={quote_plus(query)}")
        hits = parse_search(html, limit)
        self._cache[key] = (time.monotonic(), hits)
        return hits

    async def perfume(self, url: str, votes: bool = True) -> Perfume:
        path = path_of(url)
        if not path:
            raise ParfumoError(f"Not a Parfumo perfume page: {url}")
        key = f"p:{path}:{votes}"
        if (hit := self._cached(key)) is not None:
            return hit
        page_url = BASE + path
        p = parse_perfume(await self._request("GET", page_url), path)
        if votes and p.class_p and p.class_h:
            try:
                html = await self._request(
                    "POST", f"{BASE}/action/perfume/get_classification_chart.php",
                    data={"type": "pie", "p": p.class_p, "h": p.class_h, "csrf_key": p.csrf}, referer=page_url,
                )
                p.votes = parse_classification(html)
            except ParfumoError as err:
                _LOGGER.debug("Parfumo votes for %s not available: %s", path, err)
        self._cache[key] = (time.monotonic(), p)
        return p

    async def find(self, query: str) -> Perfume | None:
        """The first search hit, read in full."""
        hits = await self.search(query, 1)
        return await self.perfume(hits[0].url) if hits else None

    async def save_image(self, url: str, hass_write) -> str:
        """Download a bottle picture into www/parfumo once; returns its /local/ path ('' when there's nothing to save)."""
        if not url or not self._image_dir:
            return ""
        stem = re.sub(r"[^a-z0-9-]+", "-", url.split("/")[-1].split("?")[0].rsplit(".", 1)[0].lower()).strip("-")[:60]
        name = f"{stem or 'bottle'}-{hashlib.sha1(url.encode()).hexdigest()[:8]}.jpg"
        target = self._image_dir / name
        if not await hass_write(target.exists):
            data = await self._request("GET", url, raw=True)
            if not data or len(data) < 200:
                raise ParfumoError("Parfumo sent an empty picture")

            def _write() -> None:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)

            await hass_write(_write)
        return f"/local/parfumo/{name}"

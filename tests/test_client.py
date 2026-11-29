import asyncio

import pytest

from custom_components.parfumo import client as client_mod
from custom_components.parfumo.client import ParfumoClient, ParfumoError

from .pages import CHART, PERFUME, SEARCH


class FakeResponse:
    def __init__(self, status=200, text="", body=b""):
        self.status, self._text, self._body = status, text, body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def text(self):
        return self._text

    async def read(self):
        return self._body


class FakeSession:
    """Answers by URL and records every request."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def request(self, method, url, data=None, headers=None, timeout=None):
        self.calls.append((method, url, data, headers))
        for prefix, resp in self.routes.items():
            if url.startswith(prefix):
                return resp() if callable(resp) else resp
        return FakeResponse(404)


ROUTES = {
    "https://www.parfumo.com/s_perfumes_x.php": FakeResponse(text=SEARCH),
    "https://www.parfumo.com/Perfumes/": FakeResponse(text=PERFUME),
    "https://www.parfumo.com/action/perfume/get_classification_chart.php": FakeResponse(text=CHART),
    "https://media.parfumo.com/": FakeResponse(body=b"\xff\xd8" + b"0" * 400),
}


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr(client_mod, "MIN_INTERVAL", 0)


def run(coro):
    return asyncio.run(coro)


def test_search_is_cached_and_encoded():
    s = FakeSession(ROUTES)
    c = ParfumoClient(s)
    hits = run(c.search("  black   reserve "))
    assert hits[0].name.startswith("Test One")
    run(c.search("black reserve"))
    assert len(s.calls) == 1 and s.calls[0][1].endswith("filter=black+reserve")
    assert run(c.search("   ")) == []


def test_perfume_fetches_votes_with_the_page_tokens():
    s = FakeSession(ROUTES)
    p = run(ParfumoClient(s).perfume("https://www.parfumo.com/Perfumes/Test_House/test-one"))
    assert p.votes["Season"].startswith("Fall 40%")
    method, url, data, headers = s.calls[1]
    assert method == "POST" and data == {"type": "pie", "p": "12345", "h": "0123456789abcdef0123456789abcdef", "csrf_key": "tok123"}
    assert headers["Referer"].endswith("/Perfumes/Test_House/test-one")


def test_perfume_without_votes_skips_the_chart():
    s = FakeSession(ROUTES)
    p = run(ParfumoClient(s).perfume("/Perfumes/Test_House/test-one", votes=False))
    assert p.votes == {} and len(s.calls) == 1


def test_chart_failure_still_returns_the_perfume():
    routes = dict(ROUTES)
    routes["https://www.parfumo.com/action/"] = FakeResponse(500)
    routes.pop("https://www.parfumo.com/action/perfume/get_classification_chart.php")
    p = run(ParfumoClient(FakeSession(routes)).perfume("/Perfumes/Test_House/test-one"))
    assert p.name == "Test One" and p.votes == {}


def test_errors():
    c = ParfumoClient(FakeSession({"https://www.parfumo.com/": FakeResponse(429)}))
    with pytest.raises(ParfumoError, match="rate-limiting"):
        run(c.search("x"))
    with pytest.raises(ParfumoError, match="Not a Parfumo perfume page"):
        run(c.perfume("https://example.com/x"))
    with pytest.raises(ParfumoError, match="HTTP 404"):
        run(ParfumoClient(FakeSession({})).search("x"))


def test_find_returns_none_without_hits():
    c = ParfumoClient(FakeSession({"https://www.parfumo.com/s_perfumes_x.php": FakeResponse(text="<div class=pgrid></div>")}))
    assert run(c.find("nothing")) is None


async def _executor(fn):
    return fn()


def test_save_image_writes_once(tmp_path):
    s = FakeSession(ROUTES)
    c = ParfumoClient(s, tmp_path / "parfumo")
    url = "https://media.parfumo.com/perfumes/aa/aa1111_test-one_1200.jpg?width=480&aspect_ratio=1:1"
    path = run(c.save_image(url, _executor))
    assert path.startswith("/local/parfumo/aa1111-test-one-1200-") and path.endswith(".jpg")
    assert (tmp_path / "parfumo" / path.rsplit("/", 1)[1]).stat().st_size > 200
    assert run(c.save_image(url, _executor)) == path
    assert len(s.calls) == 1
    assert run(c.save_image("", _executor)) == ""


def test_save_image_rejects_empty_picture(tmp_path):
    c = ParfumoClient(FakeSession({"https://media.parfumo.com/": FakeResponse(body=b"")}), tmp_path)
    with pytest.raises(ParfumoError, match="empty picture"):
        run(c.save_image("https://media.parfumo.com/perfumes/a/b.jpg", _executor))

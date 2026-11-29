"""Read Parfumo's public HTML pages. Pure functions, no I/O, so they can be tested on saved pages."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from bs4 import BeautifulSoup

BASE = "https://www.parfumo.com"
_PERFUME_PATH = re.compile(r"^/Perfumes/(?!Tops/|Trends|Dupes|Release_Years)[^/?#]+/[^/?#]+$")
_CLASS_CALL = re.compile(r"get_classification_chart\.php.{0,80}?p:\s*(\d+),\s*h:\s*['\"]([0-9a-f]{32})['\"]", re.S)
_CSRF = re.compile(r"csrf_key\s*:\s*['\"]([^'\"]+)['\"]")
_PLACEHOLDER = "/assets/images/perfume_bottle/"


@dataclass
class SearchHit:
    name: str
    brand: str
    url: str
    image: str = ""
    year: str = ""


@dataclass
class Perfume:
    name: str
    brand: str
    url: str
    year: str = ""
    concentration: str = ""
    image: str = ""
    accords: list[str] = field(default_factory=list)
    notes_top: list[str] = field(default_factory=list)
    notes_heart: list[str] = field(default_factory=list)
    notes_base: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    rating: float | None = None
    longevity: float | None = None
    sillage: float | None = None
    bottle: float | None = None
    votes: dict[str, str] = field(default_factory=dict)
    # For the classification request; not part of the result.
    class_p: str = ""
    class_h: str = ""
    csrf: str = ""

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key in ("class_p", "class_h", "csrf"):
            data.pop(key)
        return data


def path_of(url: str) -> str:
    """'https://www.parfumo.com/Perfumes/A/B?x' or '/Perfumes/A/B' → '/Perfumes/A/B', or '' if not a perfume page."""
    m = re.match(r"^(?:https?://(?:www\.)?parfumo\.[a-z.]+)?(/Perfumes/[^?#\s]+)", (url or "").strip(), re.I)
    path = m.group(1).rstrip("/") if m else ""
    return path if _PERFUME_PATH.match(path) else ""


def bottle_image(url: str, width: int = 480) -> str:
    """A square bottle picture from either kind of Parfumo image URL, or '' for the placeholder."""
    if not url or _PLACEHOLDER in url:
        return ""
    url = url.replace("/perfume_social/", "/perfumes/").split("?", 1)[0]
    if "media.parfumo.com/perfumes/" not in url:
        return ""
    return f"{url}?width={width}&aspect_ratio=1:1"


def _text(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""


def _num(text: str) -> float | None:
    m = re.search(r"\d+(?:[.,]\d+)?", text or "")
    return float(m.group(0).replace(",", ".")) if m else None


def parse_search(html: str, limit: int = 10) -> list[SearchHit]:
    soup = BeautifulSoup(html, "html.parser")
    hits: list[SearchHit] = []
    seen: set[str] = set()
    for col in soup.select(".pgrid > .col"):
        link = col.select_one(".name a[href]")
        path = path_of(link["href"]) if link else ""
        if not path or path in seen:
            continue
        seen.add(path)
        label = link.select_one(".label_a")
        conc = _text(label)
        if label:
            label.extract()
        name = _text(link) + (f" ({conc})" if conc else "")
        brand = _text(col.select_one(".brand a[href*='/Perfumes/']"))
        img = col.select_one(".image img")
        year = _text(col.select_one(".release_year")).strip("()")
        hits.append(SearchHit(name=name, brand=brand, url=BASE + path, image=bottle_image(img.get("src", "") if img else ""), year=year))
        if len(hits) >= limit:
            break
    return hits


def parse_perfume(html: str, url: str) -> Perfume:
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.select_one("h1.p_name_h1")
    brand = _text(soup.select_one("h1.p_name_h1 [itemprop=brand] [itemprop=name]"))
    year = _text(soup.select_one("h1.p_name_h1 a[href*='/Release_Years/']"))
    conc = _text(soup.select_one("h1.p_name_h1 .p_con"))
    name = ""
    if h1:
        name = "".join(t for t in h1.find_all(string=True, recursive=False)).strip()
        name = re.sub(r"\s+", " ", name) or _text(h1)
    if not name:
        og = soup.select_one('meta[property="og:title"]')
        name = (og.get("content", "") if og else "").split(" by ")[0].strip()
    if not brand:
        parts = path_of(url).split("/")
        brand = parts[2].replace("_", " ") if len(parts) > 2 else ""

    og_img = soup.select_one('meta[property="og:image"]')
    image = bottle_image(og_img.get("content", "") if og_img else "")

    def notes(sel: str) -> list[str]:
        out: list[str] = []
        for el in soup.select(sel):
            img = el.select_one("img[alt]")
            label = (img.get("alt", "") if img else "") or _text(el)
            if label and label not in out:
                out.append(label)
        return out

    top = notes(".notes_list .nb_t .clickable_note_img")
    heart = notes(".notes_list .nb_m .clickable_note_img")
    base = notes(".notes_list .nb_b .clickable_note_img")
    flat = notes(".notes_list .nb_n .clickable_note_img")
    all_notes = list(dict.fromkeys(top + heart + base + flat))

    accords: list[str] = []
    for el in soup.select(".s-circle-container .text-xs"):
        t = _text(el)
        if t and t not in accords:
            accords.append(t)

    scores: dict[str, float | None] = {}
    for el in soup.select(".rating-score"):
        classes = el.get("class", [])
        for color, key in (("blue", "rating"), ("pink", "longevity"), ("purple", "sillage"), ("green", "bottle")):
            if color in classes and key not in scores:
                scores[key] = _num(_text(el))

    m = _CLASS_CALL.search(html)
    c = _CSRF.search(html)
    return Perfume(
        name=name, brand=brand, url=BASE + path_of(url), year=year, concentration=conc, image=image, accords=accords,
        notes_top=top, notes_heart=heart, notes_base=base, notes=all_notes,
        rating=scores.get("rating"), longevity=scores.get("longevity"), sillage=scores.get("sillage"), bottle=scores.get("bottle"),
        class_p=m.group(1) if m else "", class_h=m.group(2) if m else "", csrf=c.group(1) if c else "",
    )


def parse_classification(html: str) -> dict[str, str]:
    """The community charts: {'Season': 'Fall 35%, Spring 30%, …', 'Occasion': …, 'Type': …}."""
    soup = BeautifulSoup(html, "html.parser")
    out: dict[str, str] = {}
    titles = soup.select(".pchart-title")
    for title in titles:
        box = title.find_next(attrs={"aria-label": re.compile(r"%")})
        label = box.get("aria-label", "") if box else ""
        key = _text(title)
        if key and label and key not in out:
            out[key] = label.strip()
    return out

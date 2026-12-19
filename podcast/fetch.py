"""Gom tin từ RSS (dự phòng: quét trang chủ) và tải nội dung bài viết."""
from __future__ import annotations

import calendar
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

from .sources import SOURCES

log = logging.getLogger(__name__)

UA = "Mozilla/5.0 (compatible; TinTucHangNgayPodcast/1.0)"
HEADERS = {"User-Agent": UA, "Accept-Language": "vi,en;q=0.8"}
TIMEOUT = 20
MAX_AGE_HOURS = 30
PER_SOURCE_LIMIT = 40


@dataclass
class Item:
    id: str
    source: str
    weight: int
    title: str
    link: str
    summary: str = ""
    published: float | None = None
    body: str = field(default="", repr=False)


def _clean(text: str) -> str:
    text = BeautifulSoup(text or "", "html.parser").get_text(" ")
    return re.sub(r"\s+", " ", text).strip()


def _get(url: str) -> requests.Response | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        if r.status_code == 200 and r.content:
            return r
        log.warning("HTTP %s cho %s", r.status_code, url)
    except requests.RequestException as e:
        log.warning("Lỗi tải %s: %s", url, e)
    return None


def _from_rss(src: dict) -> list[dict]:
    out = []
    for url in src["rss"]:
        r = _get(url)
        if not r:
            continue
        feed = feedparser.parse(r.content)
        for e in feed.entries:
            ts = None
            for key in ("published_parsed", "updated_parsed"):
                if e.get(key):
                    ts = calendar.timegm(e[key])
                    break
            out.append({
                "title": _clean(e.get("title", "")),
                "link": e.get("link", ""),
                "summary": _clean(e.get("summary", ""))[:500],
                "published": ts,
            })
    return out


def _from_homepage(src: dict) -> list[dict]:
    """Dự phòng khi RSS hỏng: lấy các liên kết bài viết trên trang chủ."""
    r = _get(src["home"])
    if not r:
        return []
    soup = BeautifulSoup(r.content, "html.parser")
    host = urlparse(src["home"]).netloc.replace("www.", "")
    seen, out = set(), []
    for a in soup.find_all("a", href=True):
        title = _clean(a.get("title") or a.get_text(" "))
        href = urljoin(src["home"], a["href"])
        if host not in urlparse(href).netloc or href in seen:
            continue
        if len(title.split()) < 6 or not re.search(r"(\.html?|\.htm|-\d{5,}|/post\d+)", href):
            continue
        seen.add(href)
        out.append({"title": title, "link": href, "summary": "", "published": None})
    return out


def _collect_source(src: dict) -> list[dict]:
    items = _from_rss(src)
    if not items:
        log.info("RSS của %s không dùng được, quét trang chủ", src["name"])
        items = _from_homepage(src)
    now = time.time()
    fresh, seen = [], set()
    for it in items:
        if not it["title"] or not it["link"] or it["link"] in seen:
            continue
        if it["published"] and now - it["published"] > MAX_AGE_HOURS * 3600:
            continue
        seen.add(it["link"])
        fresh.append(it)
    log.info("%s: %d tin", src["name"], len(fresh))
    return fresh[:PER_SOURCE_LIMIT]


def collect_all() -> list[Item]:
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_collect_source, SOURCES))
    items: list[Item] = []
    for src, rows in zip(SOURCES, results):
        for row in rows:
            items.append(Item(id=f"t{len(items)}", source=src["name"], weight=src["weight"], **row))
    log.info("Tổng cộng %d tin từ %d nguồn", len(items), sum(1 for r in results if r))
    return items


def fetch_body(item: Item, max_chars: int = 4000) -> str:
    """Tải nội dung bài: các đoạn <p> trong phần thân bài."""
    r = _get(item.link)
    if not r:
        return item.summary
    soup = BeautifulSoup(r.content, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
        tag.decompose()
    container = soup.find("article") or soup.find(class_=re.compile(r"(detail|content|article|body)", re.I)) or soup
    paras = [_clean(p.get_text(" ")) for p in container.find_all("p")]
    text = "\n".join(p for p in paras if len(p) > 40)
    if not text:
        meta = soup.find("meta", attrs={"property": "og:description"})
        text = meta["content"] if meta and meta.get("content") else item.summary
    return text[:max_chars]


def fetch_bodies(items: list[Item]) -> None:
    with ThreadPoolExecutor(max_workers=8) as pool:
        for it, body in zip(items, pool.map(fetch_body, items)):
            it.body = body

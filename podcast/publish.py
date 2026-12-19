"""Cập nhật docs/episodes.json và docs/feed.xml (RSS podcast) cho GitHub Pages."""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

log = logging.getLogger(__name__)

DOCS = Path(__file__).resolve().parent.parent / "docs"
EPISODES = DOCS / "episodes.json"
KEEP = int(os.environ.get("KEEP_EPISODES", "30"))
PODCAST_NAME = os.environ.get("PODCAST_NAME", "Tin tức hằng ngày")


def site_url() -> str:
    url = os.environ.get("SITE_URL", "").strip()
    return (url.rstrip("/") + "/") if url else "./"


def load() -> list[dict]:
    return json.loads(EPISODES.read_text("utf-8")) if EPISODES.exists() else []


def save(episodes: list[dict]) -> None:
    episodes.sort(key=lambda e: e["date"], reverse=True)
    for old in episodes[KEEP:]:  # xoá audio cũ để kho không phình to
        (DOCS / old["audio"]).unlink(missing_ok=True)
        log.info("Xoá tập cũ %s", old["date"])
    episodes = episodes[:KEEP]
    EPISODES.write_text(json.dumps(episodes, ensure_ascii=False, indent=2), "utf-8")
    write_feed(episodes)


def add(ep: dict) -> None:
    episodes = [e for e in load() if e["date"] != ep["date"]]
    episodes.append(ep)
    save(episodes)


def write_feed(episodes: list[dict]) -> None:
    base = site_url()
    items = []
    for e in episodes:
        pub = format_datetime(datetime.fromisoformat(e["published"]).astimezone(timezone.utc))
        notes = "\n".join(f"• {s['headline']}: {s['summary']}" for s in e.get("stories", []))
        items.append(f"""    <item>
      <title>{escape(e['title'])}</title>
      <description>{escape(e['description'] + chr(10) + chr(10) + notes)}</description>
      <pubDate>{pub}</pubDate>
      <guid isPermaLink="false">{escape(e['date'])}</guid>
      <link>{escape(base)}#{e['date']}</link>
      <enclosure url="{escape(base + e['audio'])}" length="{e['bytes']}" type="audio/mpeg"/>
      <itunes:duration>{e['duration']}</itunes:duration>
      <itunes:explicit>false</itunes:explicit>
    </item>""")
    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{escape(PODCAST_NAME)}</title>
    <link>{escape(base)}</link>
    <atom:link href="{escape(base)}feed.xml" rel="self" type="application/rss+xml"/>
    <language>vi</language>
    <description>Bản tin tổng hợp tự động mỗi sáng từ các báo chính luận và báo lớn của Việt Nam.</description>
    <itunes:author>{escape(PODCAST_NAME)}</itunes:author>
    <itunes:image href="{escape(base)}icons/icon-1024.png"/>
    <itunes:category text="News"/>
    <itunes:explicit>false</itunes:explicit>
{chr(10).join(items)}
  </channel>
</rss>
"""
    (DOCS / "feed.xml").write_text(feed, "utf-8")

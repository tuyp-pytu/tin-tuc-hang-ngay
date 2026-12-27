"""Chạy toàn bộ: gom tin -> biên tập -> đọc -> đăng.

    python -m podcast.main            # chạy đầy đủ
    python -m podcast.main --dry-run  # chỉ gom tin + viết kịch bản, không gọi ElevenLabs
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import editor, fetch, publish, tts
from .textclean import clean_markup, for_speech

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
WEEKDAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    now = datetime.now(TZ)
    date_iso = now.strftime("%Y-%m-%d")
    date_vi = f"{WEEKDAYS[now.weekday()]}, ngày {now.day} tháng {now.month} năm {now.year}"

    if not args.dry_run and os.environ.get("SKIP_IF_EXISTS") == "1" and any(e["date"] == date_iso for e in publish.load()):
        logging.info("Đã có bản tin ngày %s, bỏ qua lần chạy này", date_iso)
        return 0

    items = fetch.collect_all()
    if len(items) < 5:
        logging.error("Quá ít tin (%d), dừng lại", len(items))
        return 1

    ep = editor.build_episode(items, date_vi)
    ep["script"] = clean_markup(ep["script"])
    work = Path("work")
    work.mkdir(exist_ok=True)
    (work / f"{date_iso}.json").write_text(json.dumps(ep, ensure_ascii=False, indent=2), "utf-8")
    logging.info("Kịch bản: %d ký tự, %d tin", len(ep["script"]), len(ep["stories"]))
    if args.dry_run:
        print(ep["script"])
        return 0

    rel = f"audio/{date_iso}.mp3"
    mp3 = publish.DOCS / rel
    voice = tts.synthesize(for_speech(ep["script"]), mp3)
    publish.add({
        "date": date_iso,
        "date_label": date_vi,
        "published": now.isoformat(),
        "title": ep["title"],
        "description": ep["description"],
        "stories": ep["stories"],
        "script": ep["script"],
        "audio": rel,
        "bytes": mp3.stat().st_size,
        "duration": tts.duration_seconds(mp3),
        "voice": voice,
    })
    logging.info("Đã đăng tập %s", date_iso)
    return 0


if __name__ == "__main__":
    sys.exit(main())

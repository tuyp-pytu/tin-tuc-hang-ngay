"""Biên tập: chọn tin quan trọng, viết tóm tắt và kịch bản podcast bằng Claude.

Nếu không có ANTHROPIC_API_KEY, dùng chế độ dự phòng (xếp hạng theo độ phủ + trọng số nguồn,
kịch bản ghép từ sapo của bài báo).
"""
from __future__ import annotations

import json
import logging
import os
import re
from collections import Counter

from .fetch import Item, fetch_bodies

log = logging.getLogger(__name__)

MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
NUM_STORIES = int(os.environ.get("NUM_STORIES", "8"))
TARGET_MINUTES = int(os.environ.get("TARGET_MINUTES", "8"))
PODCAST_NAME = os.environ.get("PODCAST_NAME", "Tin tức hằng ngày")


def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or list(props),
            "additionalProperties": False}


SELECT_SCHEMA = _obj({
    "stories": {"type": "array", "items": _obj({
        "item_ids": {"type": "array", "items": {"type": "string"}},
        "reason": {"type": "string"},
    })},
})

WRITE_SCHEMA = _obj({
    "title": {"type": "string"},
    "description": {"type": "string"},
    "stories": {"type": "array", "items": _obj({
        "headline": {"type": "string"},
        "summary": {"type": "string"},
        "category": {"type": "string"},
        "story_index": {"type": "integer"},
    })},
    "script": {"type": "string"},
})

SYSTEM = (
    f"Bạn là biên tập viên kiêm người dẫn chương trình podcast tin tức tiếng Việt \"{PODCAST_NAME}\". "
    "Bạn làm việc chính xác, trung thực với nguồn tin, văn phong trang trọng nhưng gần gũi, "
    "đúng chuẩn báo chí Việt Nam. Không bịa thêm chi tiết, con số hay trích dẫn không có trong nguồn."
)


def _call(client, prompt: str, schema: dict, max_tokens: int) -> dict:
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=max_tokens,
        system=SYSTEM,
        thinking={"type": "adaptive"},
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"Claude từ chối yêu cầu: {msg.stop_details}")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Phản hồi bị cắt do max_tokens")
    text = next(b.text for b in msg.content if b.type == "text")
    return json.loads(text)


def _select(client, items: list[Item], date_str: str) -> list[list[Item]]:
    by_id = {it.id: it for it in items}
    lines = [f"{it.id} | {it.source} | {it.title} | {it.summary[:200]}" for it in items]
    prompt = (
        f"Hôm nay là {date_str}. Dưới đây là danh sách tin trong ~24 giờ qua từ các báo Việt Nam "
        "(định dạng: id | nguồn | tiêu đề | sapo).\n\n"
        + "\n".join(lines)
        + f"\n\nHãy chọn {NUM_STORIES} sự kiện QUAN TRỌNG NHẤT cho bản tin buổi sáng. Tiêu chí: "
        "ưu tiên chủ trương, chính sách, hoạt động của Đảng, Nhà nước, Quốc hội, Chính phủ; kinh tế vĩ mô; "
        "đối ngoại và thời sự quốc tế lớn; các sự việc ảnh hưởng rộng tới đời sống người dân "
        "(thiên tai, an toàn, giá cả, giáo dục, y tế). Ưu tiên sự kiện được nhiều báo đưa tin và tin từ "
        "báo chính luận (Nhân Dân, Báo Chính phủ, QĐND, CAND, TTXVN). Tránh tin giật gân, giải trí, "
        "quảng cáo. Nhóm các bài cùng nói về một sự kiện vào cùng một mục (item_ids). "
        "Sắp xếp theo mức độ quan trọng giảm dần. Mục tiêu đa dạng lĩnh vực."
    )
    data = _call(client, prompt, SELECT_SCHEMA, 16000)
    groups = []
    for s in data["stories"]:
        group = [by_id[i] for i in s["item_ids"] if i in by_id]
        if group:
            groups.append(group)
    return groups[:NUM_STORIES]


def _write(client, groups: list[list[Item]], date_str: str) -> dict:
    blocks = []
    for n, group in enumerate(groups):
        parts = [f"### Sự kiện {n}"]
        for it in group[:3]:
            parts.append(f"[{it.source}] {it.title}\n{it.body or it.summary}")
        blocks.append("\n\n".join(parts))
    words = TARGET_MINUTES * 150
    prompt = (
        f"Hôm nay là {date_str}. Dưới đây là nội dung các sự kiện đã chọn cho bản tin sáng nay.\n\n"
        + "\n\n".join(blocks)
        + "\n\nHãy viết:\n"
        "1. title: tiêu đề tập podcast (ngắn, nêu 1-2 tin nổi bật nhất).\n"
        "2. description: mô tả tập 2-3 câu.\n"
        "3. stories: với mỗi sự kiện (giữ đúng thứ tự, story_index = số thứ tự sự kiện), viết headline "
        "ngắn gọn, summary 2-4 câu chính xác theo nguồn, category (Thời sự, Chính trị, Kinh tế, Thế giới, "
        "Xã hội, Pháp luật, Giáo dục, Y tế, Khoa học - Công nghệ, Thể thao, Văn hóa...).\n"
        f"4. script: kịch bản đọc liền mạch cho MỘT người dẫn, dài khoảng {words} từ (~{TARGET_MINUTES} phút). "
        f"Mở đầu chào buổi sáng, giới thiệu chương trình \"{PODCAST_NAME}\" và ngày {date_str}, điểm qua các "
        "tin chính; sau đó lần lượt từng tin với câu chuyển ý tự nhiên, nêu nguồn báo; kết thúc bằng lời chào. "
        "Viết để ĐỌC THÀNH TIẾNG: câu ngắn vừa phải, không dùng ký hiệu, gạch đầu dòng, markdown, emoji, "
        "URL hay chữ viết tắt khó đọc (viết đầy đủ khi cần, ví dụ 'Tổng Bí thư', 'phần trăm', 'tỷ đồng'); "
        "viết số theo cách đọc tự nhiên. Mỗi tin là một đoạn, các đoạn cách nhau bằng một dòng trống."
    )
    return _call(client, prompt, WRITE_SCHEMA, 32000)


# ---------------------------------------------------------------- dự phòng không dùng LLM

def _tokens(title: str) -> set[str]:
    words = re.findall(r"\w+", title.lower())
    return {" ".join(words[i:i + 2]) for i in range(len(words) - 1)}


def _fallback(items: list[Item], date_str: str) -> dict:
    counts = Counter(t for it in items for t in _tokens(it.title))
    def score(it: Item) -> float:
        toks = _tokens(it.title)
        cover = sum(counts[t] - 1 for t in toks) / (len(toks) or 1)
        return it.weight * 2 + cover
    chosen: list[Item] = []
    used: list[set[str]] = []
    for it in sorted(items, key=score, reverse=True):
        toks = _tokens(it.title)
        if any(len(toks & u) >= 3 for u in used):  # trùng sự kiện đã chọn
            continue
        used.append(toks)
        chosen.append(it)
        if len(chosen) >= NUM_STORIES:
            break
    fetch_bodies(chosen)
    stories, paras = [], []
    for it in chosen:
        text = it.summary or it.body[:400]
        stories.append({"headline": it.title, "summary": text, "category": "Tin tức",
                        "sources": [{"name": it.source, "url": it.link}]})
        paras.append(f"Theo báo {it.source}: {it.title}. {text}")
    script = (f"Chào buổi sáng. Đây là chương trình {PODCAST_NAME}, ngày {date_str}.\n\n"
              + "\n\n".join(paras)
              + f"\n\nCảm ơn bạn đã lắng nghe {PODCAST_NAME}. Hẹn gặp lại vào sáng mai.")
    return {"title": chosen[0].title if chosen else f"Bản tin {date_str}",
            "description": "Bản tin tổng hợp tự động.", "stories": stories, "script": script}


def build_episode(items: list[Item], date_str: str) -> dict:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        log.warning("Không có ANTHROPIC_API_KEY: dùng chế độ dự phòng")
        return _fallback(items, date_str)
    import anthropic
    client = anthropic.Anthropic()
    groups = _select(client, items, date_str)
    log.info("Đã chọn %d sự kiện", len(groups))
    fetch_bodies([it for g in groups for it in g[:3]])
    ep = _write(client, groups, date_str)
    for s in ep["stories"]:
        idx = s.pop("story_index", None)
        group = groups[idx] if isinstance(idx, int) and 0 <= idx < len(groups) else []
        s["sources"] = [{"name": it.source, "url": it.link} for it in group]
    return ep

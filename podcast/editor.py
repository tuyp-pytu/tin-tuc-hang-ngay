"""Biên tập: chọn tin, viết tóm tắt và kịch bản theo khung `khung_kich_ban.md`.

- Có GEMINI_API_KEY (Google Gemini) hoặc ANTHROPIC_API_KEY (Claude): AI chọn tin, đối chiếu nguồn
  và viết kịch bản theo khung. Chọn cụ thể bằng biến LLM_PROVIDER = gemini | claude.
- Không có khoá: chế độ dự phòng, dựng kịch bản theo cùng bố cục từ lời dẫn của bài báo
  (không có phần góc nhìn chuyên gia / đánh giá vì không được tự tạo nhận định).
"""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .fetch import Item, fetch_bodies
from .textclean import clean, first_sentences, sentences

log = logging.getLogger(__name__)

MODEL = os.environ.get("CLAUDE_MODEL") or "claude-opus-5-5"
GEMINI_MODEL = os.environ.get("GEMINI_MODEL") or "gemini-flash-latest"
LLM_PROVIDER = (os.environ.get("LLM_PROVIDER") or "auto").lower()  # auto | gemini | claude
NUM_VN = int(os.environ.get("NUM_VN", "5"))
NUM_WORLD = int(os.environ.get("NUM_WORLD", "4"))
PODCAST_NAME = os.environ.get("PODCAST_NAME", "Tin tức hằng ngày")
TEMPLATE = (Path(__file__).parent / "khung_kich_ban.md").read_text("utf-8")
TZ = ZoneInfo("Asia/Ho_Chi_Minh")
SECTION_LABEL = {"vn": "Trong nước", "world": "Thế giới"}

# Dấu hiệu tin quốc tế (dùng khi nguồn RSS không ghi rõ chuyên mục)
WORLD_HINTS = re.compile(
    r"\b(Mỹ|Hoa Kỳ|Trung Quốc|Nga|Ukraine|Nhật Bản|Hàn Quốc|Triều Tiên|Ấn Độ|Pháp|Đức|Anh|Israel|Iran|"
    r"Gaza|Hamas|Palestine|Liên hợp quốc|LHQ|EU|châu Âu|NATO|ASEAN|Thái Lan|Campuchia|Lào|Indonesia|"
    r"Philippines|Malaysia|Singapore|Myanmar|Australia|Canada|Brazil|Venezuela|Mexico|Thổ Nhĩ Kỳ|Syria|"
    r"Ả Rập|Trump|Putin|Tập Cận Bình|Zelensky|Nhà Trắng|Điện Kremlin|G7|G20|APEC|WHO|IMF)\b")
VN_HINTS = re.compile(r"\b(Việt Nam|Tổng Bí thư|Thủ tướng Phạm|Chủ tịch nước|Quốc hội|Chính phủ|Bộ Chính trị|"
                      r"Hà Nội|Thành phố Hồ Chí Minh|TP\.? ?HCM|tỉnh|thành phố|Bộ trưởng Bộ)\b")


def fmt_time(ts: float | None) -> str:
    if not ts:
        return ""
    t = datetime.fromtimestamp(ts, TZ)
    return f"{t.hour} giờ {t.minute:02d} ngày {t.day} tháng {t.month}"


def guess_section(it: Item) -> str:
    if it.section:
        return it.section
    text = f"{it.title} {it.summary}"
    return "world" if WORLD_HINTS.search(text) and not VN_HINTS.search(it.title) else "vn"


# ---------------------------------------------------------------- gom nhóm cùng sự kiện

_STOP = set("và của các những là có được cho với tại trong về từ đã đang sẽ này khi theo đến ra lên một hai ba "
            "người năm ngày tháng sau trước nhiều không vào cùng để như do nhưng thì".split())


def _words(title: str) -> set[str]:
    return {w for w in re.findall(r"\w+", title.lower()) if w not in _STOP and len(w) > 1}


def _bigrams(title: str) -> set[str]:
    w = [x for x in re.findall(r"\w+", title.lower())]
    return {f"{a} {b}" for a, b in zip(w, w[1:])}


def same_event(a: Item, b: Item) -> bool:
    wa, wb = _words(a.title), _words(b.title)
    if not wa or not wb:
        return False
    overlap = len(wa & wb) / min(len(wa), len(wb))
    return overlap >= 0.5 or len(_bigrams(a.title) & _bigrams(b.title)) >= 3


def cluster(items: list[Item]) -> list[list[Item]]:
    groups: list[list[Item]] = []
    for it in sorted(items, key=lambda x: -x.weight):
        for g in groups:
            if any(same_event(it, other) for other in g[:4]):
                g.append(it)
                break
        else:
            groups.append([it])
    return groups


def group_score(g: list[Item]) -> float:
    sources = {it.source for it in g}
    return max(it.weight for it in g) * 2 + len(sources) * 1.5 + min(len(g), 6) * 0.2


# ---------------------------------------------------------------- Claude

def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or list(props),
            "additionalProperties": False}


SELECT_SCHEMA = _obj({
    "events": {"type": "array", "items": _obj({
        "section": {"type": "string", "enum": ["vn", "world"]},
        "item_ids": {"type": "array", "items": {"type": "string"}},
        "major": {"type": "boolean"},
        "reason": {"type": "string"},
    })},
})

WRITE_SCHEMA = _obj({
    "title": {"type": "string"},
    "description": {"type": "string"},
    "stories": {"type": "array", "items": _obj({
        "event_index": {"type": "integer"},
        "headline": {"type": "string"},
        "summary": {"type": "string"},
        "category": {"type": "string"},
        "experts": {"type": "array", "items": {"type": "string"}},
    })},
    "script": {"type": "string"},
})

SYSTEM = (
    f"Bạn là biên tập viên kiêm người dẫn bản tin phát thanh tiếng Việt \"{PODCAST_NAME}\". "
    "Bạn làm việc chính xác, trung thực với nguồn tin, đúng chuẩn báo chí Việt Nam. "
    "Tuyệt đối không bịa chi tiết, con số, trích dẫn hay nhận định không có trong tài liệu được cung cấp.\n\n"
    "Bạn luôn viết theo khung kịch bản sau của tòa soạn:\n\n" + TEMPLATE
)


def _call(client, prompt: str, schema: dict, max_tokens: int) -> dict:
    if not hasattr(client, "beta"):  # Gemini
        return _call_gemini(client, prompt, schema, max_tokens)
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=max_tokens,
        system=SYSTEM,
        thinking={"type": "adaptive"},
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": schema}},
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


def _call_gemini(client, prompt: str, schema: dict, max_tokens: int) -> dict:
    from google.genai import types

    cfg = types.GenerateContentConfig(
        system_instruction=SYSTEM,
        response_mime_type="application/json",
        response_json_schema=schema,
        max_output_tokens=max_tokens,
    )
    last = None
    for attempt in range(3):
        resp = client.models.generate_content(model=GEMINI_MODEL, contents=prompt, config=cfg)
        try:
            return json.loads(resp.text)
        except (TypeError, ValueError) as e:  # bị chặn hoặc JSON hỏng: thử lại
            last = e
            reason = resp.candidates[0].finish_reason if resp.candidates else resp.prompt_feedback
            log.warning("Gemini trả về không hợp lệ (lần %d, %s)", attempt + 1, reason)
    raise RuntimeError(f"Gemini không trả về JSON hợp lệ: {last}")


def _make_client():
    """Chọn dịch vụ AI. Trả về (client, tên) hoặc (None, None) nếu không có khoá."""
    has_gemini = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    has_claude = bool(os.environ.get("ANTHROPIC_API_KEY"))
    use = LLM_PROVIDER
    if use == "auto":
        use = "gemini" if has_gemini else "claude" if has_claude else None
    if use == "gemini" and has_gemini:
        from google import genai
        return genai.Client(api_key=os.environ.get("GEMINI_API_KEY") or os.environ["GOOGLE_API_KEY"]), \
            f"Gemini ({GEMINI_MODEL})"
    if use == "claude" and has_claude:
        import anthropic
        return anthropic.Anthropic(), f"Claude ({MODEL})"
    return None, None


def _select(client, items: list[Item], date_str: str) -> list[dict]:
    by_id = {it.id: it for it in items}
    hint = {"vn": "TN", "world": "TG", None: "?"}
    lines = [f"{it.id} | {hint[it.section]} | {it.source} | {fmt_time(it.published) or '-'} | {it.title} | "
             f"{it.summary[:220]}" for it in items]
    prompt = (
        f"Hôm nay là {date_str}. Dưới đây là các tin trong khoảng 24 giờ qua từ các báo Việt Nam "
        "(định dạng: id | chuyên mục gợi ý TN=trong nước, TG=thế giới, ?=chưa rõ | nguồn | giờ đăng | tiêu đề | sapo).\n\n"
        + "\n".join(lines)
        + f"\n\nTheo bước 1–2 của quy trình biên tập, hãy chọn {NUM_VN} sự kiện cho mục \"Tin nóng / chính trị – "
        f"xã hội\" (section=vn) và {NUM_WORLD} sự kiện cho mục \"Chính trị thế giới\" (section=world).\n"
        "- Xếp hạng theo mức độ quan trọng và tác động. Ưu tiên chủ trương, chính sách, hoạt động của lãnh đạo "
        "Đảng, Nhà nước, Quốc hội, Chính phủ; kinh tế vĩ mô; sự việc ảnh hưởng rộng tới người dân; với thế giới: "
        "quan hệ quốc tế, xung đột, bầu cử, quyết sách của các nước lớn và tổ chức quốc tế, nhất là điều tác động tới "
        "khu vực và Việt Nam.\n"
        "- Mỗi sự kiện chỉ chọn MỘT lần; gộp mọi bài cùng nói về sự kiện đó vào item_ids (đối chiếu nhiều nguồn). "
        "Không chọn hai sự kiện gần như trùng nội dung (ví dụ nhiều hoạt động của cùng một lễ kỷ niệm: gộp làm một).\n"
        "- Tránh tin giải trí, giật gân, quảng cáo, tin địa phương nhỏ.\n"
        "- Đánh dấu major=true cho 1–2 tin lớn nhất mỗi mục.\n"
        "- Trả về các sự kiện mục vn trước, rồi mục world, mỗi mục theo thứ tự quan trọng giảm dần."
    )
    data = _call(client, prompt, SELECT_SCHEMA, 16000)
    out = {"vn": [], "world": []}
    for ev in data["events"]:
        group = [by_id[i] for i in ev["item_ids"] if i in by_id]
        if group and ev["section"] in out:
            out[ev["section"]].append({"section": ev["section"], "major": ev["major"], "items": group})
    return out["vn"][:NUM_VN] + out["world"][:NUM_WORLD]


def _write(client, events: list[dict], date_str: str) -> dict:
    blocks = []
    for n, ev in enumerate(events):
        head = (f"### Sự kiện {n} — mục {'Tin nóng / chính trị – xã hội' if ev['section'] == 'vn' else 'Chính trị thế giới'}"
                f" — {'TIN LỚN' if ev['major'] else 'tin vừa'}")
        parts = [head]
        for it in ev["items"][:4]:
            parts.append(f"[Nguồn: {it.spoken} — đăng {fmt_time(it.published) or 'không rõ giờ'}]\n"
                         f"Tiêu đề: {it.title}\n{it.body or it.summary}")
        blocks.append("\n\n".join(parts))
    prompt = (
        f"Hôm nay là {date_str}. Đây là tài liệu các sự kiện đã chọn (đã xếp theo mục và mức độ quan trọng):\n\n"
        + "\n\n".join(blocks)
        + "\n\nHãy viết bản tin theo đúng khung kịch bản của tòa soạn, gồm:\n"
        "1. title: tiêu đề tập (nêu 1–2 tin nổi bật nhất).\n"
        "2. description: mô tả tập 2–3 câu.\n"
        "3. stories: mỗi sự kiện một mục, đúng thứ tự trên (event_index = số thứ tự sự kiện): headline (một câu "
        "nêu thẳng sự kiện), summary (2–4 câu theo mô hình tháp ngược), category (Chính trị, Kinh tế, Xã hội, "
        "Pháp luật, Thế giới…), experts (các nhận định chuyên gia CÓ TRONG tài liệu, dạng \"Tên, chức danh, đơn vị "
        "— nhận định — theo báo …\"; để trống nếu không có).\n"
        f"4. script: toàn văn lời đọc cho MỘT người dẫn, dài 1.500–1.800 chữ (9–10 phút), theo bố cục: "
        f"[MỞ ĐẦU] chào, giới thiệu bản tin \"{PODCAST_NAME}\" {date_str}, điểm 4–5 tin chính → [TIN NÓNG / CHÍNH TRỊ – "
        "XÃ HỘI] → câu chuyển mục → [CHÍNH TRỊ THẾ GIỚI] → [KẾT] tóm tắt, lời hẹn; chỉ nêu lịch sự kiện ngày mai nếu "
        "tài liệu có nhắc tới.\n"
        "   Mỗi tin: lead tháp ngược (ai, cái gì, khi nào, ở đâu, vì sao, như thế nào) → chi tiết (số liệu làm tròn, "
        "trích dẫn ngắn, bối cảnh) → nguồn (\"Theo [tên báo], [giờ đăng]\"; nếu nhiều báo cùng đưa thì nêu) → góc nhìn "
        "chuyên gia (CHỈ khi tài liệu có, kèm tên, chức danh, đơn vị, tên báo; không có thì bỏ hẳn, không nói "
        "'chưa có chuyên gia') → đánh giá ngắn: điểm cần theo dõi, tác động (với tin thế giới: tác động tới khu vực "
        "và Việt Nam), chỉ dựa trên dữ kiện trong tài liệu → câu chuyển tin đa dạng, tự nhiên. Tin lớn 90–120 giây "
        "(khoảng 230–300 chữ), tin vừa khoảng 60 giây (khoảng 150 chữ).\n"
        "   Phân biệt rõ sự kiện với nhận định. Kiểm tra số liệu, tên riêng, chức danh khớp với tài liệu.\n"
        "   Viết để NGHE: câu ngắn 15–20 từ, thể chủ động, không ký hiệu, không gạch đầu dòng, không markdown, "
        "không ghi các nhãn như [MỞ ĐẦU], Lead, Tiêu đề; không đọc chú thích ảnh hay nhãn [Ảnh]/[Video]; "
        "viết đầy đủ từ viết tắt (Thành phố Hồ Chí Minh, Ủy ban nhân dân, phần trăm, tỷ đồng); viết ngày tháng dạng "
        "'ngày 19 tháng 12'. Mỗi tin một đoạn, các đoạn cách nhau một dòng trống."
    )
    return _call(client, prompt, WRITE_SCHEMA, 32000)


# ---------------------------------------------------------------- dự phòng không dùng LLM

TRANSITIONS = [
    "Tiếp theo chương trình là một thông tin đáng chú ý khác.",
    "Xin chuyển sang một thông tin khác.",
    "Cũng trong ngày, một sự kiện khác được dư luận quan tâm.",
    "Tiếp theo là một tin đáng chú ý.",
]


def _story_text(ev: dict, major: bool) -> tuple[str, str]:
    """Trả về (lời dẫn tin, tóm tắt) từ bài đại diện, theo tháp ngược: tiêu đề → lead → nguồn."""
    main = ev["items"][0]
    sapo = first_sentences(clean(main.summary), 70)
    body_sents = [x for x in sentences(clean(main.body)) if x[:40] not in sapo]
    extra = first_sentences(" ".join(body_sents), 70 if major else 30 if not sapo else 0)
    lead = " ".join(x for x in (sapo, extra) if x) or first_sentences(clean(main.body), 70)
    when = fmt_time(main.published)
    others = []
    for it in ev["items"][1:]:
        if it.spoken not in others and it.spoken != main.spoken:
            others.append(it.spoken)
    src = f"Theo {main.spoken}" + (f", đăng lúc {when}." if when else ".")
    if others:
        src += f" Thông tin này cũng được {', '.join(others[:2])} đưa tin."
    headline = main.title.rstrip(".") + "."
    return f"{headline} {lead} {src}".strip(), lead


def _fallback(items: list[Item], date_str: str) -> dict:
    for it in items:
        it.section = guess_section(it)
    events = []
    for section, n in (("vn", NUM_VN), ("world", NUM_WORLD)):
        groups = cluster([it for it in items if it.section == section])
        groups.sort(key=group_score, reverse=True)
        for i, g in enumerate(groups[:n]):
            g.sort(key=lambda x: -x.weight)
            events.append({"section": section, "major": i < 2, "items": g})
    fetch_bodies([ev["items"][0] for ev in events])

    stories, vn_paras, world_paras = [], [], []
    for ev in events:
        paras = vn_paras if ev["section"] == "vn" else world_paras
        text, summary = _story_text(ev, ev["major"])
        if paras:
            text = TRANSITIONS[len(paras) % len(TRANSITIONS)] + " " + text
        paras.append(text)
        stories.append({"headline": ev["items"][0].title, "summary": summary,
                        "category": SECTION_LABEL[ev["section"]], "section": ev["section"], "experts": [],
                        "sources": _sources(ev["items"])})
    highlights = "; ".join(s["headline"].rstrip(".") for s in stories[:2] + stories[NUM_VN:NUM_VN + 2])
    parts = [f"Xin chào quý vị, đây là bản tin {PODCAST_NAME}, {date_str}. Hôm nay có các tin đáng chú ý: {highlights}."]
    if vn_paras:
        parts.append("Trước hết là các tin thời sự, chính trị và xã hội trong nước.")
        parts += vn_paras
    if world_paras:
        parts.append("Quý vị vừa theo dõi các tin trong nước. Sau đây là các tin chính trị thế giới.")
        parts += world_paras
    parts.append(f"Đó là những tin chính trong ngày. Cảm ơn quý vị đã theo dõi {PODCAST_NAME}, "
                 "hẹn gặp lại trong bản tin tiếp theo.")
    return {"title": stories[0]["headline"] if stories else f"Bản tin {date_str}",
            "description": "Bản tin tổng hợp tự động các tin trong nước và thế giới.",
            "stories": stories, "script": "\n\n".join(parts)}


def _sources(group: list[Item]) -> list[dict]:
    seen, out = set(), []
    for it in group:
        if it.link not in seen:
            seen.add(it.link)
            out.append({"name": it.source, "url": it.link})
    return out[:4]


def build_episode(items: list[Item], date_str: str) -> dict:
    client, name = _make_client()
    if client is None:
        log.warning("Không có GEMINI_API_KEY / ANTHROPIC_API_KEY: dùng chế độ dự phòng (không có AI viết kịch bản)")
        return _fallback(items, date_str)
    log.info("Biên tập bằng %s", name)
    try:
        return _edit_with_ai(client, items, date_str)
    except Exception:  # noqa: BLE001 - AI lỗi thì vẫn phát bản tin dự phòng
        log.exception("%s lỗi, chuyển sang chế độ dự phòng", name)
        return _fallback(items, date_str)


def _edit_with_ai(client, items: list[Item], date_str: str) -> dict:
    events = _select(client, items, date_str)
    log.info("Đã chọn %d sự kiện", len(events))
    fetch_bodies([it for ev in events for it in ev["items"][:4]])
    ep = _write(client, events, date_str)
    for s in ep["stories"]:
        idx = s.pop("event_index", None)
        ev = events[idx] if isinstance(idx, int) and 0 <= idx < len(events) else None
        s["section"] = ev["section"] if ev else "vn"
        s["sources"] = _sources(ev["items"]) if ev else []
    return ep

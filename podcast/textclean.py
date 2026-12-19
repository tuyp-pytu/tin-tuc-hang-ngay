"""Làm sạch văn bản lấy từ báo và chuẩn hoá để đọc thành tiếng."""
from __future__ import annotations

import re

# Nhãn đa phương tiện: [Ảnh], [Video], [Infographic], [eMagazine]...
_MEDIA_TAG = re.compile(
    r"[\[\(]\s*(ảnh|video|clip|photo|infographics?|inforgraphics?|emagazine|e-magazine|longform|megastory|"
    r"podcast|trực tiếp|live|audio|chùm ảnh|phóng sự ảnh|interactive)\b[^\]\)]{0,60}[\]\)]", re.I)
# Dòng ghi nguồn đầu bài: "(Chinhphu.vn) - ", "TTO - ", "NDO - ", "VOV.VN - ", "Hà Nội (TTXVN) - "
_DATELINE = re.compile(
    r"^\s*(?:[A-ZÀ-ỸĐ][\wÀ-ỹ\. ]{0,25}\s*)?(?:\([^)]{1,30}\)|[A-ZĐ]{2,}[A-Za-z\.]{0,12})\s*[-–—]+\s*")
_PHOTO_CREDIT = re.compile(r"\(\s*(ảnh|nguồn|video|đồ họa|clip)\s*:[^)]{0,80}\)", re.I)
_URL = re.compile(r"https?://\S+|www\.\S+")
_JUNK_LINE = re.compile(r"^\s*(ảnh|video|clip|nguồn|đồ họa|xem thêm|đọc thêm|tin liên quan|bài liên quan|"
                        r"theo dõi|>>|►|\*)\b", re.I)


def clean(text: str, dateline: bool = True) -> str:
    """Bỏ nhãn [Ảnh], dòng ghi nguồn, chú thích ảnh, link... khỏi tiêu đề/sapo/thân bài."""
    if not text:
        return ""
    text = _MEDIA_TAG.sub(" ", text)
    text = _PHOTO_CREDIT.sub(" ", text)
    text = _URL.sub(" ", text)
    text = re.sub(r"\[[^\]]{0,40}\]", " ", text)  # các nhãn [..] ngắn còn sót
    text = re.sub(r"\s+", " ", text).strip()
    if dateline:  # không áp dụng cho tiêu đề (tránh xoá "EU - ...")
        text = _DATELINE.sub("", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return text.strip(" -–—|")


def is_junk_paragraph(p: str) -> bool:
    return bool(_JUNK_LINE.match(p)) or len(p) < 40


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?…])\s+(?=[A-ZÀ-ỸĐ\"“])", text.strip())
    return [s.strip() for s in parts if s.strip()]


def first_sentences(text: str, max_words: int) -> str:
    """Lấy các câu đầu (không cắt giữa câu) cho tới khoảng max_words từ."""
    out, n = [], 0
    for s in sentences(text):
        w = len(s.split())
        if out and n + w > max_words:
            break
        out.append(s)
        n += w
    return " ".join(out)


# ------------------------------------------------------------------ chuẩn hoá để đọc

_ABBR = [
    (r"\bTP\.?\s*HCM\b|\bTP\.?\s*Hồ Chí Minh\b|\bTPHCM\b", "Thành phố Hồ Chí Minh"),
    (r"\bTP\.\s*", "thành phố "),
    (r"\bTP\s+(?=[A-ZÀ-ỸĐ])", "thành phố "),
    (r"\bUBND\b", "Ủy ban nhân dân"),
    (r"\bHĐND\b", "Hội đồng nhân dân"),
    (r"\bTW\b", "Trung ương"),
    (r"\bTƯ\b", "Trung ương"),
    (r"\bLHQ\b", "Liên hợp quốc"),
    (r"\bGS\.\s*", "Giáo sư "),
    (r"\bPGS\.\s*", "Phó Giáo sư "),
    (r"\bTS\.\s*", "Tiến sĩ "),
    (r"\bThS\.\s*", "Thạc sĩ "),
    (r"\bkm2\b", "ki lô mét vuông"),
    (r"\bkm/h\b", "ki lô mét một giờ"),
    (r"(\d)\s*%", r"\1 phần trăm"),
    (r"(\d)\s*USD\b", r"\1 đô la Mỹ"),
]


def for_speech(text: str) -> str:
    """Chuẩn hoá kịch bản trước khi đưa vào máy đọc."""
    text = clean_markup(text)
    text = re.sub(r"(?P<pre>ngày\s+)?\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", _date_wrap, text)
    for pat, rep in _ABBR:
        text = re.sub(pat, rep, text)
    text = re.sub(r"(\d{1,2})h(\d{2})\b", r"\1 giờ \2", text)
    text = re.sub(r"(\d{1,2})h\b", r"\1 giờ", text)
    return text


def _date_wrap(m: re.Match) -> str:
    pre, d, mo, y = m.group("pre"), int(m.group(2)), int(m.group(3)), m.group(4)
    if not (1 <= d <= 31 and 1 <= mo <= 12):
        return m.group(0)
    return f"{pre or 'ngày '}{d} tháng {mo}" + (f" năm {y}" if y else "")


def clean_markup(text: str) -> str:
    """Bỏ ký hiệu markdown/nhãn có thể lọt vào kịch bản."""
    text = _MEDIA_TAG.sub(" ", text)
    text = _URL.sub(" ", text)
    text = re.sub(r"\[[^\]]{0,40}\]", " ", text)
    text = re.sub(r"[*#_`>|•]+", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()

"""Kết nối Google Gemini: tạo client và tự chọn model đang có (tên model của Google thay đổi theo thời gian)."""
from __future__ import annotations

import functools
import logging
import os
import re

log = logging.getLogger(__name__)


def api_key() -> str | None:
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or None


@functools.cache
def client():
    from google import genai
    # v1beta có đủ tính năng (JSON schema, đọc giọng nói) và các tên model "-latest"
    return genai.Client(api_key=api_key(), http_options={"api_version": "v1beta"})


@functools.cache
def _available() -> tuple[str, ...]:
    try:
        names = []
        for m in client().models.list():
            actions = m.supported_actions or []
            if not actions or "generateContent" in actions:
                names.append(m.name.removeprefix("models/"))
        return tuple(names)
    except Exception as e:  # noqa: BLE001
        log.warning("Không lấy được danh sách model Gemini: %s", e)
        return ()


def _version(name: str) -> float:
    m = re.search(r"gemini-(\d+(?:\.\d+)?)", name)
    return float(m.group(1)) if m else 0.0


def _pick(wanted: str | None, prefer: list[str], match, default: str) -> str:
    names = _available()
    if wanted and (not names or wanted in names):
        return wanted
    if wanted:
        log.warning("Model Gemini %s không có, tự chọn model khác", wanted)
    for p in prefer:
        if p in names:
            return p
    cands = sorted((n for n in names if match(n)), key=lambda n: (_version(n), "preview" not in n), reverse=True)
    if cands:
        return cands[0]
    return default


def text_model() -> str:
    skip = re.compile(r"(tts|image|live|audio|embed|vision|lite|thinking|exp|learnlm|gemma)", re.I)
    return _pick(os.environ.get("GEMINI_MODEL") or None,
                 ["gemini-flash-latest"],
                 lambda n: n.startswith("gemini-") and "flash" in n and not skip.search(n),
                 "gemini-2.5-flash")


def tts_model() -> str:
    return _pick(os.environ.get("GEMINI_TTS_MODEL") or None, [],
                 lambda n: "tts" in n and "flash" in n,
                 "gemini-2.5-flash-preview-tts")

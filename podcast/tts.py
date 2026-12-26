"""Đọc kịch bản thành giọng nói (MP3).

Dịch vụ chọn bằng biến TTS_PROVIDER (mặc định: edge - miễn phí, không cần khoá).
Nếu lỗi, lần lượt thử: Edge → Gemini TTS (nếu có GEMINI_API_KEY) → Google Translate TTS.
Muốn thêm dịch vụ mới (Google Cloud TTS, FPT.AI, Viettel AI...): viết hàm
`_synthesize_<tên>(script, out)` rồi đăng ký vào PROVIDERS ở cuối file.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import requests

log = logging.getLogger(__name__)

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}"
VOICE_ID = os.environ.get("ELEVENLABS_VOICE_ID") or "JBFqnCBsd6RMkjVDRZzb"
MODEL_ID = os.environ.get("ELEVENLABS_MODEL_ID") or "eleven_v3"
CHUNK_CHARS = 2500  # eleven_v3 giới hạn 5000 ký tự/lần; chia nhỏ cho an toàn


def split_text(text: str, limit: int = CHUNK_CHARS) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        pieces = [p] if len(p) <= limit else re.split(r"(?<=[.!?…])\s+", p)
        for piece in pieces:
            if len(cur) + len(piece) + 2 > limit and cur:
                chunks.append(cur)
                cur = ""
            cur = f"{cur}\n\n{piece}" if cur else piece
    if cur:
        chunks.append(cur)
    return chunks


def _tts(text: str, prev: str, nxt: str) -> bytes:
    body = {"text": text, "model_id": MODEL_ID, "language_code": "vi"}
    if MODEL_ID != "eleven_v3":  # v3 không hỗ trợ previous_text/next_text
        body.update(previous_text=prev[-500:], next_text=nxt[:500])
    headers = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Accept": "audio/mpeg"}
    for attempt in range(4):
        r = requests.post(API.format(voice=VOICE_ID), params={"output_format": "mp3_44100_128"},
                          json=body, headers=headers, timeout=300)
        if r.status_code == 200:
            return r.content
        log.warning("ElevenLabs HTTP %s: %s", r.status_code, r.text[:300])
        if r.status_code in (401, 403):
            raise RuntimeError(
                "Khoá ElevenLabs bị từ chối. Mở https://elevenlabs.io/app/settings/api-keys, bật quyền "
                "'Text to Speech' cho khoá (hoặc tạo khoá mới), rồi cập nhật secret ELEVENLABS_API_KEY.")
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(10 * (attempt + 1))
            continue
        break
    r.raise_for_status()
    raise RuntimeError("ElevenLabs thất bại sau nhiều lần thử")


PROVIDER = (os.environ.get("TTS_PROVIDER") or "edge").lower()
EDGE_VOICE = os.environ.get("EDGE_VOICE") or "vi-VN-HoaiMyNeural"  # hoặc vi-VN-NamMinhNeural (giọng nam)
EDGE_RATE = os.environ.get("EDGE_RATE") or "+0%"
GEMINI_VOICE = os.environ.get("GEMINI_VOICE") or "Kore"


def synthesize(script: str, out: Path) -> str:
    """Đọc kịch bản. Thử dịch vụ đã chọn trước, lỗi thì lần lượt thử các dịch vụ còn lại.

    Trả về tên dịch vụ đã dùng.
    """
    if PROVIDER not in PROVIDERS:
        raise ValueError(f"TTS_PROVIDER không hợp lệ: {PROVIDER}. Chọn một trong: {', '.join(PROVIDERS)}")
    order = [PROVIDER] + [p for p in FALLBACK_ORDER if p != PROVIDER]
    errors = []
    for key in order:
        name, fn, ready = PROVIDERS[key]
        if not ready():
            continue
        try:
            fn(script, out)
            log.info("Đã đọc xong bằng %s", name)
            return name
        except Exception as e:  # noqa: BLE001
            log.error("%s lỗi: %s", name, e)
            errors.append(f"{name}: {e}")
    raise RuntimeError("Không dịch vụ giọng đọc nào dùng được:\n" + "\n".join(errors))


def _concat(parts: list[Path], out: Path, reencode: bool = False) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    if not shutil.which("ffmpeg"):
        out.write_bytes(b"".join(p.read_bytes() for p in parts))
        return
    lst = parts[0].parent / "list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    codec = ["-c:a", "libmp3lame", "-b:a", "96k", "-ac", "1"] if reencode else ["-c", "copy"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    *codec, str(out)], check=True)


def _with_retry(label: str, fn, tries: int = 4, base_wait: int = 15):
    for attempt in range(tries):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            wait = base_wait * (attempt + 1)
            log.warning("%s lỗi lần %d (%s), thử lại sau %d giây", label, attempt + 1, e, wait)
            time.sleep(wait)


# ---------------------------------------------------------------- Microsoft Edge TTS (miễn phí)

def _synthesize_edge(script: str, out: Path) -> None:
    import asyncio
    import edge_tts

    chunks = split_text(script, 1500)
    voices = [EDGE_VOICE] + [v for v in ("vi-VN-HoaiMyNeural", "vi-VN-NamMinhNeural") if v != EDGE_VOICE]
    log.info("Đọc %d ký tự bằng Edge TTS, %d đoạn (giọng %s)", len(script), len(chunks), voices[0])
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, chunk in enumerate(chunks):
            p = Path(tmp) / f"{i:03d}.mp3"
            for voice in voices:  # giọng chính lỗi thì thử giọng còn lại (đổi giọng cả bài cho đồng nhất)
                try:
                    _with_retry(f"Edge TTS đoạn {i + 1}",
                                lambda: asyncio.run(edge_tts.Communicate(chunk, voice, rate=EDGE_RATE).save(str(p))),
                                tries=3)
                    break
                except Exception:  # noqa: BLE001
                    if voice == voices[-1]:
                        raise
                    log.warning("Đổi sang giọng %s", voices[1])
                    voices = voices[1:]
            parts.append(p)
            time.sleep(1)
        _concat(parts, out)


# ---------------------------------------------------------------- Google Gemini TTS (dùng khoá Gemini)

def _synthesize_gemini(script: str, out: Path) -> None:
    from google.genai import types

    from . import gemini

    model = gemini.tts_model()
    chunks = split_text(script, 2500)
    log.info("Đọc %d ký tự bằng Gemini TTS (%s, giọng %s), %d đoạn", len(script), model, GEMINI_VOICE, len(chunks))
    cfg = types.GenerateContentConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=GEMINI_VOICE))),
    )
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, chunk in enumerate(chunks):
            prompt = ("Đọc nguyên văn đoạn sau bằng tiếng Việt, giọng phát thanh viên bản tin, "
                      "trang trọng, rõ ràng, tốc độ vừa phải:\n\n" + chunk)

            def call():
                resp = gemini.client().models.generate_content(model=model, contents=prompt, config=cfg)
                blob = resp.candidates[0].content.parts[0].inline_data
                if not blob or not blob.data:
                    raise RuntimeError("Gemini không trả về âm thanh")
                return blob

            blob = _with_retry(f"Gemini TTS đoạn {i + 1}", call, tries=4, base_wait=30)
            rate = re.search(r"rate=(\d+)", blob.mime_type or "")
            pcm = Path(tmp) / f"{i:03d}.pcm"
            pcm.write_bytes(blob.data)
            p = Path(tmp) / f"{i:03d}.mp3"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar",
                            rate.group(1) if rate else "24000", "-ac", "1", "-i", str(pcm),
                            "-c:a", "libmp3lame", "-b:a", "96k", str(p)], check=True)
            parts.append(p)
        _concat(parts, out, reencode=True)


# ---------------------------------------------------------------- Google Translate TTS (dự phòng cuối)

def _synthesize_gtts(script: str, out: Path) -> None:
    from gtts import gTTS

    chunks = split_text(script, 1500)
    log.info("Đọc %d ký tự bằng Google Translate TTS, %d đoạn", len(script), len(chunks))
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, chunk in enumerate(chunks):
            p = Path(tmp) / f"{i:03d}.mp3"
            _with_retry(f"Google TTS đoạn {i + 1}", lambda: gTTS(chunk, lang="vi").save(str(p)), tries=3)
            parts.append(p)
        _concat(parts, out, reencode=True)


# ---------------------------------------------------------------- ElevenLabs (trả phí, tuỳ chọn)

def _synthesize_elevenlabs(script: str, out: Path) -> None:
    chunks = split_text(script)
    log.info("Đọc %d ký tự trong %d đoạn (giọng %s, model %s)", len(script), len(chunks), VOICE_ID, MODEL_ID)
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, chunk in enumerate(chunks):
            prev = chunks[i - 1] if i else ""
            nxt = chunks[i + 1] if i + 1 < len(chunks) else ""
            p = Path(tmp) / f"{i:03d}.mp3"
            p.write_bytes(_tts(chunk, prev, nxt))
            parts.append(p)
        _concat(parts, out)


def _has_gemini() -> bool:
    from . import gemini
    return bool(gemini.api_key())


# Thêm dịch vụ mới vào đây: "tên": ("Tên hiển thị", hàm, điều kiện dùng được)
PROVIDERS = {
    "edge": ("Microsoft Edge TTS", _synthesize_edge, lambda: True),
    "gemini": ("Google Gemini TTS", _synthesize_gemini, _has_gemini),
    "gtts": ("Google Translate TTS", _synthesize_gtts, lambda: True),
    "elevenlabs": ("ElevenLabs", _synthesize_elevenlabs, lambda: bool(os.environ.get("ELEVENLABS_API_KEY"))),
}
# Thứ tự dự phòng khi dịch vụ chính lỗi
FALLBACK_ORDER = ["edge", "gemini", "gtts"]


def duration_seconds(path: Path) -> int:
    if shutil.which("ffprobe"):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
        try:
            return round(float(r.stdout.strip()))
        except ValueError:
            pass
    return round(path.stat().st_size / 16000)  # 128 kbps ≈ 16 KB/giây

"""Đọc kịch bản thành giọng nói bằng ElevenLabs và ghép thành một file MP3."""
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
                "Khoá ElevenLabs bị từ chối. Vào elevenlabs.io → Developers → API Keys, bật quyền "
                "'Text to Speech' cho khoá (hoặc tạo khoá mới), rồi cập nhật secret ELEVENLABS_API_KEY.")
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(10 * (attempt + 1))
            continue
        break
    r.raise_for_status()
    raise RuntimeError("ElevenLabs thất bại sau nhiều lần thử")


def synthesize(script: str, out: Path) -> None:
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
        out.parent.mkdir(parents=True, exist_ok=True)
        if shutil.which("ffmpeg"):
            lst = Path(tmp) / "list.txt"
            lst.write_text("".join(f"file '{p}'\n" for p in parts))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                            "-i", str(lst), "-c", "copy", str(out)], check=True)
        else:
            out.write_bytes(b"".join(p.read_bytes() for p in parts))


def duration_seconds(path: Path) -> int:
    if shutil.which("ffprobe"):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
        try:
            return round(float(r.stdout.strip()))
        except ValueError:
            pass
    return round(path.stat().st_size / 16000)  # 128 kbps ≈ 16 KB/giây

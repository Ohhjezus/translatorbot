"""
core/transcriber.py — Transcribe video audio to SRT via Groq Whisper API.
Returns: path to generated SRT file.
"""
import asyncio
import os
import subprocess

import httpx

from config import GROQ_API_KEY, GROQ_WHISPER_URL, GROQ_WHISPER_MODEL, SUBS_DIR


async def _extract_audio(video_path: str) -> str:
    audio_path = os.path.join(
        SUBS_DIR,
        os.path.splitext(os.path.basename(video_path))[0] + ".wav",
    )
    process = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
        audio_path,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    await process.communicate()

    if not os.path.exists(audio_path):
        raise FileNotFoundError("Audio extraction failed")
    return audio_path


def _chunk_audio(audio_path: str, max_size_mb: int = 24) -> list[str]:
    if os.path.getsize(audio_path) / (1024 * 1024) <= max_size_mb:
        return [audio_path]

    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", audio_path],
        capture_output=True, text=True,
    )
    total_duration = float(result.stdout.strip())
    base = os.path.splitext(audio_path)[0]
    chunks, start, idx = [], 0, 0

    while start < total_duration:
        chunk_path = f"{base}_chunk{idx}.wav"
        subprocess.run([
            "ffmpeg", "-y", "-i", audio_path,
            "-ss", str(start), "-t", "600",
            "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
            chunk_path,
        ], capture_output=True)
        chunks.append(chunk_path)
        start += 600
        idx += 1

    return chunks


def _seconds_to_srt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def _verbose_json_to_srt(data: dict, offset: float = 0.0) -> str:
    lines = []
    for i, seg in enumerate(data.get("segments", []), start=1):
        start = _seconds_to_srt_time(seg["start"] + offset)
        end = _seconds_to_srt_time(seg["end"] + offset)
        text = seg["text"].strip()
        lines.append(f"{i}\n{start} --> {end}\n{text}")
    return "\n\n".join(lines)


async def _transcribe_chunk(audio_path: str, offset: float = 0.0) -> str:
    async with httpx.AsyncClient(timeout=300) as client:
        with open(audio_path, "rb") as f:
            response = await client.post(
                GROQ_WHISPER_URL,
                headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                files={"file": (os.path.basename(audio_path), f, "audio/wav")},
                data={"model": GROQ_WHISPER_MODEL, "response_format": "verbose_json"},
            )

    if response.status_code != 200:
        raise RuntimeError(f"Groq Whisper error {response.status_code}: {response.text}")
    return _verbose_json_to_srt(response.json(), offset)


async def transcribe(video_path: str) -> str:
    audio_path = await _extract_audio(video_path)
    chunks = _chunk_audio(audio_path)

    srt_parts = [await _transcribe_chunk(chunk, offset=i * 600.0) for i, chunk in enumerate(chunks)]
    full_srt = "\n\n".join(srt_parts)

    srt_path = os.path.join(
        SUBS_DIR,
        os.path.splitext(os.path.basename(video_path))[0] + ".srt",
    )
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(full_srt)

    for chunk in chunks:
        if os.path.exists(chunk):
            os.remove(chunk)
    if os.path.exists(audio_path) and audio_path not in chunks:
        os.remove(audio_path)

    return srt_path

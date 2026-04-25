"""
transcriber.py — Transcribe audio from video using Groq Whisper API.
Returns: path to generated SRT file.
"""
import asyncio
import os
import subprocess

import httpx

from config import GROQ_API_KEY, GROQ_WHISPER_URL, GROQ_WHISPER_MODEL, SUBS_DIR


async def extract_audio(video_path: str) -> str:
    """Extract audio from video as WAV using FFmpeg."""
    audio_path = os.path.join(
        SUBS_DIR,
        os.path.splitext(os.path.basename(video_path))[0] + ".wav"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vn",                    # no video
        "-acodec", "pcm_s16le",   # WAV format
        "-ar", "16000",           # 16kHz sample rate (Whisper optimal)
        "-ac", "1",               # mono
        audio_path
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    await process.communicate()

    if not os.path.exists(audio_path):
        raise FileNotFoundError("Audio extraction failed")

    return audio_path


def chunk_audio_if_needed(audio_path: str, max_size_mb: int = 24) -> list[str]:
    """
    Groq Whisper has a 25MB limit per request.
    Split audio into chunks if needed.
    Returns list of audio chunk paths.
    """
    file_size = os.path.getsize(audio_path) / (1024 * 1024)

    if file_size <= max_size_mb:
        return [audio_path]

    # Split into chunks using ffmpeg
    chunk_duration = 600  # 10 minutes per chunk
    base = os.path.splitext(audio_path)[0]
    chunks = []

    # Get total duration
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", audio_path],
        capture_output=True, text=True
    )
    total_duration = float(result.stdout.strip())

    start = 0
    idx = 0
    while start < total_duration:
        chunk_path = f"{base}_chunk{idx}.wav"
        subprocess.run([
            "ffmpeg", "-y",
            "-i", audio_path,
            "-ss", str(start),
            "-t", str(chunk_duration),
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            chunk_path
        ], capture_output=True)
        chunks.append(chunk_path)
        start += chunk_duration
        idx += 1

    return chunks


async def transcribe_chunk(audio_path: str, offset_seconds: float = 0.0) -> str:
    """Send a single audio chunk to Groq Whisper and get SRT back."""
    async with httpx.AsyncClient(timeout=300) as client:
        with open(audio_path, "rb") as f:
            response = await client.post(
                GROQ_WHISPER_URL,
                headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                files={"file": (os.path.basename(audio_path), f, "audio/wav")},
                data={
                    "model": GROQ_WHISPER_MODEL,
                    "response_format": "srt",
                    "language": "en",  # auto-detect if needed
                }
            )

    if response.status_code != 200:
        raise RuntimeError(f"Groq Whisper error: {response.status_code} - {response.text}")

    return response.text


async def transcribe(video_path: str) -> str:
    """
    Full transcription pipeline:
    1. Extract audio from video
    2. Chunk if too large
    3. Transcribe each chunk via Groq Whisper
    4. Combine into single SRT file
    Returns: path to SRT file
    """
    # Extract audio
    audio_path = await extract_audio(video_path)

    # Chunk if needed
    chunks = chunk_audio_if_needed(audio_path)

    # Transcribe all chunks
    srt_parts = []
    offset = 0.0

    for chunk in chunks:
        srt_text = await transcribe_chunk(chunk, offset_seconds=offset)
        srt_parts.append(srt_text)

        # Calculate offset for next chunk (10 min = 600s)
        if len(chunks) > 1:
            offset += 600.0

    # Combine SRT parts
    full_srt = "\n\n".join(srt_parts)

    # Save SRT
    srt_path = os.path.join(
        SUBS_DIR,
        os.path.splitext(os.path.basename(video_path))[0] + ".srt"
    )
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(full_srt)

    # Cleanup audio files
    for chunk in chunks:
        if os.path.exists(chunk):
            os.remove(chunk)
    if os.path.exists(audio_path) and audio_path not in chunks:
        os.remove(audio_path)

    return srt_path

"""
downloader.py — Download YouTube videos and extract subtitles using yt-dlp.
Returns: (video_path, srt_path or None)
"""
import asyncio
import glob
import os
import subprocess

from config import DOWNLOAD_DIR


async def download(url: str) -> tuple[str, str | None]:
    """
    Download video from YouTube URL.
    Tries to grab existing subtitles first.
    Returns (video_path, srt_path or None).
    """
    # Unique output template based on video ID
    output_template = os.path.join(DOWNLOAD_DIR, "%(id)s.%(ext)s")

    # Step 1: Try downloading with subtitles
    cmd = [
        "yt-dlp",
        "--write-sub",
        "--write-auto-sub",
        "--sub-lang", "en,my",  # English and Burmese
        "--sub-format", "srt",
        "--convert-subs", "srt",
        "-f", "mp4",  # prefer mp4
        "-o", output_template,
        url
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        raise RuntimeError(f"yt-dlp failed: {stderr.decode()}")

    # Find the downloaded video file
    video_files = glob.glob(os.path.join(DOWNLOAD_DIR, "*.mp4"))
    if not video_files:
        # Try any video format
        video_files = glob.glob(os.path.join(DOWNLOAD_DIR, "*.mkv")) + \
                      glob.glob(os.path.join(DOWNLOAD_DIR, "*.webm"))

    if not video_files:
        raise FileNotFoundError("No video file found after download")

    video_path = max(video_files, key=os.path.getctime)  # most recent

    # Find subtitle file (prefer .en.srt, then any .srt)
    srt_path = None
    srt_files = glob.glob(os.path.join(DOWNLOAD_DIR, "*.srt"))
    if srt_files:
        # Prefer English subs
        en_subs = [f for f in srt_files if ".en." in f]
        srt_path = en_subs[0] if en_subs else srt_files[0]

    return video_path, srt_path

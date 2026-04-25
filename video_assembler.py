"""
video_assembler.py — Burn translated subtitles into video using FFmpeg.
"""
import asyncio
import os
import subprocess

from config import OUTPUT_DIR, BURMESE_FONT


async def burn_subs(video_path: str, srt_path: str) -> str:
    """
    Burn SRT subtitles into video with Burmese font.
    Returns path to output video.
    """
    filename = os.path.splitext(os.path.basename(video_path))[0]
    output_path = os.path.join(OUTPUT_DIR, f"{filename}_burmese.mp4")

    # Escape special characters in paths for FFmpeg filter
    srt_escaped = srt_path.replace("'", "'\\''").replace(":", "\\:")

    # Check if Burmese font exists, fallback to default
    font_option = ""
    if os.path.exists(BURMESE_FONT):
        font_escaped = BURMESE_FONT.replace("'", "'\\''").replace(":", "\\:")
        font_option = f":force_style='FontName=Noto Sans Myanmar UI,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2'"
    else:
        # Fallback: use default font with styling
        font_option = f":force_style='FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2'"

    # FFmpeg command to burn subtitles
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vf", f"subtitles='{srt_escaped}'{font_option}",
        "-c:v", "libx264",
        "-crf", "23",           # good quality/size balance
        "-preset", "medium",     # encoding speed
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",  # web-optimized
        output_path
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        error_msg = stderr.decode()
        raise RuntimeError(f"FFmpeg failed: {error_msg[-500:]}")  # last 500 chars

    if not os.path.exists(output_path):
        raise FileNotFoundError("Output video not created")

    return output_path


async def get_video_duration(video_path: str) -> float:
    """Get video duration in seconds."""
    result = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    stdout, _ = await result.communicate()
    return float(stdout.decode().strip())

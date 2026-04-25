"""
delivery.py — Deliver final video back to user in Telegram chat.
If video > 50MB, compress it with FFmpeg to fit Telegram's limit.
"""
import asyncio
import logging
import os
import subprocess

from config import MAX_TELEGRAM_FILE_SIZE

logger = logging.getLogger(__name__)


async def compress_video(video_path: str, target_size_mb: int = 48) -> str:
    """
    Compress video to fit within Telegram's 50MB limit.
    Calculates target bitrate based on duration.
    """
    output_path = video_path.replace(".mp4", "_compressed.mp4")

    # Get video duration
    result = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    stdout, _ = await result.communicate()
    duration = float(stdout.decode().strip())

    # Calculate target bitrate (kbps)
    # target_size_mb * 8192 / duration = total bitrate, minus 128k for audio
    target_bitrate = max(200, int((target_size_mb * 8192) / duration - 128))

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-c:v", "libx264",
        "-b:v", f"{target_bitrate}k",
        "-maxrate", f"{int(target_bitrate * 1.5)}k",
        "-bufsize", f"{target_bitrate * 2}k",
        "-preset", "fast",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        output_path
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    await process.communicate()

    return output_path if os.path.exists(output_path) else video_path


async def send(context, chat_id: int, video_path: str) -> None:
    """
    Send the final video directly to user in Telegram chat.
    Auto-compresses if > 50MB.
    """
    file_size = os.path.getsize(video_path)
    send_path = video_path

    # Compress if too large
    if file_size >= MAX_TELEGRAM_FILE_SIZE:
        logger.info(f"Compressing ({file_size / 1024 / 1024:.1f}MB)...")
        send_path = await compress_video(video_path)
        new_size = os.path.getsize(send_path)
        logger.info(f"Compressed: {file_size / 1024 / 1024:.1f}MB → {new_size / 1024 / 1024:.1f}MB")

        if new_size >= MAX_TELEGRAM_FILE_SIZE:
            await context.bot.send_message(
                chat_id=chat_id,
                text="⚠️ Video ဖိုင်ကြီးလွန်းပြီး compress လုပ်လို့မရပါ။\nပိုတိုတဲ့ video နဲ့ ပြန်ကြိုးစားပါ။",
            )
            return

    # Send directly in Telegram
    logger.info(f"Sending video ({os.path.getsize(send_path) / 1024 / 1024:.1f}MB)")
    with open(send_path, "rb") as video_file:
        await context.bot.send_video(
            chat_id=chat_id,
            video=video_file,
            caption="✅ ဘာသာပြန်ပြီးပါပြီ! (Translation complete!)",
            supports_streaming=True,
        )

    # Clean up compressed file
    if send_path != video_path and os.path.exists(send_path):
        os.remove(send_path)


async def cleanup(*paths: str) -> None:
    """Remove temporary files."""
    for path in paths:
        if path and os.path.exists(path):
            try:
                os.remove(path)
                logger.debug(f"Cleaned up: {path}")
            except OSError:
                pass

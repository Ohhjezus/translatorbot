"""
core/downloader.py — Download videos from any URL via yt-dlp (1000+ sites).
Returns: (video_path, srt_path | None)
"""
import asyncio
import glob
import os
import subprocess

from config import DOWNLOAD_DIR


async def download(url: str) -> tuple[str, str | None]:
    output_template = os.path.join(DOWNLOAD_DIR, "%(id)s.%(ext)s")

    cmd = [
        "yt-dlp",
        "--write-sub", "--write-auto-sub",
        "--sub-lang", "zh,zh-Hans,zh-Hant,en,my",
        "--sub-format", "srt/best",
        "--convert-subs", "srt",
        "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "--merge-output-format", "mp4",
        "--no-playlist",
        "-o", output_template,
        url,
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        err = stderr.decode()
        if "Unsupported URL" in err:
            raise RuntimeError(
                "❌ ဒီ URL ကို download မရပါ။\n\n"
                "✅ Support လုပ်သည်:\n"
                "• YouTube, TikTok, Facebook, Instagram\n"
                "• Twitter/X, Bilibili, Vimeo\n\n"
                "❌ Support မလုပ်သည်:\n"
                "• 小红书 (Xiaohongshu/RedNote)\n"
                "• Login လိုသော private videos\n\n"
                "📲 Video ကို phone မှာ save ပြီး တိုက်ရိုက် upload လုပ်ပါ။"
            )
        raise RuntimeError(f"yt-dlp failed:\n{err[-500:]}")

    # Find the newest video file downloaded
    patterns = [
        os.path.join(DOWNLOAD_DIR, "*.mp4"),
        os.path.join(DOWNLOAD_DIR, "*.mkv"),
        os.path.join(DOWNLOAD_DIR, "*.webm"),
    ]
    video_files = []
    for p in patterns:
        video_files.extend(glob.glob(p))

    if not video_files:
        raise FileNotFoundError("No video file found after download")

    video_path = max(video_files, key=os.path.getctime)

    # Find matching SRT: prefer Chinese subs, then English
    srt_files = glob.glob(os.path.join(DOWNLOAD_DIR, "*.srt"))
    srt_path = None
    if srt_files:
        zh_subs = [f for f in srt_files if any(x in f for x in [".zh", ".chi", ".cmn"])]
        en_subs = [f for f in srt_files if ".en." in f]
        srt_path = (zh_subs or en_subs or srt_files)[0]

    return video_path, srt_path

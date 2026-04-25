"""
input_handler.py — Detect input type and route accordingly.
"""
import re


def is_youtube_url(text: str) -> bool:
    """Check if the text is a YouTube URL."""
    patterns = [
        r'(https?://)?(www\.)?youtube\.com/watch\?v=[\w-]+',
        r'(https?://)?(www\.)?youtu\.be/[\w-]+',
        r'(https?://)?(www\.)?youtube\.com/shorts/[\w-]+',
    ]
    return any(re.match(p, text.strip()) for p in patterns)


def extract_youtube_url(text: str) -> str:
    """Extract and clean the YouTube URL from message text."""
    text = text.strip()
    # Remove any trailing parameters we don't need
    match = re.search(
        r'(https?://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)[\w-]+)',
        text
    )
    return match.group(1) if match else text


def get_input_type(message) -> str:
    """
    Determine input type from a Telegram message.
    Returns: 'youtube', 'video_file', or 'unsupported'
    """
    # Check for YouTube URL in text
    if message.text and is_youtube_url(message.text):
        return "youtube"

    # Check for video file (document or video)
    if message.video:
        return "video_file"

    if message.document:
        mime = message.document.mime_type or ""
        filename = message.document.file_name or ""
        if mime.startswith("video/") or filename.endswith((".mp4", ".mkv", ".avi", ".mov")):
            return "video_file"

    return "unsupported"

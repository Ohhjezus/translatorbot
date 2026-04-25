"""
srt_parser.py — Parse and rebuild SRT subtitle files.
Uses pysrt for reliable SRT handling.
"""
import os
from dataclasses import dataclass

import pysrt


@dataclass
class SubtitleEntry:
    """Single subtitle entry with index, timing, and text."""
    index: int
    start: str      # "00:01:23,456" format
    end: str        # "00:01:25,789" format
    text: str       # original text
    translated: str = ""  # translated text


def parse(srt_path: str) -> list[SubtitleEntry]:
    """
    Parse an SRT file into a list of SubtitleEntry objects.
    """
    subs = pysrt.open(srt_path, encoding="utf-8")

    entries = []
    for sub in subs:
        entries.append(SubtitleEntry(
            index=sub.index,
            start=str(sub.start),
            end=str(sub.end),
            text=sub.text.strip(),
        ))

    return entries


def chunk_entries(entries: list[SubtitleEntry], chunk_size: int = 20) -> list[list[SubtitleEntry]]:
    """Split entries into chunks for batch translation."""
    return [entries[i:i + chunk_size] for i in range(0, len(entries), chunk_size)]


def rebuild(entries: list[SubtitleEntry], output_path: str) -> str:
    """
    Rebuild an SRT file from SubtitleEntry objects using translated text.
    Returns the output path.
    """
    subs = pysrt.SubRipFile()

    for entry in entries:
        text = entry.translated if entry.translated else entry.text
        item = pysrt.SubRipItem(
            index=entry.index,
            start=pysrt.SubRipTime.from_string(entry.start),
            end=pysrt.SubRipTime.from_string(entry.end),
            text=text
        )
        subs.append(item)

    subs.save(output_path, encoding="utf-8")
    return output_path


def entries_to_text_block(entries: list[SubtitleEntry]) -> str:
    """
    Convert entries to a numbered text block for LLM translation.
    Format: "1|Original text here"
    """
    lines = []
    for entry in entries:
        # Replace newlines within subtitle text with spaces
        clean_text = entry.text.replace("\n", " ").strip()
        lines.append(f"{entry.index}|{clean_text}")
    return "\n".join(lines)


def apply_translations(entries: list[SubtitleEntry], translated_block: str) -> list[SubtitleEntry]:
    """
    Apply translated text block back to entries.
    Expected format: "1|ဘာသာပြန်ထားသော စာသား"
    """
    translation_map = {}
    for line in translated_block.strip().split("\n"):
        line = line.strip()
        if "|" in line:
            parts = line.split("|", 1)
            try:
                idx = int(parts[0].strip())
                text = parts[1].strip()
                translation_map[idx] = text
            except (ValueError, IndexError):
                continue

    for entry in entries:
        if entry.index in translation_map:
            entry.translated = translation_map[entry.index]
        else:
            # Fallback: keep original if translation missing
            entry.translated = entry.text

    return entries

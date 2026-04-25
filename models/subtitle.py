"""
models/subtitle.py — SubtitleEntry data model + SRT parse/rebuild/chunk utilities.
"""
from dataclasses import dataclass

import pysrt


@dataclass
class SubtitleEntry:
    index: int
    start: str
    end: str
    text: str
    english: str = ""    # intermediate Chinese → English
    translated: str = "" # final English → Burmese


def parse(srt_path: str) -> list[SubtitleEntry]:
    subs = pysrt.open(srt_path, encoding="utf-8")
    return [
        SubtitleEntry(
            index=sub.index,
            start=str(sub.start),
            end=str(sub.end),
            text=sub.text.strip(),
        )
        for sub in subs
    ]


def rebuild(entries: list[SubtitleEntry], output_path: str, use_english: bool = False) -> str:
    subs = pysrt.SubRipFile()
    for entry in entries:
        if use_english:
            text = entry.english if entry.english else entry.text
        else:
            text = entry.translated if entry.translated else entry.text
        subs.append(pysrt.SubRipItem(
            index=entry.index,
            start=pysrt.SubRipTime.from_string(entry.start),
            end=pysrt.SubRipTime.from_string(entry.end),
            text=text,
        ))
    subs.save(output_path, encoding="utf-8")
    return output_path


def chunk(entries: list[SubtitleEntry], size: int = 20) -> list[list[SubtitleEntry]]:
    return [entries[i:i + size] for i in range(0, len(entries), size)]


def to_text_block(entries: list[SubtitleEntry]) -> str:
    return "\n".join(
        f"{e.index}|{e.text.replace(chr(10), ' ').strip()}"
        for e in entries
    )


def to_english_block(entries: list[SubtitleEntry]) -> str:
    """Build text block from the intermediate English translation (for EN→MM pass)."""
    return "\n".join(
        f"{e.index}|{e.english.replace(chr(10), ' ').strip()}"
        for e in entries
    )


def to_bilingual_block(entries: list[SubtitleEntry]) -> str:
    """Build bilingual block NUMBER|CN >> EN for Burmese translation pass.
    Uses ' >> ' separator (not '|') to avoid confusing the output format parser."""
    return "\n".join(
        f"{e.index}|{e.text.replace(chr(10), ' ').strip()} >> {e.english.replace(chr(10), ' ').strip()}"
        for e in entries
    )


def _parse_translation_map(block: str) -> dict[int, str]:
    translation_map: dict[int, str] = {}
    for line in block.strip().split("\n"):
        line = line.strip()
        if "|" in line:
            parts = line.split("|", 1)
            try:
                translation_map[int(parts[0].strip())] = parts[1].strip()
            except (ValueError, IndexError):
                continue
    return translation_map


def apply_translations(entries: list[SubtitleEntry], block: str) -> list[SubtitleEntry]:
    translation_map = _parse_translation_map(block)
    for entry in entries:
        entry.translated = translation_map.get(entry.index, entry.text)
    return entries


def apply_english_translations(entries: list[SubtitleEntry], block: str) -> list[SubtitleEntry]:
    """Store translations into entry.english (for CN→EN intermediate pass)."""
    translation_map = _parse_translation_map(block)
    for entry in entries:
        entry.english = translation_map.get(entry.index, entry.text)
    return entries

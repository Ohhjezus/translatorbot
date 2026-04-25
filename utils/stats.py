"""
utils/stats.py — Persistent usage tracking (JSON file).
"""
import json
import os
from datetime import datetime

_STATS_FILE = "./data/stats.json"


def _load() -> dict:
    os.makedirs("./data", exist_ok=True)
    if not os.path.exists(_STATS_FILE):
        return {"users": {}, "totals": {"videos": 0, "translations": 0, "trims": 0, "compressions": 0, "audio_extracts": 0}}
    with open(_STATS_FILE, encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict) -> None:
    os.makedirs("./data", exist_ok=True)
    with open(_STATS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def track_user(user_id: int, username: str | None, action: str) -> None:
    data = _load()
    uid = str(user_id)
    if uid not in data["users"]:
        data["users"][uid] = {"username": username, "first_seen": datetime.now().isoformat(), "actions": 0}
    data["users"][uid]["username"] = username
    data["users"][uid]["last_seen"] = datetime.now().isoformat()
    data["users"][uid]["actions"] = data["users"][uid].get("actions", 0) + 1

    if action in data["totals"]:
        data["totals"][action] += 1
    _save(data)


def get_stats() -> dict:
    return _load()


def get_all_user_ids() -> list[int]:
    data = _load()
    return [int(uid) for uid in data["users"]]

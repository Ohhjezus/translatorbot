"""
handlers/admin.py — Admin-only commands: /stats, /users, /broadcast, /myid
"""
import logging

from telegram import Update
from telegram.ext import ContextTypes

from config import ADMIN_ID
from utils.stats import get_stats, get_all_user_ids

logger = logging.getLogger(__name__)


def _is_admin(update: Update) -> bool:
    return update.effective_user.id == ADMIN_ID


async def cmd_myid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    name = update.effective_user.username or update.effective_user.first_name
    await update.message.reply_text(f"👤 Your Telegram ID: `{uid}`\n🏷 Name: {name}", parse_mode="Markdown")


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update):
        await update.message.reply_text("❌ Admin only.")
        return

    data = get_stats()
    totals = data["totals"]
    user_count = len(data["users"])

    lines = [
        "📊 *Bot Statistics*\n",
        f"👥 Total users: {user_count}",
        f"🎬 Videos processed: {totals.get('videos', 0)}",
        f"🌐 Translations done: {totals.get('translations', 0)}",
        f"✂️ Trims done: {totals.get('trims', 0)}",
        f"📦 Compressions done: {totals.get('compressions', 0)}",
        f"🎵 Audio extracts done: {totals.get('audio_extracts', 0)}",
    ]
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_users(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update):
        await update.message.reply_text("❌ Admin only.")
        return

    data = get_stats()
    users = data["users"]
    if not users:
        await update.message.reply_text("No users yet.")
        return

    lines = ["👥 *Recent Users*\n"]
    for uid, info in list(users.items())[-20:]:
        name = info.get("username") or "unknown"
        actions = info.get("actions", 0)
        last = info.get("last_seen", "")[:10]
        lines.append(f"• `{uid}` @{name} — {actions} actions, last: {last}")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update):
        await update.message.reply_text("❌ Admin only.")
        return

    if not context.args:
        await update.message.reply_text("Usage: /broadcast <message>")
        return

    msg = " ".join(context.args)
    user_ids = get_all_user_ids()
    sent = 0
    failed = 0

    status = await update.message.reply_text(f"📢 Broadcasting to {len(user_ids)} users...")

    for uid in user_ids:
        try:
            await context.bot.send_message(chat_id=uid, text=f"📢 {msg}")
            sent += 1
        except Exception:
            failed += 1

    await status.edit_text(f"✅ Broadcast done!\n✓ Sent: {sent}\n✗ Failed: {failed}")

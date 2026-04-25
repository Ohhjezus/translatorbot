"""
bot.py — Entry point. Registers handlers and starts polling.
"""
import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters

from config import TELEGRAM_BOT_TOKEN, LOCAL_API_URL, LOCAL_API_BASE
from handlers.commands import start, help_cmd
from handlers.pipeline import process_message, handle_language_choice, handle_action_choice
from handlers.video_tools import cmd_info, cmd_trim, cmd_compress, cmd_audio
from handlers.admin import cmd_stats, cmd_users, cmd_broadcast, cmd_myid

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)


def main() -> None:
    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .local_mode(True)
        .base_url(LOCAL_API_URL)
        .base_file_url(f"{LOCAL_API_BASE}/file/bot")
        .build()
    )

    # Core
    app.add_handler(CommandHandler("start",     start))
    app.add_handler(CommandHandler("help",      help_cmd))
    app.add_handler(CallbackQueryHandler(handle_language_choice, pattern="^lang_"))
    app.add_handler(CallbackQueryHandler(handle_action_choice,   pattern="^action_"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, process_message))
    app.add_handler(MessageHandler(filters.VIDEO | filters.Document.ALL, process_message))

    # Video tools
    app.add_handler(CommandHandler("info",      cmd_info))
    app.add_handler(CommandHandler("trim",      cmd_trim))
    app.add_handler(CommandHandler("compress",  cmd_compress))
    app.add_handler(CommandHandler("audio",     cmd_audio))

    # Admin tools
    app.add_handler(CommandHandler("myid",      cmd_myid))
    app.add_handler(CommandHandler("stats",     cmd_stats))
    app.add_handler(CommandHandler("users",     cmd_users))
    app.add_handler(CommandHandler("broadcast", cmd_broadcast))

    logging.getLogger(__name__).info("Bot started!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

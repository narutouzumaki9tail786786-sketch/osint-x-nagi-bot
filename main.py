print("MAIN FILE — FINAL VERSION")

import os
import asyncio
import logging
import sys
from dotenv import load_dotenv

# Load .env file
load_dotenv()


from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    PreCheckoutQueryHandler,
    filters
)
from telegram_aesthetic import AestheticExtBot

# -----------------------------
# Keep Alive (Render/Railway fix)
# -----------------------------
try:
    from keep_alive import keep_alive
except:
    print("ERROR: keep_alive.py missing!")
    sys.exit(1)


# -----------------------------
# IMPORT HANDLERS
# -----------------------------
from handlers import (
    start,
    buttons,
    verify_join,
    process_text,
    process_photo,
    admin_panel,
    handle_admin_input,
    handle_lookup_command,
    error_handler,
    help_command,
    festival_command,
    welcome_new_member,
    reset_credits_command,
    get_file_id,
    precheckout_callback,
    successful_payment_callback,
    give_credits_command,
    premium_command,
    packs_command,
    stop_broadcast_command,
)


# -----------------------------
# Logging
# -----------------------------
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")


def _redact_log_value(value, secret):
    if not secret:
        return value

    if isinstance(value, str):
        return value.replace(secret, "<BOT_TOKEN>")

    if isinstance(value, tuple):
        return tuple(_redact_log_value(item, secret) for item in value)

    if isinstance(value, dict):
        return {key: _redact_log_value(item, secret) for key, item in value.items()}

    text = str(value)
    if secret in text:
        return text.replace(secret, "<BOT_TOKEN>")

    return value


class SecretRedactionFilter(logging.Filter):
    def filter(self, record):
        record.msg = _redact_log_value(record.msg, BOT_TOKEN)
        if record.args:
            record.args = _redact_log_value(record.args, BOT_TOKEN)
        return True


for handler in logging.getLogger().handlers:
    handler.addFilter(SecretRedactionFilter())

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


# -----------------------------
# BOT FUNCTION
# -----------------------------
async def run_bot():

    if not BOT_TOKEN:
        logger.error("❌ BOT_TOKEN missing!")
        os._exit(1)

    logger.info("🚀 Initializing bot...")

    app = (
        ApplicationBuilder()
        .bot(AestheticExtBot(token=BOT_TOKEN))
        .concurrent_updates(True)
        .build()
    )

    app.add_error_handler(error_handler)

    # -----------------------------
    # COMMAND HANDLERS
    # -----------------------------
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("festival", festival_command))
    app.add_handler(CommandHandler("resetcredits", reset_credits_command))
    app.add_handler(CommandHandler("give", give_credits_command))
    app.add_handler(CommandHandler("premium", premium_command))
    app.add_handler(CommandHandler("packs", packs_command))
    app.add_handler(CommandHandler("stop", stop_broadcast_command))
    app.add_handler(CommandHandler("STOP", stop_broadcast_command))

    # EXISTING OSINT COMMANDS (HARDCODED)
    osint_commands = [
        "ifsc", "num", "email", "ip", "insta", "github", "pan", 
        "pknum", "ffuid", "ffbanchk", "numname", "pincode", "rc", 
        "gst", "imei", "adhar", "fam", "vnum", "vehicle"
    ]
    for cmd in osint_commands:
        app.add_handler(CommandHandler(cmd, handle_lookup_command))

    # NEW DYNAMIC API COMMANDS (AUTO-REGISTER)
    from database import get_all_apis
    db_apis = get_all_apis()
    for api in db_apis:
        if api['cmd'] not in osint_commands: # Avoid duplicate registration
            app.add_handler(CommandHandler(api['cmd'], handle_lookup_command))

    # -----------------------------
    # CALLBACK HANDLERS
    # -----------------------------
    app.add_handler(CallbackQueryHandler(verify_join, pattern="verify_join"))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(PreCheckoutQueryHandler(precheckout_callback))

    # -----------------------------
    # MESSAGE HANDLERS
    # -----------------------------
    # 1. Admin Input (Private only, must be high priority)
    app.add_handler(MessageHandler(filters.TEXT & filters.ChatType.PRIVATE & ~filters.COMMAND, handle_admin_input), group=-1)
    
    # 2. Image OSINT
    app.add_handler(MessageHandler(filters.PHOTO, process_photo))

    # 3. File ID Discovery (Admin only)
    app.add_handler(MessageHandler(filters.VIDEO | filters.ANIMATION | filters.Document.ALL, get_file_id))

    # 3.5 Telegram Stars payment completion
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_callback))

    # 4. Main Text Lookup
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, process_text))

    # 4. Group Member Greeter
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new_member))


    # -----------------------------
    # START BOT
    # -----------------------------
    try:
        await app.initialize()
        await app.start()

        await app.updater.start_polling()
        logger.info("✅ BOT IS LIVE & POLLING…")

        await asyncio.Future()   # keep running forever

    except Exception as e:
        logger.error(f"❌ BOT ERROR: {e}")

    finally:
        if app.running:
            await app.stop()
        logger.info("Bot stopped.")


# -----------------------------
# ENTRY POINT
# -----------------------------
if __name__ == "__main__":

    keep_alive()

    try:
        asyncio.run(run_bot())
    except Exception as e:
        print(f"FATAL ERROR: {e}")

# HANDLERS.PY — FINAL, CLEAN, RUN-READY
# Features:
# - /start with subscription screen (3 buttons shown; only MAIN+BACKUP verified)
# - Verify join button uses popup (show_alert) and then shows full welcome (photo + main menu)
# - Lookup flow with mode selection, input validation, credits deduction
# - Searching animation: sends video (if available) + searching text
# - Robust API URL builder (supports APIs that use {query} or simple concatenation)
# - Admin helpers (commands: /admin, /addcredits, /removecredits, /userslist) — check MAIN to register in main.py
# - Uses database.py, keyboards.py, utils.py, config.py (as provided earlier)
# - Defensive error handling and logging

print("HANDLERS.PY loaded — final clean version")

import os
import asyncio
import aiohttp
import logging
import re
import io
import time
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton, InputFile, LabeledPrice
from telegram.ext import ContextTypes, ApplicationHandlerStop

from config import (
    MAIN_CHANNEL,
    BACKUP_CHANNEL,
    HUB_CHANNEL,
    PRIVATE_CHANNEL,
    PRIVATE_CHANNEL_INVITE,
    ADMIN_ID,
    BOT_USERNAME,
)
from branding import (
    BOT_DISPLAY_NAME,
    BUY_QR_IMAGE,
    buy_store_html,
    buy_store_rich_markdown,
    stars_store_html,
    stars_store_rich_markdown,
    upi_store_html,
    custom_emoji_html,
    html_escape,
    depleted_credits_text,
    pack_credits_label,
    pack_title,
)
from keyboards import (
    join_channels_kb, main_menu_kb, lookup_options_kb, ask_input_kb,
    quick_back_kb, referral_menu_kb, balance_menu_kb, buy_credits_kb,
    payment_methods_kb, stars_packs_kb, upi_payment_kb,
    admin_main_kb, admin_user_kb, api_status_kb, admin_broadcast_kb, result_actions_kb, admin_settings_kb,
    admin_api_manage_kb, api_edit_kb, depleted_credits_kb, admin_channels_kb
)
from database import (
    create_user, get_user_credits, decrease_credit, add_referral,
    admin_add_credits, get_all_users, get_user_data, is_banned,
    log_search, get_admin_stats, get_config, is_api_disabled, toggle_api, toggle_ban,
    toggle_maintenance, update_ref_reward, get_all_apis, add_api_db, delete_api_db, get_api_by_cmd, update_api_db,
    claim_daily_bonus, gift_credits_to_all, get_all_channels, add_channel_db, delete_channel_db,
    finalize_referral, get_credit_packs, get_credit_pack, apply_paid_credits, log_payment_intent,
    get_cached_private_invite_link, set_cached_private_invite_link
)
from utils import validate_input, format_lookup_result, format_lookup_result_html
from lookup import fetch_api, route_lookup
from pdf_generator import generate_intel_report
from image_osint import get_exif_data, format_exif
from telegram_aesthetic import normalize_outgoing_text
from telegram_rich import send_rich_or_fallback, send_rich_message_draft, convert_emojis_to_custom

logger = logging.getLogger(__name__)

# COOLDOWN TRACKER
user_cooldowns = {} # {id: timestamp}
NO_DEEP_EXTRACTION_LOOKUPS = {"num", "mobile", "numname", "pknum"}
IGNORED_USERNAME_DEEP_TARGETS = {
    "gmail", "google", "yahoo", "outlook", "hotmail", "icloud", "proton",
    "rediffmail", "email", "mail", "telegram", "admin", "support",
}

# AUTO DELETE HELPER
async def delete_after_delay(msg, delay_seconds: int = 60):
    try:
        await asyncio.sleep(delay_seconds)
        await msg.delete()
    except Exception as e:
        logger.warning(f"Failed to auto-delete msg: {e}")

# VALIDATION HELPER FOR CREDITS
def is_valid_response(data):
    """
    Checks if the API response contains actual data.
    Returns False if it's an error, empty, or indicates "no data".
    """
    if not data: return False
    if data == "null": return False

    negative_words = ["no data", "not found", "invalid", "error", "failed", "null"]
    empty_values = [None, False, "false", "False", "", "null", "None", 0]
    
    if isinstance(data, dict):
        for key in ["error", "ERR"]:
            if key in data and data.get(key) not in empty_values:
                return False

        for key in ["msg", "message"]:
            val = data.get(key)
            if val:
                low_val = str(val).lower()
                if any(word in low_val for word in negative_words):
                    return False

        # Check for success/status flags specifically
        success = data.get("success")
        if success is False or str(success).lower() == "false": return False
        
        status = data.get("status")
        if isinstance(status, int) and status >= 400: return False
        if isinstance(status, str):
            low_status = status.lower()
            if low_status in ["false", "error", "failed", "null"]: return False
            if any(word in low_status for word in negative_words): return False
        elif status is False:
            return False

    if isinstance(data, list):
        if not data: return False
        # Recursively check the first element if it's a dict
        if len(data) > 0 and isinstance(data[0], dict):
            return is_valid_response(data[0])

    # Check for common "No Data" strings in raw text or strings
    if isinstance(data, str):
        low_data = data.lower()
        if any(x in low_data for x in ["no data", "not found", "null", "error\":", "status\":\"error", "failed"]):
            return False

    return True

COMMAND_USAGE = {
    "num": "/num 9876543210", "mobile": "/num 9876543210",
    "gst": "/gst 09AAYFP1234A1Z5", "ifsc": "/ifsc SBIN0001234",
    "pincode": "/pincode 110001", "rc": "/rc MH12DE1433", "vehicle": "/rc MH12DE1433", 
    "imei": "/imei 3578XXXXXXXXXXX", "email": "/email user@gmail.com", 
    "ip": "/ip 8.8.8.8", "insta": "/insta your without@ username",
    "github": "/github username", "pknum": "/pknum 3359736848", 
    "pan": "/pan ABCDE1234F", "adhar": "/adhar 123456789012", "aadhaar": "/adhar 123456789012",
    "ffuid": "/ffuid 123456789", "ffbanchk": "/ffbanchk 123456789",
    "numname": "/numname 9876543210", "fam": "/fam official@fam", "vnum": "/vnum MH12DE1433", "adhar2family": "/adhar2family 123456789012",
    "leak": "/leak 9876543210"
}

def check_cooldown(user_id):
    """
    Returns remaining cooldown time (seconds) if user is on cooldown, else 0.
    Cooldown is 5 seconds for non-admins.
    """
    if str(user_id) == str(ADMIN_ID): return 0 # Admin bypass
    
    current_time = time.time()
    last_time = user_cooldowns.get(user_id, 0)
    
    remain = 5 - (current_time - last_time)
    if remain > 0:
        return int(remain) + 1 # Round up
    
    user_cooldowns[user_id] = current_time
    return 0

logger.setLevel(logging.INFO)

# FIX & NORMALIZE CHANNELS
def fix_channel(ch):
    if not ch:
        return None
    ch = str(ch).strip()
    ch = ch.replace("https://t.me/", "").replace("@", "")
    return ch

MAIN_CH = MAIN_CHANNEL
BACK_CH = BACKUP_CHANNEL
HUB_CH = HUB_CHANNEL
PRIVATE_CH = PRIVATE_CHANNEL
PRIVATE_INVITE_CACHE = PRIVATE_CHANNEL_INVITE or None


def required_force_channel_ids():
    channels = []
    for channel in (MAIN_CH, BACK_CH, HUB_CH, PRIVATE_CH):
        if not channel:
            continue
        channel_str = str(channel).strip()
        if channel_str.startswith("-"):
            try:
                channels.append(int(channel_str))
            except ValueError:
                continue
        elif not channel_str.startswith("@"):
            channels.append(f"@{channel_str}")
        else:
            channels.append(channel_str)
    return channels


def _private_channel_id_for_api():
    channel = str(PRIVATE_CH or "").strip()
    if not channel:
        return None
    if channel.startswith("-"):
        try:
            return int(channel)
        except ValueError:
            return None
    return channel if channel.startswith("@") else f"@{channel}"


async def ensure_private_invite_link(bot) -> str | None:
    global PRIVATE_INVITE_CACHE

    if PRIVATE_CHANNEL_INVITE:
        return PRIVATE_CHANNEL_INVITE
    if PRIVATE_INVITE_CACHE:
        return PRIVATE_INVITE_CACHE

    private_chat_id = _private_channel_id_for_api()
    if not private_chat_id:
        return None

    cached = get_cached_private_invite_link(PRIVATE_CH)
    if cached:
        PRIVATE_INVITE_CACHE = cached
        return cached

    try:
        invite = await bot.create_chat_invite_link(
            chat_id=private_chat_id,
            name="OSINT X NAGI access",
            creates_join_request=False,
        )
        PRIVATE_INVITE_CACHE = invite.invite_link
        set_cached_private_invite_link(PRIVATE_CH, PRIVATE_INVITE_CACHE)
        return PRIVATE_INVITE_CACHE
    except Exception as exc:
        logger.warning("Failed to create private channel invite link: %s", exc)

    try:
        chat = await bot.get_chat(private_chat_id)
        invite_link = getattr(chat, "invite_link", None)
        if invite_link:
            PRIVATE_INVITE_CACHE = invite_link
            set_cached_private_invite_link(PRIVATE_CH, PRIVATE_INVITE_CACHE)
            return PRIVATE_INVITE_CACHE
    except Exception as exc:
        logger.warning("Failed to read private channel invite link: %s", exc)

    return None


async def force_join_markup(bot, channels_list=None):
    private_invite_url = await ensure_private_invite_link(bot)
    return join_channels_kb(channels_list, private_invite_url=private_invite_url)

# REAL JOIN CHECK

async def is_joined_all(bot, user_id: int) -> bool:
    try:
        force_channels = required_force_channel_ids()

        # Dynamic Channel Check
        db_channels = get_all_channels()
        for ch in db_channels:
            if ch.get("is_force"):
                channel_str = str(ch.get("channel_id", "")).strip()
                if not channel_str:
                    continue
                if channel_str.startswith("-"):
                    try:
                        cid = int(channel_str)
                    except ValueError:
                        continue
                elif not channel_str.startswith("@"):
                    cid = f"@{channel_str}"
                else:
                    cid = channel_str
                if cid not in force_channels:
                    force_channels.append(cid)

        if not force_channels:
            return True

        for channel in force_channels:
            try:
                member = await bot.get_chat_member(channel, user_id)
                if member.status not in ("member", "administrator", "creator"):
                    return False
            except Exception as e:
                logger.warning(f"Failed to check force channel {channel}: {e}")
                continue

        return True

    except Exception as e:
        logger.warning(f"[JOIN CHECK FAIL] {e}")
        return True
        
def build_api_url(api_template: str, query: str) -> str:
    """
    Build API URL robustly.
    - If api_template contains '{query}', replace it.
    - Else append query intelligently.
    """
    if not api_template:
        return ""
    if "{query}" in api_template:
        return api_template.replace("{query}", query)
    # If API ends with / or ? or =, do not add extra slash
    if api_template.endswith("/") or api_template.endswith("?") or api_template.endswith("="):
        return f"{api_template}{query}"
    # If there is a trailing parameter-like char at end, just concat
    return f"{api_template}{query}"


def extract_deep_targets(data, cmd):
    if str(cmd).lower() in NO_DEEP_EXTRACTION_LOOKUPS:
        return {}

    from utils import SKIP_RESULT_KEYS

    def clean_skipped(val):
        if isinstance(val, dict):
            return {k: clean_skipped(v) for k, v in val.items() if str(k).lower().strip() not in SKIP_RESULT_KEYS}
        elif isinstance(val, list):
            return [clean_skipped(item) for item in val]
        return val

    cleaned_data = clean_skipped(data)
    raw_str = str(cleaned_data)
    extracted = {}

    email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', raw_str)
    if email_match:
        extracted["email"] = email_match.group(0)

    for match in re.finditer(r'(?<![\w.])@([A-Za-z][A-Za-z0-9_]{3,31})(?![\w.]*\.)', raw_str):
        username = match.group(1)
        if username.lower() not in IGNORED_USERNAME_DEEP_TARGETS:
            extracted["user"] = username
            break

    return extracted


def build_lookup_result_messages(user, target, display_name, formatted_content, displayed_credits, consumption_note, result_html=None):
    fallback = (
        f"📜 **{BOT_DISPLAY_NAME} — INTEL REPORT**\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 **TARGET:** `{target}`\n"
        f"📂 **REPORT:** `{display_name.upper()}`\n\n"
        f"{formatted_content}\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🕵️ **AGENT:** {user.first_name}\n"
        f"🏮 **CREDITS:** `{displayed_credits} Units Remaining`{consumption_note}"
    )
    if not result_html:
        result_html, _ = normalize_outgoing_text(formatted_content, "Markdown")
    
    result_html = convert_emojis_to_custom(result_html)
    note_html = ""
    if consumption_note:
        note_html = (
            f"<blockquote>{custom_emoji_html('lantern')} No credits were consumed because "
            "the source did not return valid data.</blockquote>"
        )

    rich_html = (
        f"<table bordered striped>"
        f"<tr><th colspan=\"2\">{custom_emoji_html('scroll')} {html_escape(BOT_DISPLAY_NAME)} Intel Report</th></tr>"
        f"<tr><th>Field</th><th>Value</th></tr>"
        f"<tr><td>{custom_emoji_html('target')} Target</td><td><code>{html_escape(str(target))}</code></td></tr>"
        f"<tr><td>{custom_emoji_html('folder')} Report</td><td><code>{html_escape(str(display_name).upper())}</code></td></tr>"
        f"<tr><td>{custom_emoji_html('detective')} Agent</td><td>{html_escape(user.first_name or 'Investigator')}</td></tr>"
        f"<tr><td>{custom_emoji_html('card')} Credits</td><td><code>{displayed_credits}</code> remaining</td></tr>"
        f"</table>"
        f"<hr/>"
        f"<details open><summary>{custom_emoji_html('lookup')} Result</summary>{result_html}</details>"
        f"{note_html}"
        f"<footer>{custom_emoji_html('security')} Ethical OSINT | {custom_emoji_html('bot')} {html_escape(BOT_DISPLAY_NAME)}</footer>"
    )
    rich = {"html": rich_html, "skip_entity_detection": True}
    return fallback, rich


async def deliver_lookup_result(ctx, chat_id, sent_msg, fallback_text, rich_text, reply_markup, reply_to=None):
    if sent_msg:
        try:
            await sent_msg.delete()
        except Exception:
            pass
    try:
        rich_message = rich_text if isinstance(rich_text, dict) else {"markdown": rich_text, "skip_entity_detection": False}
        return await send_rich_or_fallback(
            ctx.bot,
            chat_id,
            rich_message,
            fallback_text,
            reply_markup=reply_markup,
            reply_to_message_id=reply_to,
            parse_mode="Markdown",
        )
    except Exception as exc:
        logger.error("Result delivery failed: %s", exc)
        return None

# ---------------------------
# Subscription / Start screens
# ---------------------------

SUBS_TEXT = (
    "🔒 **SUBSCRIPTION REQUIRED**\n\n"
    f"To access the features of *{BOT_DISPLAY_NAME}*, please join the required channels:\n\n"
    "Use the buttons below to open every required channel.\n\n"
    "👉 **STEPS:**\n"
    "1. Join all channels using the buttons below\n"
    "2. Tap the **I HAVE JOINED ALL CHANNELS** button\n"
    "3. Start using the bot instantly!"
)

DEFAULT_WELCOME_IMAGE = "https://files.catbox.moe/glvj44.png"
WELCOME_IMAGE = os.getenv("WELCOME_IMAGE", DEFAULT_WELCOME_IMAGE).strip().strip('"').strip("'")


def build_welcome_caption_html(name: str, rank: str | None = None, dynamic_addon: str = "", name_is_html: bool = False) -> str:
    name = name if name_is_html else html_escape(name or "Investigator")
    rank_line = ""
    if rank:
        rank_line = f"{custom_emoji_html('rank')} <b>Rank:</b> {html_escape(rank)}\n"

    lines = [
        f"{custom_emoji_html('user')} <b>Investigator:</b> {name}",
        rank_line.rstrip(),
        "",
        f"{custom_emoji_html('eye')} <b>{html_escape(BOT_DISPLAY_NAME)}</b>",
        "<b>Intel Scan Deck</b>",
        "Real-time lookup modules for ethical OSINT.",
        "",
        f"{custom_emoji_html('target')} <b>Core Modules</b>",
        f"{custom_emoji_html('mobile')} Mobile / IP / Email",
        f"{custom_emoji_html('instagram')} Instagram / {custom_emoji_html('github')} Github / {custom_emoji_html('ff')} FF",
        f"{custom_emoji_html('card')} PAN / Aadhaar / GST",
        f"{custom_emoji_html('vehicle')} Vehicle / IMEI / IFSC",
        "",
        f"{custom_emoji_html('fire')} <b>Operating in NAGI Mode</b>",
        "Pick a module below. Send one query. Get a clean report.",
    ]
    if dynamic_addon:
        lines.extend(["", f"{custom_emoji_html('sparkle')} <b>Extra Access</b>", dynamic_addon])
    return "\n".join(line for line in lines if line is not None)
# ---------------------------
# 🏮 GROUP WELCOME DATA (Rose Style)
# ---------------------------
GROUP_WELCOME_IMAGE = os.getenv("GROUP_WELCOME_IMAGE", DEFAULT_WELCOME_IMAGE).strip().strip('"').strip("'")

async def show_welcome(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    u_data = get_user_data(user.id) or {"rank": "STARTER", "credits": 0}
    chat_id = update.effective_chat.id

    legacy_cmds = [
        "num", "gst", "ifsc", "pincode", "adhar", "pan", "rc", "imei",
        "email", "ip", "insta", "github", "pknum", "numname", "ffuid",
        "ffbanchk", "fam", "vnum", "vehicle", "leak"
    ]
    dynamic_rows = []
    for api in get_all_apis():
        if api["cmd"] not in legacy_cmds:
            dynamic_rows.append(f"- <code>/{html_escape(api['cmd'])}</code> {html_escape(api['name'])}")

    caption = build_welcome_caption_html(
        user.first_name,
        rank=u_data["rank"],
        dynamic_addon="\n".join(dynamic_rows),
    )

    try:
        sent = await ctx.bot.send_photo(
            chat_id=chat_id,
            photo=WELCOME_IMAGE,
            caption=caption,
            reply_markup=main_menu_kb(ctx.bot.username),
            parse_mode="HTML",
        )
    except Exception:
        sent = await ctx.bot.send_message(
            chat_id,
            caption,
            reply_markup=main_menu_kb(ctx.bot.username),
            parse_mode="HTML",
        )

    if sent and update.effective_chat.type in ["group", "supergroup"]:
        asyncio.create_task(delete_after_delay(sent, 60))
        try:
            await update.message.delete()
        except Exception:
            pass


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    raw_ref = ctx.args[0] if ctx.args else ""
    if raw_ref.startswith("ref_"):
        raw_ref = raw_ref[4:]
    ref = int(raw_ref) if raw_ref.isdigit() else None

    create_user(user.id, user.username, user.first_name, referred_by=ref)

    db_channels = get_all_channels()
    if not await is_joined_all(ctx.bot, user.id):
        return await send_rich_or_fallback(
            ctx.bot,
            update.message.chat_id,
            {"markdown": SUBS_TEXT},
            SUBS_TEXT,
            reply_markup=await force_join_markup(ctx.bot, db_channels),
            reply_to_message_id=update.message.message_id,
            parse_mode="Markdown",
        )

    await show_welcome(update, ctx)


async def verify_join(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    user_id = q.from_user.id
    if not await is_joined_all(ctx.bot, user_id):
        db_channels = get_all_channels()
        await q.answer("You have not joined all channels yet.", show_alert=True)
        return await send_rich_or_fallback(
            ctx.bot,
            q.message.chat_id,
            {"markdown": "\u274c **Join all channels first!**"},
            "\u274c Join all channels first!",
            reply_markup=await force_join_markup(ctx.bot, db_channels),
            parse_mode="Markdown",
        )

    await q.answer("Verified.", show_alert=True)

    try:
        await q.message.delete()
    except Exception:
        pass

    ref_id, reward = finalize_referral(user_id)
    if ref_id and reward > 0:
        try:
            await ctx.bot.send_message(
                ref_id,
                f"{custom_emoji_html('celebrate')} <b>Referral Verified</b>\n"
                f"{custom_emoji_html('gift')} Reward added: <b>+{reward} credits</b>",
                parse_mode="HTML",
            )
        except Exception:
            pass

    await show_welcome(update, ctx)

# ---------------------------
# 🛠️ ADMIN DASHBOARD HANDLERS
# ---------------------------

async def admin_panel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != str(ADMIN_ID): return
    await update.message.reply_text(
        f"⚡ *{BOT_DISPLAY_NAME} ADMIN CONSOLE*\n"
        "Manage your engine.\n\n"
        "Quick commands:\n"
        "`/give 1` as a reply, or `/give 1 <user_id>`\n"
        "`/premium` as a reply, or `/premium <user_id>`\n"
        "`/packs` to view live Stars plans",
        reply_markup=admin_main_kb(),
        parse_mode="Markdown",
    )


def _is_admin_user(user_id) -> bool:
    return str(user_id) == str(ADMIN_ID)


def _admin_reply_target(update: Update):
    msg = update.effective_message
    if msg and msg.reply_to_message and msg.reply_to_message.from_user:
        target = msg.reply_to_message.from_user
        create_user(target.id, target.username, target.first_name or target.full_name or "Telegram User")
        return str(target.id)
    return None


def _admin_arg_target(ctx: ContextTypes.DEFAULT_TYPE, index: int = 0):
    if len(ctx.args) <= index:
        return None
    value = str(ctx.args[index]).strip()
    if value.lstrip("-").isdigit():
        return value
    return None


async def give_credits_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not _is_admin_user(update.effective_user.id):
        return

    if not ctx.args or not str(ctx.args[0]).lstrip("+").isdigit():
        return await update.effective_message.reply_text(
            "Usage: `/give <credits>` as a reply, or `/give <credits> <user_id>`",
            parse_mode="Markdown",
        )

    amount = int(ctx.args[0])
    if amount <= 0:
        return await update.effective_message.reply_text("Credits must be greater than zero.")

    target_id = _admin_reply_target(update) or _admin_arg_target(ctx, 1)
    if not target_id:
        return await update.effective_message.reply_text(
            "Reply to a user with `/give 1`, or use `/give 1 <user_id>`.",
            parse_mode="Markdown",
        )

    applied_amount = min(amount, 10000)
    admin_add_credits(target_id, amount)
    await update.effective_message.reply_text(
        f"✅ Added `{applied_amount}` credits to `{target_id}`.",
        parse_mode="Markdown",
    )


async def premium_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not _is_admin_user(update.effective_user.id):
        return

    target_id = _admin_reply_target(update) or _admin_arg_target(ctx, 0)
    if not target_id:
        return await update.effective_message.reply_text(
            "Reply to a user with `/premium`, or use `/premium <user_id>`.",
            parse_mode="Markdown",
        )

    amount = int(os.getenv("PREMIUM_GRANT_CREDITS", "999999"))
    admin_add_credits(target_id, amount, cap=None)
    await update.effective_message.reply_text(
        f"🎖 Premium grant applied to `{target_id}`.\nCredits added: `Unlimited`",
        parse_mode="Markdown",
    )


async def packs_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not _is_admin_user(update.effective_user.id):
        return

    rows = []
    for pack in get_credit_packs():
        rows.append(
            f"• *{pack['name']}* - `{pack_credits_label(pack)}` Cr | "
            f"`{pack['stars']}` Stars | Rs `{pack['inr']}`"
        )
    text = "💳 *LIVE CREDIT PACKS*\n\n" + ("\n".join(rows) if rows else "No active packs.")
    await update.effective_message.reply_text(text, parse_mode="Markdown")

async def handle_admin_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if str(user_id) != str(ADMIN_ID): return
    text = update.message.text

    if ctx.user_data.get("await_admin_uid"):
        target_uid = text.strip()
        data = get_user_data(target_uid)
        if not data: 
            await update.message.reply_text("❌ User not found.")
            raise ApplicationHandlerStop()
        ctx.user_data["await_admin_uid"] = False
        txt = f"👤 *USER INFO:* `{target_uid}`\nCredits: `{data['credits']}`\nRank: `{data['rank']}`"
        await update.message.reply_text(txt, parse_mode="Markdown", reply_markup=admin_user_kb(target_uid))
        raise ApplicationHandlerStop()

    if ctx.user_data.get("await_ref_reward"):
        if text.isdigit():
            amt = int(text)
            update_ref_reward(amt)
            ctx.user_data["await_ref_reward"] = False
            await update.message.reply_text(f"✅ *Referral Reward* updated to `{amt}` Credits!")
        else:
            await update.message.reply_text("❌ Please enter a valid number.")
        raise ApplicationHandlerStop()

    # CHANNEL WIZARD
    if ctx.user_data.get("await_add_channel"):
        step = ctx.user_data.get("ch_wiz_step", 1)
        
        if step == 1: # Capture ID
            ctx.user_data["temp_ch_id"] = text.strip()
            ctx.user_data["ch_wiz_step"] = 2
            await update.message.reply_text("🔗 *STEP 2:* Send **Invite Link** (URL for the button):", parse_mode="Markdown")
            
        elif step == 2: # Capture Link
            ctx.user_data["temp_ch_url"] = text.strip()
            ctx.user_data["ch_wiz_step"] = 3
            await update.message.reply_text("📛 *STEP 3:* Send **Button Name** (e.g. 'Backup Channel'):", parse_mode="Markdown")
            
        elif step == 3: # Capture Name
            ctx.user_data["temp_ch_name"] = text.strip()
            ctx.user_data["ch_wiz_step"] = 4
            await update.message.reply_text(
                "⚙️ *STEP 4:* Choose Type (Type exactly one):\n"
                "`force` - Mandatory Join (Access Blocked)\n"
                "`optional` - Not Mandatory (Just a button)\n",
                parse_mode="Markdown"
            )
            
        elif step == 4: # Capture Type & Save
            t_input = text.lower().strip()
            is_force = True if "force" in t_input else False
            
            # Auto-detect public/private based on ID/Link isn't perfect, so simplified:
            # We assume it's 'private' type metadata if force=False?
            # Actually, `type` field in DB helps UI.
            # If force=True -> type='force'
            # If force=False -> type='private_no_force' (as user requested)
            
            ch_type = "public" # default
            if "optional" in t_input:
                ch_type = "private_no_force"
            elif "force" in t_input:
                ch_type = "private" if str(ctx.user_data["temp_ch_id"]).startswith("-100") else "public"
            
            add_channel_db(
                ctx.user_data["temp_ch_name"],
                ctx.user_data["temp_ch_url"],
                ctx.user_data["temp_ch_id"],
                is_force,
                ch_type
            )
            
            ctx.user_data["await_add_channel"] = False
            del ctx.user_data["ch_wiz_step"]
            await update.message.reply_text(f"✅ **Channel Added!**\nName: {ctx.user_data['temp_ch_name']}\nForce: {is_force}", parse_mode="Markdown")
            
        raise ApplicationHandlerStop()

    # API Management (Adding New API)
    if ctx.user_data.get("await_api_add"):
        step = ctx.user_data.get("api_step", 1)
        if step == 1: # Capture CMD
            ctx.user_data["temp_api_cmd"] = text.lower()
            ctx.user_data["api_step"] = 2
            await update.message.reply_text("🔗 *STEP 2:* Enter API Endpoint URL (e.g. `https://api.com/v1/scan`):", parse_mode="Markdown")
        elif step == 2: # Capture Endpoint
            ctx.user_data["temp_api_url"] = text
            ctx.user_data["api_step"] = 3
            await update.message.reply_text("🔑 *STEP 3:* Enter Query Parameter (e.g. `number` or `email`):", parse_mode="Markdown")
        elif step == 3: # Capture Param
            ctx.user_data["temp_api_param"] = text
            ctx.user_data["api_step"] = 4
            await update.message.reply_text("📛 *STEP 4:* Enter Display Name (e.g. `PHONE LOOKUP`):", parse_mode="Markdown")
        elif step == 4: # Capture Name
            ctx.user_data["temp_api_name"] = text
            ctx.user_data["api_step"] = 5
            await update.message.reply_text("📡 *STEP 5:* Enter Method (`GET` or `POST`):", parse_mode="Markdown")
        elif step == 5: # Final Step (Method)
            method = text.upper() if text.upper() in ["GET", "POST"] else "GET"
            ok = add_api_db(
                ctx.user_data["temp_api_cmd"],
                ctx.user_data["temp_api_url"],
                ctx.user_data["temp_api_param"],
                ctx.user_data["temp_api_name"],
                method
            )
            ctx.user_data["await_api_add"] = False
            del ctx.user_data["api_step"]
            if ok: await update.message.reply_text("✅ *NEW API FORGED!* API added successfully.")
            else: await update.message.reply_text("❌ *FAIL:* Command name already exists.")
        raise ApplicationHandlerStop()

    # API Update URL
    if ctx.user_data.get("await_api_url"):
        cmd = ctx.user_data["target_api_cmd"]
        update_api_db(cmd, {"endpoint": text})
        ctx.user_data["await_api_url"] = False
        await update.message.reply_text(f"✅ *URL UPDATED* for `{cmd.upper()}`")
        raise ApplicationHandlerStop()

    # API Update Name
    if ctx.user_data.get("await_api_name"):
        cmd = ctx.user_data["target_api_cmd"]
        update_api_db(cmd, {"name": text})
        ctx.user_data["await_api_name"] = False
        await update.message.reply_text(f"✅ *DISPLAY NAME UPDATED* for `{cmd.upper()}`")
        raise ApplicationHandlerStop()

    if ctx.user_data.get("await_bc"):
        ctx.user_data["await_bc"] = False
        all_u = get_all_users()
        sent, failed = 0, 0
        ctx.bot_data["broadcast_running"] = True
        stop_kb = InlineKeyboardMarkup([[InlineKeyboardButton("🛑 Stop Broadcast", callback_data="stop_broadcast")]])
        msg = await update.message.reply_text(f"📡 *Broadcasting...*", reply_markup=stop_kb, parse_mode="Markdown")
        import asyncio
        for u in all_u:
            if not ctx.bot_data.get("broadcast_running", True):
                await msg.edit_text(f"🛑 *Broadcast Stopped by Admin!*\nSent: `{sent}` | Failed: `{failed}`", parse_mode="Markdown")
                return
            try:
                if update.message.photo: await ctx.bot.send_photo(u['user_id'], update.message.photo[-1].file_id, caption=update.message.caption or "", parse_mode="Markdown")
                else: await ctx.bot.send_message(u['user_id'], text, parse_mode="Markdown")
                sent += 1
                await asyncio.sleep(0.05) # Anti-Flood Delay
            except: failed += 1
        await msg.edit_text(f"✅ *Broadcast Done!*\nSent: `{sent}` | Failed: `{failed}`", parse_mode="Markdown")

async def festival_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """
    Usage: /festival <amount> <message>
    Gifts credits to ALL users and broadcasts the message.
    """
    user_id = update.effective_user.id
    if str(user_id) != str(ADMIN_ID):
        return

    if not ctx.args or len(ctx.args) < 2:
        return await update.message.reply_text("❌ *Usage:* `/festival <credits> <message>`", parse_mode="Markdown")

    try:
        amount = int(ctx.args[0])
        festival_msg = " ".join(ctx.args[1:])
    except ValueError:
        return await update.message.reply_text("❌ *Error:* Amount must be a number.", parse_mode="Markdown")

    # 1. Update DB (Mass credit add)
    gift_credits_to_all(amount)

    # 2. Broadcast to all users
    all_users = get_all_users()
    sent = 0
    failed = 0
    
    status_msg = await update.message.reply_text(f"📡 *Broadcasting Festival Rewards...*")
    
    broadcast_text = (
        f"{festival_msg}\n\n"
        f"🎁 You received *{amount}* FREE credits\n\n"
        f"Thank you for being part of {BOT_DISPLAY_NAME} 🔥"
    )

    import asyncio
    for u in all_users:
        try:
            await ctx.bot.send_message(u['user_id'], broadcast_text, parse_mode="Markdown")
            sent += 1
            await asyncio.sleep(0.05) # Anti-Flood Delay
        except:
            failed += 1
            
    await status_msg.edit_text(
        f"🎊 *Festival bonus sent!*\n\n"
        f"💳 Bonus: `{min(amount, 100)} credits` (Safety Cap Applied)\n"
        f"✅ Delivered: `{sent}`\n"
        f"❌ Failed: `{failed}`",
        parse_mode="Markdown"
    )

async def reset_credits_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Admin only: Resets all glitched accounts (over 100k credits) to 50."""
    if str(update.effective_user.id) != str(ADMIN_ID): return
    from database import reset_glitched_credits
    reset_glitched_credits()
    await update.message.reply_text("🏮 *NAGI SAFETY RESET:* All glitched credits have been reset to 50.")

# ---------------------------
# BUTTONS HANDLER — FINAL CLEAN VERSION
# ---------------------------

async def buttons(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    data = q.data or ""
    user_id = q.from_user.id
    chat_id = q.message.chat.id
    is_group = q.message.chat.type in ["group", "supergroup"]
    reply_to = q.message.message_id if is_group else None

    # NO global q.answer() here to allow alerts later

    # ---------------------------
    # ADMIN CALLBACKS
    # ---------------------------
    if str(user_id) == str(ADMIN_ID):
        if data == "stop_broadcast":
            ctx.bot_data["broadcast_running"] = False
            await q.answer("🛑 Stopping broadcast...", show_alert=True)
            return
            
        if data == "admin_stats":
            await q.answer()
            s = get_admin_stats()
            txt = (
                f"📊 *{BOT_DISPLAY_NAME} REAL-TIME STATS*\n\n"
                f"👤 Total Users: `{s['users']}`\n"
                f"🔎 Total Lookups: `{s['searches']}`\n"
                f"🔥 Popular API: `{s['pop_api'].upper()}`\n"
                f"💳 Credit Economy: `{'{:,}'.format(s['total_credits'])} Credits`"
            )
            return await q.edit_message_text(txt, parse_mode="Markdown", reply_markup=admin_main_kb())

        if data == "admin_channels":
            await q.answer()
            current_channels = get_all_channels()
            ctx.user_data["manage_channels"] = current_channels # Cache for idx access
            return await q.edit_message_text("📢 *CHANNEL MANAGEMENT*\nManage your forced/optional channels.", parse_mode="Markdown", reply_markup=admin_channels_kb(current_channels))
        
        if data == "add_channel_wiz":
            await q.answer()
            ctx.user_data["await_add_channel"] = True
            ctx.user_data["ch_wiz_step"] = 1
            await q.edit_message_text("➕ *ADDING NEW CHANNEL*\n\n1️⃣ Send Channel **ID** (e.g. `-10012345678`) or **Username** (`@channel`):", parse_mode="Markdown")
            return

        if data.startswith("del_ch_idx_"):
            idx = int(data.split("_")[-1])
            channels = ctx.user_data.get("manage_channels") or get_all_channels()
            if idx < len(channels):
                cid = channels[idx]['channel_id']
                delete_channel_db(cid)
                await q.answer("✅ Channel Deleted", show_alert=True)
            
            current_channels = get_all_channels()
            ctx.user_data["manage_channels"] = current_channels
            return await q.edit_message_reply_markup(reply_markup=admin_channels_kb(current_channels))

        if data == "admin_apis":
            await q.answer()
            cfg = get_config()
            return await q.edit_message_text("🚦 *API KILL-SWITCH*\nToggle APIs on/off instantly.", parse_mode="Markdown", reply_markup=api_status_kb(cfg['disabled_apis']))

        if data.startswith("toggle_api_"):
            await q.answer()
            cmd_name = data.replace("toggle_api_", "")
            toggle_api(cmd_name)
            cfg = get_config()
            return await q.edit_message_reply_markup(reply_markup=api_status_kb(cfg['disabled_apis']))

        if data == "admin_user_manage":
             await q.answer()
             await q.edit_message_text("👤 *USER MANAGEMENT*\nPlease send the User ID you want to manage:", parse_mode="Markdown")
             ctx.user_data["await_admin_uid"] = True
             return
        
        if data.startswith("adm_add_"):
            # adm_add_amount_uid
            parts = data.split("_")
            amount, target = int(parts[2]), parts[3]
            admin_add_credits(target, amount)
            return await q.answer(f"✅ Added {amount} Credits to {target}!", show_alert=True)

        if data.startswith("adm_ban_"):
            uid = data.split("_")[2]
            toggle_ban(uid, True)
            return await q.answer(f"🚫 User {uid} Banned!", show_alert=True)

        if data == "admin_home":
            await q.answer()
            return await q.edit_message_text(f"⚡ *{BOT_DISPLAY_NAME} ADMIN CONSOLE*\nManage your intelligence engine.", parse_mode="Markdown", reply_markup=admin_main_kb())

        if data == "admin_broadcast":
            await q.answer()
            return await q.edit_message_text("📢 *NAGI BROADCAST*\nChoose broadcast mode:", parse_mode="Markdown", reply_markup=admin_broadcast_kb())

        if data == "bc_text":
            await q.answer()
            await q.edit_message_text("📝 *TEXT BROADCAST:* Send the message now.", parse_mode="Markdown")
            ctx.user_data["await_bc"] = True
            return

        if data == "bc_media":
            await q.answer()
            await q.edit_message_text("🏞️ *MEDIA BROADCAST:* Send photo with caption.", parse_mode="Markdown")
            ctx.user_data["await_bc"] = True
            return

        if data == "admin_api_manage":
            await q.answer()
            a = get_all_apis()
            ctx.user_data["manage_apis"] = a # Cache
            return await q.edit_message_text("🛠 *NAGI API CONSOLE*\nManage your data sources.", parse_mode="Markdown", reply_markup=admin_api_manage_kb(a))

        if data == "api_add_new":
            await q.answer()
            await q.edit_message_text("➕ *FORGING NEW API*\n\n🔥 *STEP 1:* Enter the Command Name (e.g. `num`, `rc`, `pan`):", parse_mode="Markdown")
            ctx.user_data["await_api_add"] = True
            ctx.user_data["api_step"] = 1
            return

        if data.startswith("api_edit_idx_"):
            await q.answer()
            idx = int(data.split("_")[-1])
            apis = ctx.user_data.get("manage_apis") or get_all_apis()
            if idx < len(apis):
                cmd = apis[idx]['cmd']
                api = get_api_by_cmd(cmd)
                txt = f"📝 *EDITING:* `{cmd.upper()}`\n\n🔗 *Current URL:* `{api['endpoint']}`\n📛 *Current Title:* `{api['name']}`\n🔑 *Param:* `{api['param']}`\n📡 *Method:* `{api['method']}`"
                return await q.edit_message_text(txt, parse_mode="Markdown", reply_markup=api_edit_kb(idx))
            return await q.answer("❌ API not found.", show_alert=True)

        if data.startswith("api_churl_idx_"):
            await q.answer()
            idx = int(data.split("_")[-1])
            apis = ctx.user_data.get("manage_apis") or get_all_apis()
            if idx < len(apis):
                cmd = apis[idx]['cmd']
                await q.edit_message_text(f"🔗 *UPDATING URL:* `{cmd.upper()}`\nSend the new Endpoint URL now:", parse_mode="Markdown")
                ctx.user_data["await_api_url"] = True
                ctx.user_data["target_api_cmd"] = cmd
                return
            return await q.answer("❌ Error.", show_alert=True)

        if data.startswith("api_chname_idx_"):
            await q.answer()
            idx = int(data.split("_")[-1])
            apis = ctx.user_data.get("manage_apis") or get_all_apis()
            if idx < len(apis):
                cmd = apis[idx]['cmd']
                await q.edit_message_text(f"📛 *UPDATING NAME:* `{cmd.upper()}`\nSend the new Display Name now:", parse_mode="Markdown")
                ctx.user_data["await_api_name"] = True
                ctx.user_data["target_api_cmd"] = cmd
                return
            return await q.answer("❌ Error.", show_alert=True)

        if data.startswith("api_del_idx_"):
            await q.answer()
            idx = int(data.split("_")[-1])
            apis = ctx.user_data.get("manage_apis") or get_all_apis()
            if idx < len(apis):
                cmd = apis[idx]['cmd']
                delete_api_db(cmd)
                await q.answer(f"🗑 API {cmd.upper()} Deleted!", show_alert=True)
            
            a = get_all_apis()
            ctx.user_data["manage_apis"] = a
            return await q.edit_message_text("🛠 *NAGI API CONSOLE*\nManage your data sources.", parse_mode="Markdown", reply_markup=admin_api_manage_kb(a))

        if data == "admin_settings":
            await q.answer()
            cfg = get_config()
            return await q.edit_message_text(f"⚙️ *ENGINE SETTINGS*\nGlobal configuration for {BOT_DISPLAY_NAME}.", parse_mode="Markdown", reply_markup=admin_settings_kb(cfg))

        if data == "toggle_maint":
            await q.answer()
            toggle_maintenance()
            cfg = get_config()
            return await q.edit_message_reply_markup(reply_markup=admin_settings_kb(cfg))

        if data == "change_ref_reward":
            await q.answer()
            await q.edit_message_text("🏮 *REFERRAL REWARD*\nPlease enter the new credit amount (1-10):", parse_mode="Markdown")
            ctx.user_data["await_ref_reward"] = True
            return

        if data == "close_admin":
            await q.answer()
            return await q.message.delete()

    # ---------------------------
    # RESULT ACTIONS (PDF / Deep Search)
    # ---------------------------
    if data.startswith("gen_pdf_"):
        # gen_pdf_type_query
        p = data.split("_")
        t, query = p[2], p[3]
        
        if query == "LAST":
            query = ctx.user_data.get("last_query")
            if not query: return await q.answer("❌ Search data expired. Please search again.", show_alert=True)

        # 🔒 1. PDF LIMIT CHECK (Max 2 per unique query)
        limit_key = f"pdf_quota_{t}_{query}"
        current_count = ctx.user_data.get(limit_key, 0)
        
        if current_count >= 2:
            return await q.answer("⚠️ Limit Reached: Max 2 PDF reports allowed per lookup to prevent spam.", show_alert=True)

        await q.answer("⏳ Generating PDF... Please wait.")
        
        # Fetch Data
        e, pr, name, m = route_lookup(t, query)
        raw_data = await fetch_api(e, pr, method=m)
        
        # 🚫 2. EMPTY DATA CHECK
        # If API returned error, or empty dict/list, or specific error keys
        if not raw_data:
             return await ctx.bot.send_message(chat_id, "❌ **GENERATION FAILED:** No data received from source.", parse_mode="Markdown")
        
        if isinstance(raw_data, dict):
            if raw_data.get("error") or raw_data.get("status") == "fail":
                 return await ctx.bot.send_message(chat_id, "❌ **GENERATION FAILED:** Source returned no valid intelligence.", parse_mode="Markdown")

        # Generate
        pdf_io = generate_intel_report(name, query, raw_data)
        
        # Increment Count
        ctx.user_data[limit_key] = current_count + 1

        try:
            return await ctx.bot.send_document(
                chat_id=chat_id, 
                document=pdf_io, 
                filename=f"OSINT_X_NAGI_REPORT_{t.upper()}.pdf",
                caption=f"📄 *Professional Intel Report*\nTarget: `{query}`",
                parse_mode="Markdown"
            )
        except Exception as e:
            if "Flood control" in str(e):
                return await ctx.bot.send_message(chat_id, "⚠️ **Server Traffic High:** Please wait 30 seconds before downloading report.", parse_mode="Markdown")
            logger.error(f"PDF Send Error: {e}")
            return await ctx.bot.send_message(chat_id, "❌ **Network Error:** Could not upload PDF.", parse_mode="Markdown")

    if data.startswith("deep_"):
        # deep_mode_value
        p = data.split("_")
        mode, val = p[1], p[2]

        if val == "LAST_E":
            val = (ctx.user_data.get("last_deep") or {}).get("email")
        elif val == "LAST_U":
            val = (ctx.user_data.get("last_deep") or {}).get("user")

        if not val: return await q.answer("❌ Search data expired.", show_alert=True)

        ctx.user_data["mode"] = f"{mode}_lookup"
        # Since text processing expects update.message.text, we redirect or handle here
        return await ctx.bot.send_message(
            chat_id, 
            f"📜 *Deep Search Initiated:* {mode.upper()}\nValue: `{val}`\n\nSend any character (or this value) to start searching.", 
            parse_mode="Markdown"
        )

    # ---------------------------
    # VERIFY JOIN / BASIC BUTTONS
    # ---------------------------
    if data == "verify_join": return await verify_join(update, ctx)
    if data == "buy_credits": return await send_buy_credits_post(chat_id, ctx, reply_to)
    
    if data == "lookup_options":
        await q.answer()
        ctx.user_data.pop("mode", None)
        return await ctx.bot.send_message(
            chat_id,
            f"{custom_emoji_html('target')} <b>Choose Intel Module</b>",
            reply_markup=lookup_options_kb(),
            parse_mode="HTML",
            reply_to_message_id=reply_to,
        )

    if data == "my_balance":
        await q.answer()
        u = get_user_data(user_id)
        # Sane formatting for credits
        creds = u.get('credits', 0)
        formatted_creds = "{:,}".format(creds)
        text = f"👤 *INVESTIGATOR PROFILE*\n\nRank: `{u['rank']}`\nCredits: *{formatted_creds}*\nReferrals: `{len(u['referrals'])}`"
        return await ctx.bot.send_message(chat_id, text, parse_mode="Markdown", reply_markup=balance_menu_kb(), reply_to_message_id=reply_to)

    if data == "referral_menu":
        await q.answer()
        ref_link = f"https://t.me/{ctx.bot.username}?start=ref_{user_id}"
        
        cfg = get_config()
        reward = cfg.get("ref_reward", 1)
        
        text = (
            f"{custom_emoji_html('referral')} <b>{html_escape(BOT_DISPLAY_NAME)} Referral Network</b>\n\n"
            f"{custom_emoji_html('gift')} Reward: <b>+{reward} credit</b> per verified friend.\n"
            f"{custom_emoji_html('success')} Force-join verification required.\n"
            f"{custom_emoji_html('rocket')} No hard invite limit.\n\n"
            f"{custom_emoji_html('link')} <b>Your Invite Link</b>\n"
            f"<code>{html_escape(ref_link)}</code>\n\n"
            "Use the share button below to send it cleanly."
        )
        return await ctx.bot.send_message(
            chat_id,
            text,
            parse_mode="HTML",
            reply_markup=referral_menu_kb(ref_link),
            reply_to_message_id=reply_to,
        )

    if data == "daily_bonus":
        status, val = claim_daily_bonus(user_id)
        if status == "SUCCESS":
            await q.answer("✨ Daily bonus claimed! +1 Credit added.", show_alert=True)
            return await ctx.bot.send_message(chat_id, "🎁 *DAILY BONUS CLAIMED!*\nYour account has been recharged with +1 Credit.", parse_mode="Markdown")
        elif status == "WAIT":
             return await q.answer(f"⏳ Daily bonus cooling down. Come back in {val} hours.", show_alert=True)
        else:
             await q.answer("❌ Error claiming bonus.", show_alert=True)
             return

    if data == "help_guide":
        await q.answer()
        help_text = f"📘 *{BOT_DISPLAY_NAME} TRAINING MANUAL*\nUsage examples attached for slash commands."
        return await ctx.bot.send_message(chat_id, help_text, reply_markup=quick_back_kb(), parse_mode="Markdown", reply_to_message_id=reply_to)

    # --- LOOKUP PROMPTS ---
    prompt_map = {
        "num": "📱 **Enter Mobile Number:**", "gst": "🏢 **Enter GSTIN:**", "ifsc": "🏦 **Enter Bank IFSC:**",
        "pincode": "📮 **Enter Pincode:**", "rc": "🚗 **Enter Vehicle RC Number:**", "adhar": "🆔 **Enter Aadhaar Number:**",
        "imei": "🧾 **Enter IMEI Number:**", "pan": "💳 **Enter PAN Card Number:**", "email": "📧 **Enter Email Address:**",
        "ip": "🌐 **Enter IP Address:**", "insta": "📸 **Enter Instagram Username:**", "github": "🐙 **Enter GitHub Username:**",
        "pknum": "🇵🇰 **Enter Pak Mobile Number:**", "numname": "👤 **Enter Number for Name Mask:**", 
        "ffuid": "🎮 **Enter FreeFire UID:**", "ffbanchk": "🚫 **Enter FF UID for Ban Check:**",
        "fam": "👤 **Enter FAM Username:**", "vnum": "🏎️ **Enter Vehicle Number (ADV):**", "adhar2family": "👥 **Enter Aadhaar for Family Linkage:**",
        "tginfo": "👁️ **Enter Telegram UserID or ChatID:**"
    }

    # --- LOOKUP ROUTING (OLD + NEW) ---
    lookup_to_cmd = {
        "mobile_lookup": "num", "gst_lookup": "gst", "ifsc_lookup": "ifsc", "pincode_lookup": "pincode",
        "vehicle_lookup": "rc", "aadhaar_lookup": "adhar", "imei_lookup": "imei", "pan_lookup": "pan",
        "email_lookup": "email", "ip_lookup": "ip", "insta_lookup": "insta", "github_lookup": "github",
        "pknum_lookup": "pknum", "numname_lookup": "numname", "ffuid_lookup": "ffuid", "ffbanchk_lookup": "ffbanchk",
        "fam_lookup": "fam", "vnum_lookup": "vnum", "adhar2family_lookup": "adhar2family", "adhar2family_lookup": "adhar2family"
    }

    target_cmd = None
    if data in lookup_to_cmd:
        target_cmd = lookup_to_cmd[data]
    elif data.startswith("dblookup_"):
        target_cmd = data.replace("dblookup_", "")

    if target_cmd:
        await q.answer()
        api = get_api_by_cmd(target_cmd)
        if api:
            ctx.user_data["mode"] = f"dynamic_{target_cmd}"
            prompt = prompt_map.get(target_cmd, f"🔍 **Enter {api.get('name', target_cmd.upper())}:**")
            
            # Append clean usage example if available
            example = COMMAND_USAGE.get(target_cmd)
            if example:
                prompt += f"\n\n💡 *Example:* `{example}`"
                
            return await ctx.bot.send_message(chat_id, prompt, reply_markup=ask_input_kb(), parse_mode="Markdown", reply_to_message_id=reply_to)
        return await q.answer("❌ API Error", show_alert=True)

    if data == "back_home": 
        await q.answer()
        ctx.user_data.pop("mode", None)
        return await ctx.bot.send_message(chat_id, "🏠 *SAFE REWARD:* Returning to main hub...", reply_markup=main_menu_kb(), parse_mode="Markdown", reply_to_message_id=reply_to)
    
    if data.startswith("buy_pack_"):
        await q.answer()
        pack_id = data.replace("buy_pack_", "", 1)
        return await send_stars_invoice(chat_id, ctx, user_id, pack_id, reply_to)

    if data == "pay_stars":
        await q.answer()
        return await send_stars_store_post(chat_id, ctx, reply_to)

    if data == "pay_upi":
        await q.answer()
        return await send_upi_store_post(chat_id, ctx, reply_to)

    if data.startswith("buy_"): 
        await q.answer()
        return await send_buy_credits_post(chat_id, ctx, reply_to)




         
async def send_buy_credits_post(chat_id, ctx, reply_to=None):
    packs = get_credit_packs()
    text = buy_store_html(packs)
    rich_text = buy_store_rich_markdown(packs)

    try:
        await send_rich_message_draft(
            ctx.bot,
            int(chat_id),
            {"markdown": rich_text, "skip_entity_detection": True},
            draft_id=(int(time.time()) % 1000000) + 11,
        )
    except Exception:
        pass

    return await send_rich_or_fallback(
        ctx.bot,
        chat_id,
        {"markdown": rich_text, "skip_entity_detection": True},
        text,
        reply_markup=payment_methods_kb(),
        reply_to_message_id=reply_to,
        parse_mode="HTML",
    )


async def send_stars_store_post(chat_id, ctx, reply_to=None):
    packs = get_credit_packs()
    text = stars_store_html(packs)
    rich_text = stars_store_rich_markdown(packs)

    try:
        await send_rich_message_draft(
            ctx.bot,
            int(chat_id),
            {"markdown": rich_text, "skip_entity_detection": True},
            draft_id=(int(time.time()) % 1000000) + 21,
        )
    except Exception:
        pass

    return await send_rich_or_fallback(
        ctx.bot,
        chat_id,
        {"markdown": rich_text, "skip_entity_detection": True},
        text,
        reply_markup=stars_packs_kb(),
        reply_to_message_id=reply_to,
        parse_mode="HTML",
    )


async def send_upi_store_post(chat_id, ctx, reply_to=None):
    packs = get_credit_packs()
    text = upi_store_html(packs)

    if BUY_QR_IMAGE:
        try:
            qr_path = BUY_QR_IMAGE
            if os.path.exists(qr_path):
                with open(qr_path, "rb") as qr_file:
                    return await ctx.bot.send_photo(
                        chat_id=chat_id,
                        photo=InputFile(qr_file, filename=os.path.basename(qr_path)),
                        caption=text,
                        parse_mode="HTML",
                        reply_markup=upi_payment_kb(),
                        reply_to_message_id=reply_to
                    )
            return await ctx.bot.send_photo(
                chat_id=chat_id,
                photo=BUY_QR_IMAGE,
                caption=text,
                parse_mode="HTML",
                reply_markup=upi_payment_kb(),
                reply_to_message_id=reply_to
            )
        except Exception as exc:
            logger.warning("UPI QR send failed, falling back to text: %s", exc)

    return await ctx.bot.send_message(
        chat_id,
        text,
        parse_mode="HTML",
        reply_markup=upi_payment_kb(),
        reply_to_message_id=reply_to,
    )


async def send_stars_invoice(chat_id, ctx, user_id, pack_id, reply_to=None):
    pack = get_credit_pack(pack_id)
    if not pack:
        return await ctx.bot.send_message(chat_id, "❌ Credit pack not found. Please refresh the store.")

    payload = log_payment_intent(user_id, pack, "stars")
    prices = [LabeledPrice(label=pack_title(pack), amount=int(pack["stars"]))]
    description = f"{pack_credits_label(pack)} credits for {BOT_DISPLAY_NAME}"

    try:
        return await ctx.bot.send_invoice(
            chat_id=chat_id,
            title=pack_title(pack),
            description=description,
            payload=payload,
            currency="XTR",
            prices=prices,
            provider_token="",
            reply_to_message_id=reply_to,
        )
    except Exception as exc:
        logger.error("Stars invoice failed: %s", exc)
        return await send_buy_credits_post(chat_id, ctx, reply_to)


async def precheckout_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    payload = query.invoice_payload or ""
    parts = payload.split(":")
    pack = get_credit_pack(parts[2]) if len(parts) >= 3 else None
    if not pack:
        return await query.answer(ok=False, error_message="Credit pack is no longer available.")
    return await query.answer(ok=True)


async def successful_payment_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    payment = update.effective_message.successful_payment
    payload = payment.invoice_payload or ""
    parts = payload.split(":")
    pack_id = parts[2] if len(parts) >= 3 else None
    pack = get_credit_pack(pack_id) if pack_id else None
    if not pack:
        return await update.effective_message.reply_text("✅ Payment received, but pack lookup failed. Contact support.")

    payment_ref = payment.telegram_payment_charge_id or payment.provider_payment_charge_id or payload
    applied = apply_paid_credits(
        update.effective_user.id,
        int(pack["credits"]),
        "stars",
        payment_ref,
        pack_id=pack_id,
    )

    if applied:
        text = (
            f"✅ *Payment successful!*\n\n"
            f"⭐ Stars pack: *{pack['name']}*\n"
            f"💳 Added credits: `{pack_credits_label(pack)}`\n"
            f"🧾 Ref: `{payment_ref}`"
        )
    else:
        text = "✅ Payment already processed. Your credits were not added twice."
    return await update.effective_message.reply_text(text, parse_mode="Markdown")

# ---------------------------
# Process user text (lookup)
# ---------------------------
async def send_searching_animation(chat_id, ctx, reply_to=None):
    SEARCHING_TEXT = f"⟢ <b>{BOT_DISPLAY_NAME} — Searching…</b> ⟣\n>> <i>Querying Data Streams...</i>"
    try:
        await send_rich_message_draft(
            ctx.bot,
            int(chat_id),
            {"html": "<tg-thinking>Querying data streams...</tg-thinking>"},
            draft_id=int(time.time()) % 1000000,
        )
    except Exception:
        pass

    try:
        return await ctx.bot.send_message(
            chat_id=chat_id,
            text=SEARCHING_TEXT,
            parse_mode="HTML",
            reply_to_message_id=reply_to
        )
    except Exception as e:
        logger.error("Failed to send searching animation message: %s", e)
        return None

async def process_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """
    Handles free-text messages for lookup queries.
    Flow:
    - Ensure user joined channels
    - Ensure mode is set in ctx.user_data
    - Validate input format using utils.validate_input
    - Deduct credit, send searching video/text, call API, return results
    """
    user = update.effective_user
    message = update.effective_message
    if not user or not update.effective_chat or not message or not message.text:
        return

    user_data = ctx.user_data if isinstance(ctx.user_data, dict) else {}
    chat_id = update.effective_chat.id
    text = message.text.strip()
    is_group = update.effective_chat.type in ["group", "supergroup"]
    reply_to = message.message_id if is_group else None

    # ADMIN SESSION CHECK (Keep lookup engine silent during admin config)
    admin_flags = ["await_admin_uid", "await_bc", "await_ref_reward", "await_api_add", "await_api_url", "await_api_name"]
    if any(user_data.get(f) for f in admin_flags):
        return

    # GROUP SILENCE (Bot stays silent in groups unless a mode is picked)
    if is_group and "mode" not in user_data:
        return

    # BAN CHECK
    if is_banned(user.id):
        return await message.reply_text("🚫 *Access blocked.* You are banned from this bot.")

    # MAINTENANCE CHECK
    cfg = get_config()
    if cfg.get("maintenance_mode") and str(user.id) != str(ADMIN_ID):
        return await message.reply_text(f"🚧 *ENGINE MAINTENANCE*\n{BOT_DISPLAY_NAME} is currently being upgraded. Please try again later.\n\n👤 *Your ID:* `{user.id}`", parse_mode="Markdown")

    # join check
    if not await is_joined_all(ctx.bot, user.id):
        return await message.reply_text(
            "❌ You must join all channels first.",
            reply_markup=await force_join_markup(ctx.bot),
            parse_mode="Markdown",
        )

    # ensure lookup mode selected (Private only)
    if "mode" not in user_data:
        return await message.reply_text("⚠️ Please select a lookup from the main menu.", reply_markup=main_menu_kb(), parse_mode="Markdown")

    # COOLDOWN CHECK
    rem_time = check_cooldown(user.id)
    if rem_time > 0:
        cd_msg = await message.reply_text(f"⏳ *Patience is a virtue.* Please wait {rem_time} seconds...")
        for i in range(rem_time - 1, 0, -1):
            await asyncio.sleep(1)
            try: await cd_msg.edit_text(f"⏳ *Patience is a virtue.* Please wait {i} seconds...")
            except: break
        await asyncio.sleep(1)
        try: await cd_msg.delete()
        except: pass
        return

    mode = user_data["mode"]
    
    # --- UNIFIED COMMAND DETECTION ---
    legacy_map = {
        "mobile_lookup": "num", "gst_lookup": "gst", "ifsc_lookup": "ifsc", "pincode_lookup": "pincode",
        "vehicle_lookup": "rc", "aadhaar_lookup": "adhar", "imei_lookup": "imei", "pan_lookup": "pan",
        "email_lookup": "email", "ip_lookup": "ip", "insta_lookup": "insta", "github_lookup": "github",
        "pknum_lookup": "pknum", "numname_lookup": "numname", "ffuid_lookup": "ffuid", "ffban_lookup": "ffbanchk",
        "fam_lookup": "fam", "vnum_lookup": "vnum", "adhar2family_lookup": "adhar2family", "adhar2family_lookup": "adhar2family"
    }

    cmd = None
    if mode in legacy_map:
        cmd = legacy_map[mode]
    elif mode.startswith("dynamic_"):
        cmd = mode.replace("dynamic_", "")
    
    if not cmd: return
    lookup_name = cmd # Use clean command name for validation
    
    if is_api_disabled(cmd):
        return await message.reply_text(f"🔧 *Maintenance Mode:* {cmd.upper()} lookup is currently disabled.")

    # validate format
    if not validate_input(lookup_name, text):
        example = COMMAND_USAGE.get(lookup_name, "/help")
        error_text = (
            f"❌ *Invalid {lookup_name.upper()} Format!*\n\n"
            f"💡 *Sahi Tareeka (Correct Usage):*\n`{example}`\n\n"
            "Faltu words (jaise 'account' ya 'number') mat likho, sirf direct value paste kijiye."
        )
        return await message.reply_text(error_text, reply_markup=ask_input_kb(), parse_mode="Markdown")

    u_data = get_user_data(user.id)
    
    # --- UNIFIED COMMAND DETECTION ---
    legacy_map = {
        "mobile_lookup": "num", "gst_lookup": "gst", "ifsc_lookup": "ifsc", "pincode_lookup": "pincode",
        "vehicle_lookup": "rc", "aadhaar_lookup": "adhar", "imei_lookup": "imei", "pan_lookup": "pan",
        "email_lookup": "email", "ip_lookup": "ip", "insta_lookup": "insta", "github_lookup": "github",
        "pknum_lookup": "pknum", "numname_lookup": "numname", "ffuid_lookup": "ffuid", "ffban_lookup": "ffbanchk",
        "fam_lookup": "fam", "vnum_lookup": "vnum", "adhar2family_lookup": "adhar2family", "adhar2family_lookup": "adhar2family"
    }

    cmd = None
    if mode in legacy_map:
        cmd = legacy_map[mode]
    elif mode.startswith("dynamic_"):
        cmd = mode.replace("dynamic_", "")
    
    if not cmd: return
    lookup_name = cmd # Use clean command name for validation
    
    if is_api_disabled(cmd):
        return await message.reply_text(f"🔧 *Maintenance Mode:* {cmd.upper()} lookup is currently disabled.")

    # validate format
    if not validate_input(lookup_name, text):
        example = COMMAND_USAGE.get(lookup_name, "/help")
        error_text = (
            f"❌ *Invalid {lookup_name.upper()} Format!*\n\n"
            f"💡 *Sahi Tareeka (Correct Usage):*\n`{example}`\n\n"
            "Faltu words (jaise 'account' ya 'number') mat likho, sirf direct value paste kijiye."
        )
        return await message.reply_text(error_text, reply_markup=ask_input_kb(), parse_mode="Markdown")

    u_data = get_user_data(user.id)
    if u_data['credits'] <= 0:
        depleted_text = depleted_credits_text()
        return await message.reply_text(depleted_text, reply_markup=depleted_credits_kb(), parse_mode="Markdown")

    # searching...
    sent_msg = await send_searching_animation(chat_id, ctx, reply_to)

    # Route and Fetch
    endpoint, params, display_name, method = route_lookup(cmd, text)
    # Search & process
    data = await fetch_api(endpoint, params, method=method)

    # Check if API actually worked
    if isinstance(data, dict) and data.get("error") not in [None, False, "false", "False", ""]:
        try:
            err_msg = data.get("error", "Unknown API Error")
            await sent_msg.edit_text(f"⚠️ *API Error:* {err_msg}")
        except:
            await ctx.bot.send_message(chat_id, f"⚠️ *API Error:* {data.get('error', 'API Failure')}")
        return

    # Reload u_data to show correct balance (needed for result_text)
    u_data = get_user_data(user.id)
    if not u_data: return # Safety finish
    
    # DEEP SEARCH EXTRACTION (disabled for number lookups; avoids bogus @gmail user buttons)
    extracted = extract_deep_targets(data, cmd)
    
    # format result as readable field rows instead of raw JSON/code dumps
    formatted_content = format_lookup_result(data, cmd=cmd, display_name=display_name)
    result_html = format_lookup_result_html(data, cmd=cmd)

    # CACHE FOR BUTTONS
    ctx.user_data["last_query"] = text
    ctx.user_data["last_type"] = cmd
    ctx.user_data.pop("last_deep", None)
    if extracted:
        ctx.user_data["last_deep"] = extracted

    # VALIDATION FOR DISPLAY
    valid = is_valid_response(data)
    displayed_credits = u_data['credits'] - 1 if valid else u_data['credits']
    consumption_note = "" if valid else "\n🏮 **NOTE:** *(No credits consumed for this lookup)*"

    result_text, rich_text = build_lookup_result_messages(
        user,
        text,
        display_name,
        formatted_content,
        displayed_credits,
        consumption_note,
        result_html=result_html,
    )

    # Result Buttons (Deep Search + PDF)
    res_kb = result_actions_kb(text, cmd, extracted)

    final_msg = await deliver_lookup_result(ctx, chat_id, sent_msg, result_text, rich_text, res_kb, reply_to)
    success = final_msg is not None

    if final_msg and update.effective_chat.type in ["group", "supergroup"]:
        asyncio.create_task(delete_after_delay(final_msg, 180))
        # Delete user input trigger msg
        try: await update.message.delete()
        except: pass

    # CREDIT DEDUCTION ONLY IF MESSAGE DELIVERED AND DATA IS VALID!
    if success:
        log_search(user.id, user.username, cmd, text)
        if is_valid_response(data):
            decrease_credit(user.id)
            logger.info(f"Credit deducted for {user.id} - Valid lookup: {cmd}")
        else:
            logger.info(f"Credit NOT deducted for {user.id} - No Data/Error result for: {cmd}")

    # Clear lookup mode after execution so the bot doesn't intercept random messages as inputs.
    user_data.pop("mode", None)

# ---------------------------
# 🖼️ IMAGE OSINT HANDLER
# ---------------------------
async def process_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_data = ctx.user_data if isinstance(ctx.user_data, dict) else {}
    if not user or not update.message or not update.message.photo:
        return
    
    # 🚨 ADMIN MEDIA BROADCAST CHECK
    if user_data.get("await_bc") and str(user.id) == str(ADMIN_ID):
        user_data["await_bc"] = False
        all_u = get_all_users()
        sent, failed = 0, 0
        ctx.bot_data["broadcast_running"] = True
        stop_kb = InlineKeyboardMarkup([[InlineKeyboardButton("🛑 Stop Broadcast", callback_data="stop_broadcast")]])
        msg = await update.message.reply_text(f"📡 *Broadcasting Media...*", reply_markup=stop_kb, parse_mode="Markdown")
        
        file_id = update.message.photo[-1].file_id
        caption = update.message.caption or ""

        for u in all_u:
            if not ctx.bot_data.get("broadcast_running", True):
                await msg.edit_text(f"🛑 *Media Broadcast Stopped by Admin!*\nSent: `{sent}` | Failed: `{failed}`", parse_mode="Markdown")
                return
            try:
                await ctx.bot.send_photo(u['user_id'], file_id, caption=caption, parse_mode="Markdown")
                sent += 1
            except: failed += 1
        
        await msg.edit_text(f"✅ *Media Broadcast Done!*\nSent: `{sent}` | Failed: `{failed}`", parse_mode="Markdown")
        return

    # 🛠️ ADMIN HELPER: ECHO FILE ID
    if str(user.id) == str(ADMIN_ID):
        file_id = update.message.photo[-1].file_id
        await update.message.reply_text(f"🖼️ **PHOTO FILE ID:** \n`{file_id}`\n\nCopy this for your .env if needed.", parse_mode="Markdown")

    # Normal OSINT Logic
    photo_file = await update.message.photo[-1].get_file()
    img_bytes = await photo_file.download_as_bytearray()
    
    exif_data = get_exif_data(img_bytes)
    formatted = format_exif(exif_data)
    
    await update.message.reply_text(
        f"🖼️ *IMAGE INTELLIGENCE REPORT*\n\n{formatted}",
        parse_mode="Markdown"
    )

async def get_file_id(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Echoes back the file_id of any video or animation sent by admin."""
    if not update.effective_user or str(update.effective_user.id) != str(ADMIN_ID):
        return
    if not update.message:
        return
    
    file_id = None
    media_type = "MEDIA"
    
    if update.message.animation:
        file_id = update.message.animation.file_id
        media_type = "ANIMATION"
    elif update.message.video:
        file_id = update.message.video.file_id
        media_type = "VIDEO"
    elif update.message.document:
        file_id = update.message.document.file_id
        media_type = "DOCUMENT"

    if file_id:
        await update.message.reply_text(
            f"🏮 **{BOT_DISPLAY_NAME} MEDIA DISCOVERY**\n\n"
            f"Type: `{media_type}`\n"
            f"ID: `{file_id}`\n\n"
            "Copy this ID and paste it in your `.env` for `SEARCH_VIDEO_URL`",
            parse_mode="Markdown"
        )

# ---------------------------
# SLASH COMMAND LOOKUPS (Groups + Private)
# ---------------------------
async def handle_lookup_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """
    Generic handler for OSINT slash commands (/num, /ifsc, etc.)
    Supports both Private and Group chats.
    """
    user = update.effective_user
    message = update.effective_message
    
    # Get command name
    cmd_full = update.message.text.split()[0][1:]
    cmd = cmd_full.split('@')[0].lower()

    # Argument Parsing (Reliable for Groups & Private)
    argument = ""
    if ctx.args:
        argument = " ".join(ctx.args).strip()
    else:
        # Fallback if args missing (some clients/versions issue)
        parts = update.message.text.split(maxsplit=1)
        if len(parts) > 1:
            argument = parts[1].strip()

    if not argument:
        example = COMMAND_USAGE.get(cmd, f"/{cmd} <value>")
        if cmd == "tginfo": example = "/tginfo 12345678"
        err_msg = await message.reply_text(
            f"❌ *Argument Missing!*\n\n"
            f"💡 *Usage:* `{example}`",
            parse_mode="Markdown",
            reply_to_message_id=message.message_id if update.effective_chat.type in ["group", "supergroup"] else None
        )
        if update.effective_chat.type in ["group", "supergroup"]:
            asyncio.create_task(delete_after_delay(err_msg, 60))
            try: await message.delete()
            except: pass
        return

    # join check
    if not await is_joined_all(ctx.bot, user.id):
        join_msg = await message.reply_text(
            "❌ You must join all channels first to use this bot.", 
            reply_markup=await force_join_markup(ctx.bot),
            parse_mode="Markdown",
            reply_to_message_id=message.message_id if update.effective_chat.type in ["group", "supergroup"] else None
        )
        if update.effective_chat.type in ["group", "supergroup"]:
            asyncio.create_task(delete_after_delay(join_msg, 60))
            try: await message.delete()
            except: pass
        return

    # validate format
    if not validate_input(cmd, argument):
        example = COMMAND_USAGE.get(cmd, f"/{cmd} <value>")
        val_msg = await message.reply_text(
            f"❌ *Invalid {cmd.upper()} Format!*\n\n"
            f"💡 *Correct Usage:* `{example}`\n"
            "Please follow the exact format shown above.",
            parse_mode="Markdown",
            reply_to_message_id=message.message_id if update.effective_chat.type in ["group", "supergroup"] else None
        )
        if update.effective_chat.type in ["group", "supergroup"]:
            asyncio.create_task(delete_after_delay(val_msg, 60))
            try: await message.delete()
            except: pass
        return

    # BAN CHECK
    if is_banned(user.id):
        ban_msg = await message.reply_text("🚫 *Access blocked.* You are banned.")
        if update.effective_chat.type in ["group", "supergroup"]:
            asyncio.create_task(delete_after_delay(ban_msg, 60))
            try: await message.delete()
            except: pass
        return

    # MAINTENANCE CHECK
    cfg = get_config()
    if cfg.get("maintenance_mode") and str(user.id) != str(ADMIN_ID):
        return await message.reply_text(f"🚧 *ENGINE MAINTENANCE*\n{BOT_DISPLAY_NAME} is currently being upgraded. Please try again later.\n\n👤 *Your ID:* `{user.id}`", parse_mode="Markdown")

    # API KILL-SWITCH CHECK
    if is_api_disabled(cmd):
        return await message.reply_text(f"🔧 *Maintenance Mode:* {cmd.upper()} lookup is currently disabled.")

    # COOLDOWN CHECK
    rem_time = check_cooldown(user.id)
    if rem_time > 0:
        cd_msg = await message.reply_text(
            f"⏳ *Patience is a virtue.* Please wait {rem_time} seconds...",
            reply_to_message_id=message.message_id if update.effective_chat.type in ["group", "supergroup"] else None
        )
        for i in range(rem_time - 1, 0, -1):
            await asyncio.sleep(1)
            try: await cd_msg.edit_text(f"⏳ *Patience is a virtue.* Please wait {i} seconds...")
            except: break
        await asyncio.sleep(1)
        try: await cd_msg.delete()
        except: pass
        return

    # credits check
    credits = get_user_credits(user.id)
    if credits <= 0:
        depleted_text = depleted_credits_text()
        return await message.reply_text(
            depleted_text, 
            reply_markup=depleted_credits_kb(),
            parse_mode="Markdown",
            reply_to_message_id=message.message_id if update.effective_chat.type in ["group", "supergroup"] else None
        )

    # Search message with animation
    sent_msg = await send_searching_animation(update.effective_chat.id, ctx, message.message_id if update.effective_chat.type in ["group", "supergroup"] else None)

    # Route and Fetch
    endpoint, params, display_name, method = route_lookup(cmd, argument)
    if not endpoint:
        return await sent_msg.edit_text("⚠️ API not configured for this command.")

    data = await fetch_api(endpoint, params, method=method)

    # Check if API actually worked
    if isinstance(data, dict) and data.get("error") not in [None, False, "false", "False", ""]:
        try:
            err_msg = data.get("error", "Unknown API Error")
            await sent_msg.edit_text(f"⚠️ *API Error:* {err_msg}")
        except: 
            await ctx.bot.send_message(update.effective_chat.id, f"⚠️ *API Error:* {data.get('error', 'API Failure')}")
        return
    
    # format result
    # Extra: Auto-extract deep links if any (disabled for number lookups; filters email domains)
    extracted_deep = extract_deep_targets(data, cmd)

    formatted_content = format_lookup_result(data, cmd=cmd, display_name=display_name)
    result_html = format_lookup_result_html(data, cmd=cmd)

    # CACHE FOR BUTTONS (Store full data just in case query is too long)
    ctx.user_data["last_query"] = argument
    ctx.user_data["last_type"] = cmd
    ctx.user_data.pop("last_deep", None)
    if extracted_deep:
        ctx.user_data["last_deep"] = extracted_deep

    # VALIDATION FOR DISPLAY
    valid = is_valid_response(data)
    displayed_credits = credits - 1 if valid else credits
    consumption_note = "" if valid else "\n🏮 **NOTE:** *(No credits consumed for this lookup)*"
    result_text, rich_text = build_lookup_result_messages(
        user,
        argument,
        display_name,
        formatted_content,
        displayed_credits,
        consumption_note,
        result_html=result_html,
    )

    # ADD BUTTONS
    res_kb = result_actions_kb(argument, cmd, extracted_deep)

    final_msg = await deliver_lookup_result(
        ctx,
        update.effective_chat.id,
        sent_msg,
        result_text,
        rich_text,
        res_kb,
        message.message_id if update.effective_chat.type in ["group", "supergroup"] else None,
    )
    delivered = final_msg is not None

    if final_msg and update.effective_chat.type in ["group", "supergroup"]:
        asyncio.create_task(delete_after_delay(final_msg, 180))
        # Delete user command message after 180 seconds as well (matching bot result delay)
        asyncio.create_task(delete_after_delay(message, 180))

    # CREDIT DEDUCTION ONLY ON DELIVERY SUCCESS AND VALID DATA
    if delivered:
        log_search(user.id, user.username, cmd, argument)
        if is_valid_response(data):
            decrease_credit(user.id)
            logger.info(f"Credit deducted for {user.id} (Direct) - Valid lookup: {cmd}")
        else:
            logger.info(f"Credit NOT deducted for {user.id} (Direct) - No Data/Error result for: {cmd}")


async def help_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    help_body = (
        "📱 <b>Mobile:</b> <code>/num 9876543210</code>\n"
        "🎭 <b>Mask Name:</b> <code>/numname 9876543210</code>\n"
        "🇵🇰 <b>Pak Num:</b> <code>/pknum 3359736848</code>\n"
        "👤 <b>FAM Info:</b> <code>/fam official@fam</code>\n"
        "🆔 <b>Aadhaar:</b> <code>/adhar 123456789012</code>\n"
        "👥 <b>Adhar Family:</b> <code>/adhar2family 123456789012</code>\n"
        "💳 <b>PAN Card:</b> <code>/pan ABCDE1234F</code>\n"
        "🏢 <b>GST:</b> <code>/gst 09AAYF1234N1Z2</code>\n"
        "🏦 <b>IFSC:</b> <code>/ifsc SBIN0001234</code>\n"
        "📮 <b>Pincode:</b> <code>/pincode 110001</code>\n"
        "🚗 <b>Vehicle:</b> <code>/rc MH12DE1433</code>\n"
        "🚗 <b>Vehicle Adv:</b> <code>/vnum MH12DE1433</code>\n"
        "🌐 <b>IP Info:</b> <code>/ip 8.8.8.8</code>\n"
        "📞 <b>IMEI:</b> <code>/imei 3578XXXXXXXXXXX</code>\n"
        "📧 <b>Email:</b> <code>/email user@gmail.com</code>\n"
        "📸 <b>Instagram:</b> <code>/insta username</code>\n"
        "🐙 <b>Github:</b> <code>/github username</code>\n"
        "🎮 <b>FreeFire:</b> <code>/ffuid 123456789</code>\n"
    )

    # Dynamic Add-ons
    legacy_cmds = ["num", "gst", "ifsc", "pincode", "adhar", "pan", "rc", "imei", "email", "ip", "insta", "github", "pknum", "numname", "ffuid", "ffbanchk", "fam", "vnum", "vehicle", "adhar2family", "leak"]
    db_apis = get_all_apis()
    dynamic_text = ""
    for api in db_apis:
        if api['cmd'] not in legacy_cmds:
            dynamic_text += f"👁 <b>{api['name']}:</b> <code>/{api['cmd']} &lt;value&gt;</code>\n"

    help_text = (
        f"⚡ <b>WELCOME TO {BOT_DISPLAY_NAME} INTELLIGENCE HUB</b> ⚡\n"
        "________________________________________________\n\n"
        "🔥 <b>NAGI SCAN MODE: ACTIVATED</b>\n"
        "👁️ Structured lookups for focused investigations.\n"
        "This group is your ultimate gateway for:\n"
        "🧠 OSINT Mastery & Digital Intel\n"
        "⚔️ Real-Time Global Data Lookups\n"
        "🕵️ Advanced Ethical Investigations\n"
        "🤖 <b>ACCESS THE ENGINE:</b>\n"
        f"➡️ @{BOT_USERNAME}\n\n"
        "📌 <b>OSINT SLASH COMMANDS:</b>\n"
        f"{help_body}"
        f"{dynamic_text}\n"
        "🏮 <b>GROUP OWNERS:</b> \n"
        "Add this bot to your group for instant lookups! Use the button in the main menu.\n\n"
        "⚠️ <b>SYSTEM RULES:</b>\n"
        "1. No Spamming queries.\n"
        "2. No personal doxxing.\n"
        "3. Stay Ethical | Stay Hidden.\n\n"
        "🔥 <b>One Command -> Truth Revealed</b>\n"
        "________________________________________________"
    )
    help_text = convert_emojis_to_custom(help_text)
    await update.message.reply_text(help_text, parse_mode="HTML", disable_web_page_preview=True)
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log the error and send a message to notify the developer."""
    logger.error("Exception while handling an update", exc_info=context.error)

# ---------------------------
# OSINT X NAGI - END OF HANDLERS
# ---------------------------

# ---------------------------
# End of handlers.py
# NOTE FOR DEPLOY: Make sure main.py registers admin handlers if you want quick admin usage:
# app.add_handler(CommandHandler("admin", admin_panel))
# app.add_handler(CommandHandler("addcredits", addcredits_cmd))
# app.add_handler(CommandHandler("removecredits", removecredits_cmd))
# app.add_handler(CommandHandler("userslist", userslist_cmd))
#
# Also ensure config.py has MAIN_CHANNEL and BACKUP_CHANNEL as usernames (with or without @ is fine).
# The bot must be an admin in those channels to read get_chat_member reliably.
#
# If you still see "old code running" after deploying:
# - Ensure you pushed the changed file and the deploy service used the latest commit
# - Clear any build caches and restart the service
# - Revoke old bot token if you suspect another instance is running with the same token
#
# Good luck — paste this file into repo as handlers.py, update main.py to register admin commands if needed,
# and redeploy. If you want, send me main.py and keyboards.py and I'll produce the exact modified main.py that registers admin handlers.

# ---------------------------
# 🏮 GROUP JOIN GREETER (Greeter Pro)
# ---------------------------
async def welcome_new_member(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """
    Rose-style welcome for groups ONLY.
    """
    if not update.message or not update.message.new_chat_members:
        return

    # Ensure it only triggers in groups
    if update.effective_chat.type not in ["group", "supergroup"]:
        return

    for member in update.message.new_chat_members:
        # User initialization (optional but good for tracking)
        try: create_user(member.id, member.username, member.first_name)
        except: pass
        
        # Dynamic Command Injection for Group Welcome
        legacy_cmds = ["num", "gst", "ifsc", "pincode", "adhar", "pan", "rc", "imei", "email", "ip", "insta", "github", "pknum", "numname", "ffuid", "ffbanchk", "fam", "vnum", "vehicle", "adhar2family", "leak"]
        db_apis = get_all_apis()
        dynamic_rows = []
        for api in db_apis:
            if api['cmd'] not in legacy_cmds:
                dynamic_rows.append(f"<code>/{html_escape(api['cmd'])}</code>")

        mention = f'<a href="tg://user?id={member.id}">{html_escape(member.first_name)}</a>'
        caption = build_welcome_caption_html(
        mention,
        dynamic_addon=" ".join(dynamic_rows),
        name_is_html=True,
    )

        try:
            await ctx.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=GROUP_WELCOME_IMAGE,
                caption=caption,
                parse_mode="HTML",
                reply_to_message_id=update.message.message_id
            )
        except Exception as e:
            err_str = str(e).lower()
            if "not enough rights" in err_str or "forbidden" in err_str or "restricted" in err_str:
                logger.warning(f"Group Greeter photo restricted in chat {update.effective_chat.id}, sending text fallback.")
            else:
                logger.error(f"Group Greeter Error: {e}")
            try:
                await ctx.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=caption,
                    parse_mode="HTML"
                )
            except Exception: pass


async def stop_broadcast_command(update, ctx):
    user_id = update.effective_user.id
    from config import ADMIN_ID
    if str(user_id) != str(ADMIN_ID):
        return
    ctx.bot_data["broadcast_running"] = False
    await update.message.reply_text("🛑 *Broadcast stop signal sent!*", parse_mode="Markdown")

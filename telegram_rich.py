import json
import logging
from dataclasses import dataclass
from typing import Any

import aiohttp

from branding import (
    EMOJI_SYMBOL_IDS,
    ENABLE_BUTTON_STYLES,
    ENABLE_RICH_DRAFTS,
    ENABLE_RICH_MESSAGES,
    clean_button_text,
    infer_button_icon,
    infer_button_style,
)
from config import BOT_TOKEN
from telegram_aesthetic import custom_emoji_html_preserving_tags


logger = logging.getLogger(__name__)

EMOJI_TO_CUSTOM_ID = EMOJI_SYMBOL_IDS


def convert_emojis_to_custom(text: str) -> str:
    """
    Translates standard emojis in any text string to Telegram custom premium <tg-emoji> HTML tags.
    """
    if not text:
        return text
    return custom_emoji_html_preserving_tags(text)

@dataclass
class RawMessageRef:
    bot: Any
    chat_id: int | str
    message_id: int
    caption: str | None = None

    async def delete(self):
        return await self.bot.delete_message(chat_id=self.chat_id, message_id=self.message_id)


def _bot_token(bot: Any) -> str | None:
    return getattr(bot, "token", None) or BOT_TOKEN


def _api_url(bot: Any, method: str) -> str:
    token = _bot_token(bot)
    if not token:
        raise RuntimeError("BOT_TOKEN is required for raw Bot API calls")
    return f"https://api.telegram.org/bot{token}/{method}"


def reply_markup_to_dict(reply_markup: Any) -> dict | None:
    if not reply_markup:
        return None
    if isinstance(reply_markup, dict):
        data = reply_markup
    elif hasattr(reply_markup, "to_dict"):
        data = reply_markup.to_dict()
    else:
        return None
    return apply_button_styles(data)


def apply_button_styles(markup: dict | None) -> dict | None:
    if not markup or not ENABLE_BUTTON_STYLES:
        return markup

    for row in markup.get("inline_keyboard", []):
        for button in row:
            callback = str(button.get("callback_data", ""))
            url = str(button.get("url", ""))
            text = str(button.get("text", ""))
            style = infer_button_style(text, callback_data=callback, url=url)
            emoji_id = infer_button_icon(text, callback_data=callback, url=url, style=style)
            button["text"] = clean_button_text(text)
            button["style"] = style
            button["icon_custom_emoji_id"] = emoji_id

    return markup


async def raw_bot_call(bot: Any, method: str, payload: dict) -> dict:
    async with aiohttp.ClientSession() as session:
        async with session.post(_api_url(bot, method), json=payload, timeout=25) as resp:
            data = await resp.json(content_type=None)
            if not data.get("ok"):
                raise RuntimeError(data.get("description", f"Bot API {method} failed"))
            return data["result"]


async def send_rich_message(
    bot: Any,
    chat_id: int | str,
    rich_message: dict | str,
    reply_markup: Any = None,
    reply_to_message_id: int | None = None,
    **kwargs,
) -> RawMessageRef:
    if isinstance(rich_message, str):
        rich_message = {"markdown": rich_message}
    else:
        rich_message = dict(rich_message)

    # Automatically translate any emojis in rich_message text to premium tags
    for key in ("markdown", "html", "text"):
        if key in rich_message and isinstance(rich_message[key], str):
            val = rich_message[key]
            if "<tg-emoji" not in val:
                rich_message[key] = convert_emojis_to_custom(val)

    payload = {
        "chat_id": chat_id,
        "rich_message": rich_message,
        **kwargs,
    }
    markup = reply_markup_to_dict(reply_markup)
    if markup:
        payload["reply_markup"] = markup
    if reply_to_message_id:
        payload["reply_parameters"] = {"message_id": reply_to_message_id}

    result = await raw_bot_call(bot, "sendRichMessage", payload)
    return RawMessageRef(bot=bot, chat_id=chat_id, message_id=result["message_id"])


async def send_rich_message_draft(
    bot: Any,
    chat_id: int,
    rich_message: dict | str,
    draft_id: int,
    message_thread_id: int | None = None,
) -> bool:
    if not ENABLE_RICH_DRAFTS:
        return False
    if isinstance(rich_message, str):
        rich_message = {"html": rich_message}
    else:
        rich_message = dict(rich_message)

    for key in ("markdown", "html", "text"):
        if key in rich_message and isinstance(rich_message[key], str):
            if "<tg-emoji" not in rich_message[key]:
                rich_message[key] = convert_emojis_to_custom(rich_message[key])

    payload = {
        "chat_id": chat_id,
        "draft_id": max(1, int(draft_id)),
        "rich_message": rich_message,
    }
    if message_thread_id:
        payload["message_thread_id"] = message_thread_id

    try:
        await raw_bot_call(bot, "sendRichMessageDraft", payload)
        return True
    except Exception as exc:
        logger.debug("Rich draft failed: %s", exc)
        return False


async def edit_message_text_with_rich(
    bot: Any,
    chat_id: int | str,
    message_id: int,
    rich_message: dict | str,
    reply_markup: Any = None,
) -> bool:
    if isinstance(rich_message, str):
        rich_message = {"markdown": rich_message}
    else:
        rich_message = dict(rich_message)

    for key in ("markdown", "html", "text"):
        if key in rich_message and isinstance(rich_message[key], str):
            if "<tg-emoji" not in rich_message[key]:
                rich_message[key] = convert_emojis_to_custom(rich_message[key])

    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "rich_message": rich_message,
    }
    markup = reply_markup_to_dict(reply_markup)
    if markup:
        payload["reply_markup"] = markup

    await raw_bot_call(bot, "editMessageText", payload)
    return True


async def send_rich_or_fallback(
    bot: Any,
    chat_id: int | str,
    rich_message: dict | str,
    fallback_text: str,
    reply_markup: Any = None,
    reply_to_message_id: int | None = None,
    parse_mode: str = "Markdown",
    **kwargs,
):
    if ENABLE_RICH_MESSAGES:
        try:
            return await send_rich_message(
                bot,
                chat_id,
                rich_message,
                reply_markup=reply_markup,
                reply_to_message_id=reply_to_message_id,
                **kwargs,
            )
        except Exception as exc:
            logger.warning("Rich message fallback used: %s", exc)

    return await bot.send_message(
        chat_id=chat_id,
        text=fallback_text,
        parse_mode=parse_mode,
        reply_markup=reply_markup,
        reply_to_message_id=reply_to_message_id,
    )


def debug_markup_json(reply_markup: Any) -> str:
    return json.dumps(reply_markup_to_dict(reply_markup), ensure_ascii=False, indent=2)

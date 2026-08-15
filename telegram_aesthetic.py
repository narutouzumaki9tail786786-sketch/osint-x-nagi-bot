import re
from html import escape as html_escape

from telegram.ext import ExtBot

from branding import EMOJI_SYMBOL_IDS


TG_EMOJI_RE = re.compile(r"<tg-emoji\b[^>]*>.*?</tg-emoji>", re.DOTALL)
CODE_FENCE_RE = re.compile(r"```(?:[a-zA-Z0-9_-]+)?\s*\n?([\s\S]*?)```")
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+|tg://user\?id=[^)]+)\)")
EMOJI_SYMBOL_RE = re.compile(
    "|".join(re.escape(symbol) for symbol in sorted(EMOJI_SYMBOL_IDS, key=len, reverse=True))
)


def _protect_existing_custom_emoji(text: str):
    protected = []

    def store(match):
        token = f"\ue100NAGI_EMOJI_{len(protected)}\ue101"
        protected.append((token, match.group(0)))
        return token

    return TG_EMOJI_RE.sub(store, text), protected


def _restore_protected(text: str, protected: list[tuple[str, str]]) -> str:
    for token, value in protected:
        text = text.replace(token, value)
    return text


def custom_emoji_html_preserving_tags(text: str) -> str:
    if not text:
        return text

    text, protected = _protect_existing_custom_emoji(str(text))

    def replace_emoji(match):
        symbol = match.group(0)
        emoji_id = EMOJI_SYMBOL_IDS[symbol]
        return f'<tg-emoji emoji-id="{emoji_id}">{html_escape(symbol)}</tg-emoji>'

    text = EMOJI_SYMBOL_RE.sub(replace_emoji, text)
    return _restore_protected(text, protected)


def _markdownish_to_html(text: str) -> str:
    protected = []

    def store(value: str) -> str:
        token = f"\ue000NAGI_FMT_{len(protected)}\ue001"
        protected.append((token, value))
        return token

    def code_fence(match):
        return store(f"<pre>{html_escape(match.group(1).strip(), quote=False)}</pre>")

    def inline_code(match):
        return store(f"<code>{html_escape(match.group(1), quote=False)}</code>")

    text = CODE_FENCE_RE.sub(code_fence, text)
    text = INLINE_CODE_RE.sub(inline_code, text)
    text = html_escape(text, quote=False)
    text = LINK_RE.sub(r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.+?)\*", r"<b>\1</b>", text)
    text = re.sub(r"__(.+?)__", r"<i>\1</i>", text)

    for token, value in protected:
        text = text.replace(token, value)
    return text


def _has_known_emoji(text: str) -> bool:
    return any(symbol in text for symbol in EMOJI_SYMBOL_IDS)


def normalize_outgoing_text(value, parse_mode=None):
    if not isinstance(value, str) or not value:
        return value, parse_mode

    mode = str(parse_mode or "").lower()
    if "html" in mode:
        return custom_emoji_html_preserving_tags(value), "HTML"

    if "markdown" in mode:
        if not _has_known_emoji(value):
            return value, parse_mode
        return custom_emoji_html_preserving_tags(_markdownish_to_html(value)), "HTML"

    if not _has_known_emoji(value):
        return value, parse_mode
    return custom_emoji_html_preserving_tags(html_escape(value, quote=False)), "HTML"


def _normalize_arg_or_kw(args, kwargs, key: str, index: int):
    args = list(args)
    parse_mode = kwargs.get("parse_mode")

    if key in kwargs:
        kwargs[key], kwargs["parse_mode"] = normalize_outgoing_text(kwargs[key], parse_mode)
    elif len(args) > index:
        args[index], kwargs["parse_mode"] = normalize_outgoing_text(args[index], parse_mode)

    return tuple(args), kwargs


class AestheticExtBot(ExtBot):
    async def send_message(self, *args, **kwargs):
        args, kwargs = _normalize_arg_or_kw(args, kwargs, "text", 1)
        return await super().send_message(*args, **kwargs)

    async def edit_message_text(self, *args, **kwargs):
        args, kwargs = _normalize_arg_or_kw(args, kwargs, "text", 0)
        return await super().edit_message_text(*args, **kwargs)

    async def send_photo(self, *args, **kwargs):
        args, kwargs = _normalize_arg_or_kw(args, kwargs, "caption", 2)
        return await super().send_photo(*args, **kwargs)

    async def send_video(self, *args, **kwargs):
        args, kwargs = _normalize_arg_or_kw(args, kwargs, "caption", 2)
        return await super().send_video(*args, **kwargs)

    async def send_animation(self, *args, **kwargs):
        args, kwargs = _normalize_arg_or_kw(args, kwargs, "caption", 2)
        return await super().send_animation(*args, **kwargs)

    async def send_document(self, *args, **kwargs):
        args, kwargs = _normalize_arg_or_kw(args, kwargs, "caption", 2)
        return await super().send_document(*args, **kwargs)

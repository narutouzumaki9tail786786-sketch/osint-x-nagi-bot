import os
import re
from html import escape as html_escape


BOT_DISPLAY_NAME = os.getenv("BOT_DISPLAY_NAME", "\U0001d64a\U0001d64e\U0001d644\U0001d649\U0001d64f \U0001d653 \U0001d649\U0001d63c\U0001d642\U0001d644")
BOT_USERNAME = os.getenv("BOT_USERNAME", "OsintXNagiBot")
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "LoserNagiOfficial").lstrip("@")
UPI_ID = os.getenv("UPI_ID", "set-your-upi-id@upi")
UPI_NAME = os.getenv("UPI_NAME", "").strip()
BUY_QR_IMAGE = os.getenv("BUY_QR_IMAGE", "").strip().strip('"').strip("'")

ENABLE_RICH_MESSAGES = os.getenv("ENABLE_RICH_MESSAGES", "true").lower() in {"1", "true", "yes", "on"}
ENABLE_RICH_DRAFTS = os.getenv("ENABLE_RICH_DRAFTS", "true").lower() in {"1", "true", "yes", "on"}
ENABLE_BUTTON_STYLES = os.getenv("ENABLE_BUTTON_STYLES", "true").lower() in {"1", "true", "yes", "on"}

CUSTOM_EMOJI_IDS = {
    "global": "6010444527569998716",
    "alert": "6111534227923148536",
    "stats": "6206343625232619150",
    "maintenance": "5388921841685379684",
    "inbox": "5319185587276619437",
    "settings_tool": "6334484253681649254",
    "user": "5886412370347036129",
    "vehicle": "5319071650384209407",
    "help": "5388845245238622191",
    "edit": "6204162490515855272",
    "broadcast": "5780405967527089720",
    "brain": "5237889595894414384",
    "media": "5391099849665949142",
    "battle": "5208944329522948595",
    "diamond": "5328089410963513796",
    "eye": "6037352862751658139",
    "referral": "6034834452843074121",
    "phone": "5974141084572323558",
    "home": "5312486108309757006",
    "pin": "6010270937876797046",
    "github": "5346181118884331907",
    "lookup": "5319156905485024480",
    "game": "5319120041780726017",
    "ff": "6282977584233849215",
    "delete": "6206108815075579644",
    "traffic": "5388862463762513799",
    "group": "6019264401826126681",
    "add": "6206375377925839184",
    "mask": "5426889511495828581",
    "card": "5447453226498552490",
    "satellite": "5388687594169054949",
    "back": "6159071084869066737",
    "lock": "5393302369024882368",
    "rank": "6203984004559936465",
    "note": "5974045315391556490",
    "search_alt": "6010095381088571985",
    "download": "6203886371363364022",
    "next": "6206325217002788818",
    "gift": "6260082616817423138",
    "bot": "6019221082785979793",
    "office": "5391148936847175532",
    "wave": "6095851644468072524",
    "badge": "5407091670766343316",
    "party": "6203974332293586380",
    "idea": "5323743114513373152",
    "down": "6203868508594381101",
    "unlock": "5890882606668452641",
    "image": "5447637214307579793",
    "document": "5447421246172069841",
    "warning": "6010395333014592220",
    "email": "6318685074749392555",
    "success": "6010060634803148161",
    "key": "5445373775132522312",
    "gear": "6010355840790303830",
    "red": "6206448624298104566",
    "lantern": "6334423458419574463",
    "target": "5080113066037741131",
    "mobile": "5388758216316300923",
    "cancel": "6206110936789423908",
    "minus": "6206302088603900186",
    "detective": "5388606496596570774",
    "ban": "6206396878532121864",
    "link": "5447479640547428304",
    "scroll": "6323096332579899122",
    "flash": "5258203794772085854",
    "bank": "6260171930662344012",
    "tool": "5389060311430999304",
    "point": "6203782025132908123",
    "rocket": "6140920041975061182",
    "sparkle": "6010338729640596556",
    "race": "5933847758690587560",
    "money": "6089104607328342288",
    "fire": "6010253654928397236",
    "radar": "5256134032852278918",
    "folder": "6334367610959824701",
    "celebrate": "6206378324273403309",
    "postbox": "5390928098218750001",
    "camera": "5235837920081887219",
    "instagram": "5319160079465857105",
    "security": "6080214566191505147",
    "receipt": "5444856076954520455",
}

EMOJI_SYMBOL_IDS = {
    "\U0001f310": CUSTOM_EMOJI_IDS["global"],
    "\U0001f6a8": CUSTOM_EMOJI_IDS["alert"],
    "\U0001f4ca": CUSTOM_EMOJI_IDS["stats"],
    "\U0001f6a7": CUSTOM_EMOJI_IDS["maintenance"],
    "\U0001f4e9": CUSTOM_EMOJI_IDS["inbox"],
    "\U0001f527": CUSTOM_EMOJI_IDS["settings_tool"],
    "\U0001f464": CUSTOM_EMOJI_IDS["user"],
    "\U0001f697": CUSTOM_EMOJI_IDS["vehicle"],
    "\U0001f4d8": CUSTOM_EMOJI_IDS["help"],
    "\u270f\ufe0f": CUSTOM_EMOJI_IDS["edit"],
    "\U0001f4e2": CUSTOM_EMOJI_IDS["broadcast"],
    "\U0001f9e0": CUSTOM_EMOJI_IDS["brain"],
    "\U0001f3de": CUSTOM_EMOJI_IDS["media"],
    "\u2694\ufe0f": CUSTOM_EMOJI_IDS["battle"],
    "\U0001f4a0": CUSTOM_EMOJI_IDS["diamond"],
    "\U0001f441": CUSTOM_EMOJI_IDS["eye"],
    "\U0001f91d": CUSTOM_EMOJI_IDS["referral"],
    "\U0001f4de": CUSTOM_EMOJI_IDS["phone"],
    "\U0001f3e0": CUSTOM_EMOJI_IDS["home"],
    "\U0001f4cc": CUSTOM_EMOJI_IDS["pin"],
    "\U0001f419": CUSTOM_EMOJI_IDS["github"],
    "\U0001f50d": CUSTOM_EMOJI_IDS["lookup"],
    "\U0001f3ae": CUSTOM_EMOJI_IDS["ff"],
    "\U0001f5d1": CUSTOM_EMOJI_IDS["delete"],
    "\U0001f6a6": CUSTOM_EMOJI_IDS["traffic"],
    "\U0001f465": CUSTOM_EMOJI_IDS["group"],
    "\u2795": CUSTOM_EMOJI_IDS["add"],
    "\U0001f3ad": CUSTOM_EMOJI_IDS["mask"],
    "\U0001f4b3": CUSTOM_EMOJI_IDS["card"],
    "\U0001f6f0": CUSTOM_EMOJI_IDS["satellite"],
    "\U0001f519": CUSTOM_EMOJI_IDS["back"],
    "\U0001f512": CUSTOM_EMOJI_IDS["lock"],
    "\U0001f396": CUSTOM_EMOJI_IDS["rank"],
    "\U0001f4dd": CUSTOM_EMOJI_IDS["note"],
    "\U0001f50e": CUSTOM_EMOJI_IDS["search_alt"],
    "\U0001f4e5": CUSTOM_EMOJI_IDS["download"],
    "\u27a1\ufe0f": CUSTOM_EMOJI_IDS["next"],
    "\U0001f381": CUSTOM_EMOJI_IDS["gift"],
    "\U0001f916": CUSTOM_EMOJI_IDS["bot"],
    "\U0001f3e2": CUSTOM_EMOJI_IDS["office"],
    "\U0001f44b": CUSTOM_EMOJI_IDS["wave"],
    "\U0001f4db": CUSTOM_EMOJI_IDS["badge"],
    "\U0001f38a": CUSTOM_EMOJI_IDS["party"],
    "\U0001f4a1": CUSTOM_EMOJI_IDS["idea"],
    "\U0001f447": CUSTOM_EMOJI_IDS["down"],
    "\U0001f513": CUSTOM_EMOJI_IDS["unlock"],
    "\U0001f5bc": CUSTOM_EMOJI_IDS["image"],
    "\U0001f4c4": CUSTOM_EMOJI_IDS["document"],
    "\u26a0\ufe0f": CUSTOM_EMOJI_IDS["warning"],
    "\U0001f4e7": CUSTOM_EMOJI_IDS["email"],
    "\u2705": CUSTOM_EMOJI_IDS["success"],
    "\U0001f511": CUSTOM_EMOJI_IDS["key"],
    "\u2699\ufe0f": CUSTOM_EMOJI_IDS["gear"],
    "\U0001f534": CUSTOM_EMOJI_IDS["red"],
    "\U0001f7e2": CUSTOM_EMOJI_IDS["success"],
    "\U0001f3ee": CUSTOM_EMOJI_IDS["lantern"],
    "\U0001f3af": CUSTOM_EMOJI_IDS["target"],
    "\U0001f4f1": CUSTOM_EMOJI_IDS["mobile"],
    "\u274c": CUSTOM_EMOJI_IDS["cancel"],
    "\u2796": CUSTOM_EMOJI_IDS["minus"],
    "\U0001f575\ufe0f": CUSTOM_EMOJI_IDS["detective"],
    "\U0001f6ab": CUSTOM_EMOJI_IDS["ban"],
    "\U0001f517": CUSTOM_EMOJI_IDS["link"],
    "\U0001f4dc": CUSTOM_EMOJI_IDS["scroll"],
    "\u26a1\ufe0f": CUSTOM_EMOJI_IDS["flash"],
    "\u26a1": CUSTOM_EMOJI_IDS["flash"],
    "\U0001f3e6": CUSTOM_EMOJI_IDS["bank"],
    "\U0001f6e0": CUSTOM_EMOJI_IDS["tool"],
    "\U0001f449": CUSTOM_EMOJI_IDS["point"],
    "\U0001f680": CUSTOM_EMOJI_IDS["rocket"],
    "\u2728": CUSTOM_EMOJI_IDS["sparkle"],
    "\U0001f3ce": CUSTOM_EMOJI_IDS["race"],
    "\U0001f4b0": CUSTOM_EMOJI_IDS["money"],
    "\U0001f525": CUSTOM_EMOJI_IDS["fire"],
    "\U0001f4e1": CUSTOM_EMOJI_IDS["radar"],
    "\U0001f4c2": CUSTOM_EMOJI_IDS["folder"],
    "\U0001f389": CUSTOM_EMOJI_IDS["celebrate"],
    "\U0001f4ee": CUSTOM_EMOJI_IDS["postbox"],
    "\U0001f4f8": CUSTOM_EMOJI_IDS["instagram"],
    "\U0001f510": CUSTOM_EMOJI_IDS["security"],
    "\U0001f9fe": CUSTOM_EMOJI_IDS["receipt"],
    "\U0001faaa": CUSTOM_EMOJI_IDS["card"],
    "\U0001f194": CUSTOM_EMOJI_IDS["badge"],
    "\U0001f1f5\U0001f1f0": CUSTOM_EMOJI_IDS["phone"],
    "\U0001f1f5": CUSTOM_EMOJI_IDS["phone"],
    "\U0001f1f0": CUSTOM_EMOJI_IDS["phone"],
    "\u23f3": CUSTOM_EMOJI_IDS["warning"],
    "\U0001f4ac": CUSTOM_EMOJI_IDS["inbox"],
    "\U0001f4a5": CUSTOM_EMOJI_IDS["alert"],
    "\U0001f4ce": CUSTOM_EMOJI_IDS["link"],
    "\U0001f4cd": CUSTOM_EMOJI_IDS["pin"],
    "\U0001f537": CUSTOM_EMOJI_IDS["diamond"],
    "\U0001f536": CUSTOM_EMOJI_IDS["diamond"],
    "\u25aa\ufe0f": CUSTOM_EMOJI_IDS["diamond"],
    "\u25ab\ufe0f": CUSTOM_EMOJI_IDS["diamond"],
    "\u2139\ufe0f": CUSTOM_EMOJI_IDS["help"],
    "\u21a9\ufe0f": CUSTOM_EMOJI_IDS["back"],
    "\u2b05\ufe0f": CUSTOM_EMOJI_IDS["back"],
    "\u23ea": CUSTOM_EMOJI_IDS["back"],
    "\u2b50": CUSTOM_EMOJI_IDS["sparkle"],
    "\U0001f3de\ufe0f": CUSTOM_EMOJI_IDS["media"],
    "\U0001f4c5": CUSTOM_EMOJI_IDS["note"],
    "\U0001f5bc\ufe0f": CUSTOM_EMOJI_IDS["image"],
    "\U0001f6e0\ufe0f": CUSTOM_EMOJI_IDS["tool"],
    "1\ufe0f\u20e3": CUSTOM_EMOJI_IDS["pin"],
    "2\ufe0f\u20e3": CUSTOM_EMOJI_IDS["pin"],
    "3\ufe0f\u20e3": CUSTOM_EMOJI_IDS["pin"],
    "\U0001f3ce\ufe0f": CUSTOM_EMOJI_IDS["race"],
    "\U0001f441\ufe0f": CUSTOM_EMOJI_IDS["eye"],
    "\U0001f539": CUSTOM_EMOJI_IDS["diamond"],
    "\U0001f6e1\ufe0f": CUSTOM_EMOJI_IDS["security"],
    "\u2699": CUSTOM_EMOJI_IDS["gear"],
    "\u26fd": CUSTOM_EMOJI_IDS["vehicle"],
    "\u270f": CUSTOM_EMOJI_IDS["edit"],
    "\U0001f343": CUSTOM_EMOJI_IDS["success"],
    "\U0001f3d9\ufe0f": CUSTOM_EMOJI_IDS["office"],
    "\U0001f3f7\ufe0f": CUSTOM_EMOJI_IDS["badge"],
    "\U0001f451": CUSTOM_EMOJI_IDS["rank"],
    "\U0001f474": CUSTOM_EMOJI_IDS["user"],
    "\U0001f4a8": CUSTOM_EMOJI_IDS["flash"],
    "\U0001f4aa": CUSTOM_EMOJI_IDS["rank"],
    "\U0001f4e4": CUSTOM_EMOJI_IDS["download"],
    "\U0001f552": CUSTOM_EMOJI_IDS["note"],
    "\U0001f5e1\ufe0f": CUSTOM_EMOJI_IDS["battle"],
    "\U0001f6d1": CUSTOM_EMOJI_IDS["red"],
}

BUTTON_CUSTOM_EMOJI_MAIN = os.getenv("BUTTON_CUSTOM_EMOJI_MAIN", CUSTOM_EMOJI_IDS["lookup"])
BUTTON_CUSTOM_EMOJI_BUY = os.getenv("BUTTON_CUSTOM_EMOJI_BUY", CUSTOM_EMOJI_IDS["money"])
BUTTON_CUSTOM_EMOJI_ADMIN = os.getenv("BUTTON_CUSTOM_EMOJI_ADMIN", CUSTOM_EMOJI_IDS["tool"])
BUTTON_CUSTOM_EMOJI_DELETE = os.getenv("BUTTON_CUSTOM_EMOJI_DELETE", CUSTOM_EMOJI_IDS["delete"])


def custom_emoji_id(key: str, default: str = "lookup") -> str:
    return CUSTOM_EMOJI_IDS.get(key, CUSTOM_EMOJI_IDS.get(default, BUTTON_CUSTOM_EMOJI_MAIN))


CUSTOM_EMOJI_FALLBACKS = {
    "global": "\U0001f310",
    "alert": "\U0001f6a8",
    "stats": "\U0001f4ca",
    "maintenance": "\U0001f6a7",
    "inbox": "\U0001f4e9",
    "user": "\U0001f464",
    "vehicle": "\U0001f697",
    "help": "\U0001f4d8",
    "broadcast": "\U0001f4e2",
    "brain": "\U0001f9e0",
    "diamond": "\U0001f4a0",
    "eye": "\U0001f441",
    "referral": "\U0001f91d",
    "home": "\U0001f3e0",
    "github": "\U0001f419",
    "lookup": "\U0001f50d",
    "game": "\U0001f3ae",
    "ff": "\U0001f3ae",
    "delete": "\U0001f5d1",
    "traffic": "\U0001f6a6",
    "group": "\U0001f465",
    "add": "\u2795",
    "mask": "\U0001f3ad",
    "card": "\U0001f4b3",
    "back": "\U0001f519",
    "rank": "\U0001f396",
    "note": "\U0001f4dd",
    "download": "\U0001f4e5",
    "gift": "\U0001f381",
    "bot": "\U0001f916",
    "office": "\U0001f3e2",
    "idea": "\U0001f4a1",
    "document": "\U0001f4c4",
    "warning": "\u26a0\ufe0f",
    "email": "\U0001f4e7",
    "success": "\u2705",
    "gear": "\u2699\ufe0f",
    "red": "\U0001f534",
    "target": "\U0001f3af",
    "mobile": "\U0001f4f1",
    "cancel": "\u274c",
    "minus": "\u2796",
    "ban": "\U0001f6ab",
    "link": "\U0001f517",
    "scroll": "\U0001f4dc",
    "flash": "\u26a1",
    "bank": "\U0001f3e6",
    "tool": "\U0001f6e0",
    "rocket": "\U0001f680",
    "sparkle": "\u2728",
    "money": "\U0001f4b0",
    "fire": "\U0001f525",
    "radar": "\U0001f4e1",
    "folder": "\U0001f4c2",
    "celebrate": "\U0001f389",
    "postbox": "\U0001f4ee",
    "camera": "\U0001f4f8",
    "instagram": "\U0001f4f8",
    "security": "\U0001f510",
    "receipt": "\U0001f9fe",
}


def custom_emoji_html(key: str, fallback: str | None = None) -> str:
    fallback = fallback or CUSTOM_EMOJI_FALLBACKS.get(key, CUSTOM_EMOJI_FALLBACKS["lookup"])
    return f'<tg-emoji emoji-id="{custom_emoji_id(key)}">{html_escape(fallback)}</tg-emoji>'


def custom_emojis_html(text: str) -> str:
    if not text:
        return text

    result = html_escape(str(text), quote=False)
    for symbol, emoji_id in sorted(EMOJI_SYMBOL_IDS.items(), key=lambda item: len(item[0]), reverse=True):
        result = result.replace(
            html_escape(symbol, quote=False),
            f'<tg-emoji emoji-id="{emoji_id}">{html_escape(symbol, quote=False)}</tg-emoji>',
        )
    return result


BUTTON_ICON_PREFIXES = sorted(
    set(EMOJI_SYMBOL_IDS.keys()) | {"🇵🇰", "🆔", "🏎️", "🏞️", "🟢", "⭐", "1️⃣", "2️⃣", "3️⃣"},
    key=len,
    reverse=True,
)


def clean_button_text(text: str) -> str:
    cleaned = str(text or "").strip()
    changed = True
    while changed:
        changed = False
        for prefix in BUTTON_ICON_PREFIXES:
            if cleaned.startswith(prefix):
                cleaned = cleaned[len(prefix):].strip()
                changed = True
                break
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or str(text or "").strip()


def infer_button_style(text: str = "", callback_data: str = "", url: str = "") -> str:
    token = f"{text} {callback_data} {url}".lower()

    danger_tokens = [
        "delete", "del_", "remove", "rem_", "ban", "close", "cancel",
        "kill", "danger", "block", "disabled", "off", "❌", "🗑", "🚫",
    ]
    success_tokens = [
        "buy", "credit", "pack", "daily", "bonus", "earn", "add", "verify",
        "joined", "unban", "generate", "pdf", "download", "confirm", "success",
        "stars", "upi", "➕", "✅", "🎁", "💰",
    ]
    secondary_tokens = ["back", "return", "copy", "tap", "help", "guide", "🔙", "📘"]
    admin_tokens = ["admin", "manage", "settings", "toggle", "api_", "stats", "broadcast"]

    if any(item in token for item in danger_tokens):
        return "danger"
    if any(item in token for item in success_tokens):
        return "success"
    if any(item in token for item in admin_tokens):
        return "primary"
    if any(item in token for item in secondary_tokens):
        return "primary"
    return "primary"


def infer_button_icon(text: str = "", callback_data: str = "", url: str = "", style: str | None = None) -> str:
    token = f"{text} {callback_data} {url}".lower()

    for symbol, emoji_id in EMOJI_SYMBOL_IDS.items():
        if symbol and symbol in str(text):
            return emoji_id

    if re.search(r"(?<![a-z0-9])(ff(uid|ban|banchk)?|ff\s+scan|free\s*fire)(?![a-z0-9])", token):
        return custom_emoji_id("ff")

    rules = [
        (("help", "guide"), "help"),
        (("balance", "my balance"), "card"),
        (("mobile", "phone", "num", "number"), "mobile"),
        (("gst", "company", "office"), "office"),
        (("ifsc", "bank"), "bank"),
        (("pincode", "pin", "post"), "postbox"),
        (("aadhaar", "adhar"), "user"),
        (("pan", "card"), "card"),
        (("vehicle", "vnum", "rc", "car"), "vehicle"),
        (("imei", "receipt"), "receipt"),
        (("email", "mail"), "email"),
        (("ip", "global"), "global"),
        (("insta", "instagram"), "instagram"),
        (("github", "git"), "github"),
        (("pak", "pknum"), "phone"),
        (("name", "mask"), "mask"),
        (("fam", "group", "referral", "friend"), "group"),
        (("upi", "screenshot", "proof", "support"), "inbox"),
        (("buy", "credit", "stars", "money", "pack"), "money"),
        (("daily", "bonus", "gift"), "gift"),
        (("verify", "joined", "success", "confirm", "unban"), "success"),
        (("add me to group", "startgroup"), "group"),
        (("add", "plus", "new"), "add"),
        (("remove", "minus", "rem_"), "minus"),
        (("delete", "del_", "trash"), "delete"),
        (("ban", "block"), "ban"),
        (("back", "return"), "back"),
        (("stats", "real-time"), "stats"),
        (("channel", "broadcast"), "broadcast"),
        (("user", "profile"), "user"),
        (("admin", "manage", "api", "tool"), "tool"),
        (("settings", "gear"), "gear"),
        (("search", "lookup", "try"), "lookup"),
        (("pdf", "report", "document"), "document"),
        (("link", "url"), "link"),
        (("close", "cancel"), "cancel"),
        (("maintenance", "warn"), "warning"),
        (("media", "image"), "image"),
        (("home", "hub"), "home"),
    ]

    for needles, key in rules:
        if any(needle in token for needle in needles):
            return custom_emoji_id(key)

    if style == "success":
        return custom_emoji_id("success")
    if style == "danger":
        return custom_emoji_id("delete")
    if style == "secondary":
        return custom_emoji_id("back")
    return custom_emoji_id("lookup")

DEFAULT_CREDIT_PACKS = [
    {
        "id": "starter",
        "name": "Starter Scan",
        "credits": 25,
        "inr": 99,
        "stars": 120,
        "enabled": True,
    },
    {
        "id": "pro",
        "name": "Pro Intel",
        "credits": 60,
        "inr": 199,
        "stars": 250,
        "enabled": True,
    },
    {
        "id": "elite",
        "name": "Elite Ops",
        "credits": 150,
        "inr": 399,
        "stars": 500,
        "enabled": True,
    },
    {
        "id": "unlimited",
        "name": "Unlimited NAGI",
        "credits": 999999,
        "inr": 999,
        "stars": 1200,
        "enabled": True,
        "is_unlimited": True,
    },
]


def support_url() -> str:
    return f"https://t.me/{SUPPORT_USERNAME}" if SUPPORT_USERNAME else "https://t.me/"


def pack_credits_label(pack: dict) -> str:
    return "Unlimited" if pack.get("is_unlimited") else str(pack["credits"])


def pack_title(pack: dict) -> str:
    return f"{pack['name']} - {pack_credits_label(pack)} credits"


def pack_button_label(pack: dict) -> str:
    return f"{pack['name']} - {pack_credits_label(pack)} Cr - {pack['stars']} Stars"


def upi_pack_button_label(pack: dict) -> str:
    return f"{pack['name']} - {pack_credits_label(pack)} Cr - Rs {pack['inr']}"


def buy_store_text(packs: list[dict]) -> str:
    rows = []
    for pack in packs:
        if not pack.get("enabled", True):
            continue
        rows.append(
            f"• *{pack['name']}* — `{pack_credits_label(pack)}` credits | ⭐ `{pack['stars']}` Stars | ₹`{pack['inr']}`"
        )

    rows_text = "\n".join(rows) if rows else "No active packs configured."
    return (
        f"💳 *{BOT_DISPLAY_NAME} CREDIT STORE*\n\n"
        "Telegram Stars are the fastest recharge path. UPI screenshot approval is still available for Indian users.\n\n"
        f"{rows_text}\n\n"
        + (f"UPI name: `{UPI_NAME}`\n" if UPI_NAME else "")
        + f"UPI fallback: `{UPI_ID}`\n"
        + f"Payment proof: @{SUPPORT_USERNAME}"
    )


def buy_store_html(packs: list[dict]) -> str:
    return (
        f"{custom_emoji_html('card', '💳')} <b>{html_escape(BOT_DISPLAY_NAME)} Credit Store</b>\n"
        f"{custom_emoji_html('flash')} Select a payment method below.\n\n"
        f"{custom_emoji_html('money')} <b>Telegram Stars</b>\n"
        "Instant invoice recharge inside Telegram.\n\n"
        f"{custom_emoji_html('bank')} <b>UPI / QR</b>\n"
        "Manual proof approval through support."
    )


def buy_store_rich_markdown(packs: list[dict]) -> str:
    return (
        f"# 💳 {BOT_DISPLAY_NAME} Credit Store\n\n"
        "| Method | Delivery | Proof |\n"
        "| --- | --- | --- |\n"
        "| Telegram Stars | Instant invoice | Not required |\n"
        "| UPI / QR | Manual approval | Screenshot required |\n"
    )


def stars_store_html(packs: list[dict]) -> str:
    rows = []
    for pack in packs:
        if not pack.get("enabled", True):
            continue
        rows.append(
            f"{custom_emoji_html('money')} <b>{html_escape(pack['name'])}</b>\n"
            f"   <code>{html_escape(pack_credits_label(pack))}</code> Cr  |  "
            f"<code>{pack['stars']}</code> Stars"
        )

    rows_text = "\n".join(rows) if rows else "No active packs configured."
    return (
        f"{custom_emoji_html('money')} <b>Telegram Stars Packs</b>\n"
        f"{custom_emoji_html('flash')} Instant recharge after payment.\n\n"
        f"{rows_text}"
    )


def stars_store_rich_markdown(packs: list[dict]) -> str:
    rows = ["| Pack | Credits | Stars |", "| --- | ---: | ---: |"]
    for pack in packs:
        if pack.get("enabled", True):
            rows.append(f"| {pack['name']} | {pack_credits_label(pack)} | {pack['stars']} |")

    return (
        f"# ⭐ {BOT_DISPLAY_NAME} Stars Packs\n\n"
        "Choose a pack below. Telegram Stars invoices recharge instantly.\n\n"
        + "\n".join(rows)
    )


def upi_store_html(packs: list[dict]) -> str:
    rows = []
    for pack in packs:
        if not pack.get("enabled", True):
            continue
        rows.append(
            f"{custom_emoji_html('bank')} <b>{html_escape(pack['name'])}</b>\n"
            f"   <code>{html_escape(pack_credits_label(pack))}</code> Cr  |  Rs <code>{pack['inr']}</code>"
        )

    rows_text = "\n".join(rows) if rows else "No active packs configured."
    return (
        f"{custom_emoji_html('bank')} <b>UPI / QR Recharge</b>\n"
        "Send payment, then share screenshot with support.\n\n"
        f"{rows_text}\n\n"
        + (f"{custom_emoji_html('user')} <b>Name:</b> {html_escape(UPI_NAME)}\n" if UPI_NAME else "")
        + f"{custom_emoji_html('bank')} <b>UPI:</b> <code>{html_escape(UPI_ID)}</code>\n"
        + f"{custom_emoji_html('inbox')} <b>Support:</b> @{html_escape(SUPPORT_USERNAME)}"
    )


def depleted_credits_text() -> str:
    return (
        "❌ *Credits depleted!*\n\n"
        f"{BOT_DISPLAY_NAME} needs credits for new lookups.\n\n"
        "💡 *Recharge options:*\n"
        "🤝 Referral bonus\n"
        "🎁 Daily free credit\n"
        "⭐ Telegram Stars instant recharge\n"
        "💳 UPI screenshot fallback"
    )

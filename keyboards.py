from telegram import InlineKeyboardMarkup, InlineKeyboardButton as TelegramInlineKeyboardButton
from urllib.parse import quote
from config import (
    BOT_USERNAME,
    MAIN_CHANNEL,
    BACKUP_CHANNEL,
    HUB_CHANNEL,
    PRIVATE_CHANNEL,
    PRIVATE_CHANNEL_INVITE,
)
from branding import (
    ENABLE_BUTTON_STYLES,
    clean_button_text,
    custom_emoji_id,
    infer_button_icon,
    infer_button_style,
    pack_button_label,
    upi_pack_button_label,
    support_url,
)


def styled_button(text, *, style=None, icon_custom_emoji_id=None, **kwargs):
    raw_text = str(text)
    suppress_icon = icon_custom_emoji_id is False
    if ENABLE_BUTTON_STYLES:
        style = style or infer_button_style(
            raw_text,
            callback_data=kwargs.get("callback_data", ""),
            url=kwargs.get("url", ""),
        )
        if suppress_icon:
            icon_custom_emoji_id = None
        else:
            icon_custom_emoji_id = icon_custom_emoji_id or infer_button_icon(
                raw_text,
                callback_data=kwargs.get("callback_data", ""),
                url=kwargs.get("url", ""),
                style=style,
            )
    else:
        style = None
        icon_custom_emoji_id = None

    return TelegramInlineKeyboardButton(
        clean_button_text(raw_text),
        style=style,
        icon_custom_emoji_id=icon_custom_emoji_id or None,
        **kwargs,
    )


InlineKeyboardButton = styled_button

# ===============================================================
# 🔐 CHANNEL JOIN KEYBOARD  (Private = only button, NO check)
# ===============================================================
def _channel_url(channel_id, explicit_url=None, private_invite_url=None):
    if explicit_url:
        return explicit_url

    channel_id = str(channel_id or "").strip()
    if not channel_id:
        return support_url()
    if channel_id.startswith("-"):
        return private_invite_url or PRIVATE_CHANNEL_INVITE or ""
    return f"https://t.me/{channel_id.replace('@', '')}"


def _default_join_channels(private_invite_url=None):
    channels = [
        {
            "name": "OSINT X NAGI HUB",
            "channel_id": MAIN_CHANNEL,
            "url": _channel_url(MAIN_CHANNEL),
            "is_force": True,
            "type": "public",
            "icon": "home",
        },
        {
            "name": "OSINT X NAGI",
            "channel_id": BACKUP_CHANNEL,
            "url": _channel_url(BACKUP_CHANNEL),
            "is_force": True,
            "type": "public",
            "icon": "radar",
        },
        {
            "name": "ABDUL BOTZ OFFICIAL",
            "channel_id": HUB_CHANNEL,
            "url": _channel_url(HUB_CHANNEL),
            "is_force": True,
            "type": "public",
            "icon": "broadcast",
        },
        {
            "name": "PRIVATE INTEL CHANNEL",
            "channel_id": PRIVATE_CHANNEL,
            "url": _channel_url(PRIVATE_CHANNEL, private_invite_url=private_invite_url),
            "is_force": True,
            "type": "private",
            "icon": "lock",
        },
    ]
    return [channel for channel in channels if str(channel.get("channel_id") or "").strip()]


def join_channels_kb(channels_list=None, private_invite_url=None):
    kb = []

    seen = set()
    for ch in _default_join_channels(private_invite_url) + list(channels_list or []):
        channel_id = str(ch.get("channel_id") or "").strip()
        url = _channel_url(channel_id, ch.get("url"), private_invite_url=private_invite_url)
        dedupe_key = channel_id or url
        if not dedupe_key or dedupe_key in seen or not url:
            continue
        seen.add(dedupe_key)

        name = str(ch.get("name") or "JOIN CHANNEL").upper()
        if ch.get("type") == "private_no_force":
            btn_text = f"PRIVATE ACCESS: {name}"
        elif ch.get("is_force", True):
            btn_text = f"JOIN {name}"
        else:
            btn_text = f"OPEN {name}"

        style = "primary"
        icon_key = ch.get("icon") or ("lock" if channel_id.startswith("-") else "broadcast")
        kb.append([
            InlineKeyboardButton(
                btn_text,
                url=url,
                style=style,
                icon_custom_emoji_id=custom_emoji_id(icon_key),
            )
        ])

    kb.append([
        InlineKeyboardButton(
            "I HAVE JOINED ALL CHANNELS",
            callback_data="verify_join",
            style="success",
            icon_custom_emoji_id=custom_emoji_id("success"),
        )
    ])
    return InlineKeyboardMarkup(kb)
# ===============================================================
# 🏠 MAIN MENU BUTTONS
# ===============================================================
def main_menu_kb(bot_username=BOT_USERNAME):
    return InlineKeyboardMarkup([
        [
            styled_button("Scan", callback_data="lookup_options", style="primary", icon_custom_emoji_id=custom_emoji_id("lookup")),
            styled_button("Balance", callback_data="my_balance", style="primary", icon_custom_emoji_id=custom_emoji_id("card"))
        ],
        [
            styled_button("Refer", callback_data="referral_menu", style="primary", icon_custom_emoji_id=custom_emoji_id("group")),
            styled_button("Credits", callback_data="buy_credits", style="success", icon_custom_emoji_id=custom_emoji_id("money"))
        ],
        [styled_button("Daily", callback_data="daily_bonus", style="success", icon_custom_emoji_id=custom_emoji_id("gift"))],
        [styled_button("Add Group", url=f"https://t.me/{bot_username}?startgroup=true", style="primary", icon_custom_emoji_id=custom_emoji_id("add"))],
        [styled_button("Guide", callback_data="help_guide", style="primary", icon_custom_emoji_id=custom_emoji_id("help"))]
    ])

# ===============================================================
# 👥 REFERRAL MENU
# ===============================================================
def referral_menu_kb(ref_link):
    share_url = (
        "https://t.me/share/url?"
        f"url={quote(ref_link, safe='')}&"
        f"text={quote('Join OSINT X NAGI and claim intel credits.', safe='')}"
    )
    return InlineKeyboardMarkup([
        [styled_button("Share Invite", url=share_url, style="success", icon_custom_emoji_id=custom_emoji_id("referral"))],
        [styled_button("Back", callback_data="back_home", style="primary", icon_custom_emoji_id=custom_emoji_id("back"))]
    ])


# ===============================================================
# 💳 BALANCE PANEL
# ===============================================================
def balance_menu_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 BUY CREDITS", callback_data="buy_credits")],
        [InlineKeyboardButton("👥 EARN CREDITS", callback_data="referral_menu")],
        [InlineKeyboardButton("🔙 BACK", callback_data="back_home")]
    ])


# ===============================================================
# 💰 BUY CREDITS PANEL
# ===============================================================
def buy_credits_kb():
    return payment_methods_kb()


def payment_methods_kb():
    return InlineKeyboardMarkup([
        [styled_button("Telegram Stars", callback_data="pay_stars", style="success", icon_custom_emoji_id=custom_emoji_id("money"))],
        [styled_button("UPI / QR", callback_data="pay_upi", style="primary", icon_custom_emoji_id=custom_emoji_id("bank"))],
        [styled_button("Back", callback_data="back_home", style="primary", icon_custom_emoji_id=custom_emoji_id("back"))],
    ])


def stars_packs_kb():
    from database import get_credit_packs

    rows = []
    for pack in get_credit_packs():
        rows.append([styled_button(pack_button_label(pack), callback_data=f"buy_pack_{pack['id']}", style="success", icon_custom_emoji_id=custom_emoji_id("money"))])
    rows.append([styled_button("Payment Methods", callback_data="buy_credits", style="primary", icon_custom_emoji_id=custom_emoji_id("back"))])
    return InlineKeyboardMarkup(rows)


def upi_payment_kb():
    from database import get_credit_packs

    rows = []
    for pack in get_credit_packs():
        rows.append([styled_button(upi_pack_button_label(pack), url=support_url(), style="primary", icon_custom_emoji_id=custom_emoji_id("bank"))])
    rows.append([styled_button("Send Screenshot", url=support_url(), style="success", icon_custom_emoji_id=custom_emoji_id("inbox"))])
    rows.append([styled_button("Payment Methods", callback_data="buy_credits", style="primary", icon_custom_emoji_id=custom_emoji_id("back"))])
    return InlineKeyboardMarkup(rows)


# ===============================================================
# 🔍 LOOKUP OPTIONS (HYBRID DYNAMIC ENGINE)
# ===============================================================
from database import get_all_apis

def lookup_options_kb():
    # 1. Core lookup deck. Keep labels short so Telegram buttons stay clean.
    core_kb = [
        [
            styled_button("Mobile", callback_data="mobile_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("mobile")),
            styled_button("GST", callback_data="gst_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("office"))
        ],
        [
            styled_button("IFSC", callback_data="ifsc_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("bank")),
            styled_button("Pincode", callback_data="pincode_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("postbox"))
        ],
        [
            styled_button("Aadhaar", callback_data="aadhaar_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("badge")),
            styled_button("PAN", callback_data="pan_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("card"))
        ],
        [
            styled_button("Vehicle", callback_data="vehicle_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("vehicle")),
            styled_button("IMEI", callback_data="imei_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("receipt"))
        ],
        [
            styled_button("Email", callback_data="email_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("email")),
            styled_button("IP", callback_data="ip_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("global"))
        ],
        [
            styled_button("Insta", callback_data="insta_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("instagram")),
            styled_button("GitHub", callback_data="github_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("github"))
        ],
        [
            styled_button("Pak Num", callback_data="pknum_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("phone")),
            styled_button("Name", callback_data="numname_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("user"))
        ],
        [
            styled_button("FF Info", callback_data="ffuid_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("ff")),
            styled_button("FF Ban", callback_data="ffbanchk_lookup", style="danger", icon_custom_emoji_id=custom_emoji_id("ban"))
        ],
        [
            styled_button("FAM", callback_data="fam_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("group")),
            styled_button("Adv RC", callback_data="vnum_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("vehicle"))
        ],
        [
            styled_button("Aadhaar Family", callback_data="adhar2family_lookup", style="primary", icon_custom_emoji_id=custom_emoji_id("group"))
        ]
    ]

    # 2. DYNAMIC BUTTONS (ANY NEW API ADDED BY ADMIN)
    # Get all DB APIs and filter out ones already in core set
    legacy_cmds = ["num", "gst", "ifsc", "pincode", "adhar", "pan", "rc", "imei", "email", "ip", "insta", "github", "pknum", "numname", "ffuid", "ffbanchk", "fam", "vnum", "vehicle", "adhar2family"]
    db_apis = get_all_apis()
    dynamic_btns = []
    
    for api in db_apis:
        if api['cmd'] not in legacy_cmds:
            dynamic_btns.append(styled_button(str(api['name']).title(), callback_data=f"dblookup_{api['cmd']}", style="primary", icon_custom_emoji_id=custom_emoji_id("eye")))

    # Chunk dynamic buttons into rows of 2
    for i in range(0, len(dynamic_btns), 2):
        core_kb.append(dynamic_btns[i:i+2])

    core_kb.append([styled_button("Back", callback_data="back_home", style="primary", icon_custom_emoji_id=custom_emoji_id("back"))])
    return InlineKeyboardMarkup(core_kb)



# ===============================================================
# 🔙 QUICK SEARCH BACK
# ===============================================================
def quick_back_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔍 TRY NOW", callback_data="lookup_options")],
        [InlineKeyboardButton("🔙 BACK", callback_data="back_home")]
    ])


# ===============================================================
# ✏ ASK INPUT BUTTON
# ===============================================================
def ask_input_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔙 BACK", callback_data="lookup_options")]
    ])

# ===============================================================
# 🔧 ADMIN PANELS
# ===============================================================

def admin_main_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 REAL-TIME STATS", callback_data="admin_stats")],
        [InlineKeyboardButton("📢 CHANNEL MANAGE", callback_data="admin_channels")],
        [InlineKeyboardButton("👤 USER MANAGE", callback_data="admin_user_manage")],
        [InlineKeyboardButton("📢 BROADCAST", callback_data="admin_broadcast")],
        [InlineKeyboardButton("🚦 API KILL-SWITCH", callback_data="admin_apis")],
        [InlineKeyboardButton("🛠 API MANAGEMENT", callback_data="admin_api_manage")],
        [InlineKeyboardButton("⚙️ SETTINGS", callback_data="admin_settings")],
        [InlineKeyboardButton("❌ CLOSE MENU", callback_data="close_admin")]
    ])

def admin_channels_kb(channels):
    kb = []
    # Add Button
    kb.append([InlineKeyboardButton("➕ ADD NEW CHANNEL", callback_data="add_channel_wiz")])
    
    # List Channels (Using Index to avoid 64-byte limit)
    for i, ch in enumerate(channels):
        status = "🔴 FORCE" if ch.get("is_force") else "🟢 OPTIONAL"
        if ch.get("type") == "private":
            status += " (PVT)"
        
        lbl = f"{status} | {ch.get('name')}"
        kb.append([InlineKeyboardButton(lbl, callback_data=f"del_ch_idx_{i}")])

    kb.append([InlineKeyboardButton("🔙 BACK", callback_data="admin_home")])
    return InlineKeyboardMarkup(kb)

def admin_api_manage_kb(apis):
    # apis is a list of dicts from database
    kb = []
    # Row for Adding
    kb.append([InlineKeyboardButton("➕ ADD NEW API", callback_data="api_add_new")])
    
    # List of existing apis in rows of 2 (Using Index for safety)
    for i in range(0, len(apis), 2):
        row = []
        for j, api in enumerate(apis[i:i+2]):
            idx = i + j
            row.append(InlineKeyboardButton(f"📝 {api['cmd'].upper()}", callback_data=f"api_edit_idx_{idx}"))
        kb.append(row)
        
    kb.append([InlineKeyboardButton("🔙 BACK", callback_data="admin_home")])
    return InlineKeyboardMarkup(kb)

def api_edit_kb(idx):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔗 CHANGE URL", callback_data=f"api_churl_idx_{idx}"),
            InlineKeyboardButton("📛 CHANGE NAME", callback_data=f"api_chname_idx_{idx}")
        ],
        [styled_button("DELETE API", callback_data=f"api_del_idx_{idx}", style="danger", icon_custom_emoji_id=custom_emoji_id("delete"))],
        [InlineKeyboardButton("🔙 BACK", callback_data="admin_api_manage")]
    ])

def admin_user_kb(target_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("➕ ADD 10", callback_data=f"adm_add_10_{target_id}"),
            InlineKeyboardButton("➖ REM 10", callback_data=f"adm_rem_10_{target_id}")
        ],
        [
            InlineKeyboardButton("➕ ADD 50", callback_data=f"adm_add_50_{target_id}"),
            InlineKeyboardButton("➕ ADD 100", callback_data=f"adm_add_100_{target_id}")
        ],
        [
            styled_button("BAN USER", callback_data=f"adm_ban_{target_id}", style="danger", icon_custom_emoji_id=custom_emoji_id("ban")),
            styled_button("UNBAN", callback_data=f"adm_unban_{target_id}", style="success", icon_custom_emoji_id=custom_emoji_id("success"))
        ],
        [InlineKeyboardButton("🔙 BACK", callback_data="admin_user_manage")]
    ])

def api_status_kb(disabled_list):
    # Mapping display to command
    apis = ["num", "gst", "ifsc", "pincode", "adhar", "pan", "rc", "imei", "email", "ip", "insta", "github", "pknum", "ffuid", "ffbanchk", "fam", "vnum"]
    kb = []
    
    # Chunk into rows of 2
    for i in range(0, len(apis), 2):
        row = []
        for cmd in apis[i:i+2]:
            status = "🔴" if cmd in disabled_list else "🟢"
            row.append(InlineKeyboardButton(f"{status} {cmd.upper()}", callback_data=f"toggle_api_{cmd}"))
        kb.append(row)
    
    kb.append([InlineKeyboardButton("🔙 BACK", callback_data="admin_home")])
    return InlineKeyboardMarkup(kb)

def admin_broadcast_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 TEXT ONLY", callback_data="bc_text")],
        [InlineKeyboardButton("🏞️ TEXT + MEDIA", callback_data="bc_media")],
        [InlineKeyboardButton("🔙 BACK", callback_data="admin_home")]
    ])

def admin_settings_kb(cfg):
    m_status = "🔴 ON" if cfg.get("maintenance_mode") else "🟢 OFF"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🛠 MAINTENANCE: {m_status}", callback_data="toggle_maint")],
        [InlineKeyboardButton(f"🏮 REF REWARD: {cfg.get('ref_reward')} Credits", callback_data="change_ref_reward")],
        [InlineKeyboardButton("🔙 BACK", callback_data="admin_home")]
    ])

# ===============================================================
# 🌐 RESULT ACTION BUTTONS (Deep Search / PDF)
# ===============================================================

NO_DEEP_ACTION_LOOKUPS = {"num", "mobile", "numname", "pknum"}


def result_actions_kb(query, lookup_type, extracted_data=None):
    kb = []
    
    # Telegram callback_data limit is 64 bytes.
    # We use 'LAST' if the query is too long (> 40 chars to be safe)
    safe_query = query
    if len(str(query)) > 40:
        safe_query = "LAST"

    extracted_data = extracted_data or {}
    allow_deep_actions = str(lookup_type).lower() not in NO_DEEP_ACTION_LOOKUPS

    if extracted_data and allow_deep_actions:
        if "email" in extracted_data:
            e_query = extracted_data['email']
            safe_e = e_query if len(str(e_query)) < 40 else "LAST_E"
            kb.append([InlineKeyboardButton(f"🔗 SEARCH EMAIL: {e_query}", callback_data=f"deep_email_{safe_e}")])
        if "user" in extracted_data:
            u_query = extracted_data['user']
            safe_u = u_query if len(str(u_query)) < 40 else "LAST_U"
            kb.append([InlineKeyboardButton(f"🔗 SEARCH USER: {u_query}", callback_data=f"deep_user_{safe_u}")])
            
    kb.append([styled_button("GENERATE PDF REPORT", callback_data=f"gen_pdf_{lookup_type}_{safe_query}", style="success", icon_custom_emoji_id=custom_emoji_id("document"))])
    kb.append([styled_button("NEW SEARCH", callback_data="lookup_options", style="primary", icon_custom_emoji_id=custom_emoji_id("lookup"))])
    return InlineKeyboardMarkup(kb)

# ===============================================================
# ❌ DEPLETED CREDITS KEYBOARD
# ===============================================================
def depleted_credits_kb():
    return InlineKeyboardMarkup([
        [styled_button("BUY CREDITS", callback_data="buy_credits", style="success", icon_custom_emoji_id=custom_emoji_id("money"))],
        [InlineKeyboardButton("👥 REFERRAL (EARN)", callback_data="referral_menu")],
        [InlineKeyboardButton("🎁 DAILY BONUS (FREE)", callback_data="daily_bonus")],
        [InlineKeyboardButton("🔙 BACK HUB", callback_data="back_home")]
    ])

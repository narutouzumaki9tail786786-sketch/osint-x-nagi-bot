# 𝙊𝙎𝙄𝙉𝙏 𝙓 𝙉𝘼𝙂𝙄

Advanced Telegram OSINT bot with dynamic API management, credit economy, Telegram Stars payments, UPI fallback, PDF reports, and Bot API 10.1 rich-message support.

## Highlights

- **Bot API 10.1 Rich Messages:** sends structured rich lookup reports through raw Bot API calls, with Markdown fallback.
- **Styled Inline Buttons:** supports Bot API button `style` and optional `icon_custom_emoji_id` fields when enabled.
- **Dynamic API Console:** add, edit, delete, and disable lookup APIs from the admin panel.
- **Credit Economy:** lookup credits are deducted only after a valid result is delivered.
- **Payments:** Telegram Stars invoices for instant credit packs, plus UPI screenshot fallback.
- **MongoDB Runtime:** users, lookups, settings, channels, API definitions, and payment audit logs are stored in MongoDB.

## Environment

Create a `.env` file:

```ini
BOT_TOKEN=123456:ABC
ADMIN_ID=123456789
MONGO_URL=mongodb+srv://user:pass@cluster.mongodb.net/dbname
MONGO_DB_NAME=osint_x_nagi

BOT_DISPLAY_NAME=𝙊𝙎𝙄𝙉𝙏 𝙓 𝙉𝘼𝙂𝙄
BOT_USERNAME=OsintXNagiBot
SUPPORT_USERNAME=LoserNagiOfficial

MAIN_CHANNEL=@OsintXNagiHub
BACKUP_CHANNEL=@OsintXNagi
HUB_CHANNEL=@AbdulBotzOfficial
PRIVATE_CHANNEL=-1003586753317
PRIVATE_CHANNEL_INVITE=

START_CREDITS=5
UPI_NAME=Faisal Abdul Aziz Ansari
UPI_ID=your-upi-id@upi
BUY_QR_IMAGE=assets/upi_qr.png

ENABLE_RICH_MESSAGES=true
ENABLE_RICH_DRAFTS=true
ENABLE_BUTTON_STYLES=true
BUTTON_CUSTOM_EMOJI_MAIN=
BUTTON_CUSTOM_EMOJI_BUY=
BUTTON_CUSTOM_EMOJI_ADMIN=
BUTTON_CUSTOM_EMOJI_DELETE=

GITHUB_TOKEN=
GST_API=
IMEI_API=
EMAIL_API=
FFBANCHK_API=
FFUID_API=
FREEFIRE_API_TOKEN=
HL_FF_USERUID=
HL_FF_API_KEY=
FAM_API=
INSTA_API=
INSTAGRAM_ACCESS_TOKEN=
RC_API=
VEHICLE_API=
VNUM_API=

SEARCH_VIDEO_URL=https://media.giphy.com/media/3oKIPlCroSFHV8uoko/giphy.gif
WELCOME_IMAGE=
GROUP_WELCOME_IMAGE=
```

## Lookup Providers

The bot ships with built-in providers for `/ifsc`, `/pincode`, `/ip`, `/github`, `/email`, `/gst`, `/imei`, `/ffbanchk`, `/ffuid`, `/insta`, `/fam`, `/rc`, `/vehicle`, and `/vnum`. Public endpoints are used where stable. GST, IMEI, FAM, and vehicle RC include strong local validation by default; set the matching `*_API` variable to a paid/authorised endpoint for full registry data.

## Run

```bash
pip install -r requirements.txt
python main.py
```

## Admin Commands

| Command | Purpose |
| --- | --- |
| `/admin` | Admin console for APIs, channels, users, stats, broadcast, and settings |
| `/give <credits>` | Reply to a user or pass a user ID to add credits, capped at 10,000 |
| `/premium` | Reply to a user or pass a user ID to grant the unlimited-style premium credit pack |
| `/packs` | Show the live Telegram Stars/UPI plan list |
| `/festival <credits> <message>` | Gift credits to all users and broadcast a message |
| `/resetcredits` | Reset glitched accounts with very high credit balances |

## Security Notes

- Do not commit `.env`, session files, logs, dumps, local diagnostics, or database backups.
- Configure OSINT API URLs through environment variables or the admin API console.
- Keep the bot admin only in channels that must be force-joined.
- This project is intended for educational and ethical OSINT workflows only.

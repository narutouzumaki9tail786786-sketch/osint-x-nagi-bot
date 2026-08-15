import os

# ==============================
# 🔐 TELEGRAM BOT TOKEN
# ==============================
BOT_TOKEN = os.getenv("BOT_TOKEN")


# ==============================
# 📢 CHANNELS
# ==============================
MAIN_CHANNEL = os.getenv("MAIN_CHANNEL", "@OsintXNagiHub")
BACKUP_CHANNEL = os.getenv("BACKUP_CHANNEL", "@OsintXNagi")
HUB_CHANNEL = os.getenv("HUB_CHANNEL", "@AbdulBotzOfficial")
PRIVATE_CHANNEL = os.getenv("PRIVATE_CHANNEL", "-1003586753317")
PRIVATE_CHANNEL_INVITE = os.getenv("PRIVATE_CHANNEL_INVITE", "")


# ==============================
# 🌐 OSINT APIs
# ==============================
# These are used as overrides if set in .env
IFSC_API = os.getenv("IFSC_API")
NUM_API = os.getenv("NUM_API")
EMAIL_API = os.getenv("EMAIL_API")
IP_API = os.getenv("IP_API")
INSTA_API = os.getenv("INSTA_API")
GITHUB_API = os.getenv("GITHUB_API")
PAN_API = os.getenv("PAN_API")
PKNUM_API = os.getenv("PKNUM_API")
FFUID_API = os.getenv("FFUID_API")
FFBANCHK_API = os.getenv("FFBANCHK_API")
NUMNAME_API = os.getenv("NUMNAME_API")
PINCODE_API = os.getenv("PINCODE_API")
RC_API = os.getenv("RC_API")
VEHICLE_API = os.getenv("VEHICLE_API")
VNUM_API = os.getenv("VNUM_API")
GST_API = os.getenv("GST_API")
IMEI_API = os.getenv("IMEI_API")
ADHAR_API = os.getenv("ADHAR_API")
FAM_API = os.getenv("FAM_API")
FREEFIRE_API_TOKEN = os.getenv("FREEFIRE_API_TOKEN")
HL_FF_USERUID = os.getenv("HL_FF_USERUID")
HL_FF_API_KEY = os.getenv("HL_FF_API_KEY")
INSTAGRAM_ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN")


# ==============================
# ⚙ ADMIN + CREDITS
# ==============================
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
START_CREDITS = int(os.getenv("START_CREDITS", "5"))


# ==============================
# 🤖 BOT INFO
# ==============================
BOT_USERNAME = os.getenv("BOT_USERNAME", "OsintXNagiBot")
BOT_DISPLAY_NAME = os.getenv("BOT_DISPLAY_NAME", "𝙊𝙎𝙄𝙉𝙏 𝙓 𝙉𝘼𝙂𝙄")
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "LoserNagiOfficial")
UPI_ID = os.getenv("UPI_ID", "set-your-upi-id@upi")
UPI_NAME = os.getenv("UPI_NAME", "")
BUY_QR_IMAGE = os.getenv("BUY_QR_IMAGE", "")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "osint_x_nagi")
ENABLE_RICH_MESSAGES = os.getenv("ENABLE_RICH_MESSAGES", "true")
ENABLE_BUTTON_STYLES = os.getenv("ENABLE_BUTTON_STYLES", "true")

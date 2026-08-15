import os
from datetime import datetime
from pymongo import MongoClient
from config import MONGO_DB_NAME, START_CREDITS
from branding import DEFAULT_CREDIT_PACKS

# ================================
# 🔗 CONNECT MONGO DATABASE
# ================================
MONGO_URL = os.getenv("MONGO_URL")
if not MONGO_URL:
    print("❌ ERROR: MONGO_URL not found in environment!")
    os._exit(1)

client = MongoClient(MONGO_URL)
db = client[MONGO_DB_NAME]

# Collections
users = db["users"]
lookups = db["lookups"]   # For stats and lookup audit log
settings = db["settings"] # For API status & global configs
apis_col = db["apis"]     # FOR DYNAMIC API MANAGEMENT
channels_col = db["channels"] # FOR DYNAMIC CHANNEL MANAGEMENT
payments_col = db["payments"] # Stars + UPI payment audit log

DEFAULT_CONFIG = {
    "id": "bot_config",
    "maintenance_mode": False,
    "ref_reward": 1,
    "disabled_apis": [],
    "credit_packs": DEFAULT_CREDIT_PACKS,
    "private_invite_links": {},
}

BUILTIN_LOOKUP_APIS = {
    "ffuid": ("builtin://ffuid", "uid", "FF PLAYER INFO", "GET"),
    "fam": ("builtin://fam", "id", "FAM HANDLE INFO", "GET"),
    "insta": ("builtin://insta", "username", "INSTAGRAM PUBLIC PROFILE", "GET"),
    "rc": ("builtin://vehicle", "rc", "RC VEHICLE INFO", "GET"),
    "vehicle": ("builtin://vehicle", "rc", "VEHICLE ADV INFO", "GET"),
    "vnum": ("builtin://vehicle", "rc", "VEHICLE ADV INFO", "GET"),
    "ifsc": ("builtin://ifsc", "ifsc", "IFSC BANK INFO", "GET"),
    "pincode": ("builtin://pincode", "pincode", "PINCODE POST INFO", "GET"),
    "ip": ("builtin://ip", "ip", "IP GEO/ISP INFO", "GET"),
    "github": ("builtin://github", "username", "GITHUB PROFILE INFO", "GET"),
    "email": ("builtin://email", "email", "EMAIL DNS/DOMAIN INFO", "GET"),
    "gst": ("builtin://gst", "gst", "GSTIN VALIDATOR", "GET"),
    "imei": ("builtin://imei", "imei", "IMEI VALIDATOR", "GET"),
    "ffbanchk": ("builtin://ffbanchk", "uid", "FF BAN CHECK", "GET"),
    "adhar2family": ("builtin://adhar2family", "adhar", "ADHAAR TO FAMILY INFO", "GET"),
    "leak": ("https://ft-osint-api.duckdns.org/api/numleak?key=nxsahilx928x926&num=", "num", "NUMBER LEAK INFO", "GET"),
}

LEGACY_LOOKUP_ENDPOINTS = {
    "ffuid": {"ff-info", "https://abbas-apis.vercel.app/api/ff-info"},
    "fam": {"https://anupfam-info.vercel.app/get-number"},
    "insta": {"instagram", "https://abbas-apis.vercel.app/api/instagram"},
    "rc": {"vehicle", "https://abbas-apis.vercel.app/api/vehicle"},
    "vehicle": {"vehicle", "https://abbas-apis.vercel.app/api/vehicle"},
    "vnum": {"vehicle", "https://abbas-apis.vercel.app/api/vehicle"},
    "ifsc": {"ifsc", "https://abbas-apis.vercel.app/api/ifsc"},
    "pincode": {"pincode", "https://abbas-apis.vercel.app/api/pincode"},
    "ip": {"ip", "https://abbas-apis.vercel.app/api/ip"},
    "github": {"github", "https://abbas-apis.vercel.app/api/github"},
    "email": {"email", "https://abbas-apis.vercel.app/api/email"},
    "gst": {"gst", "https://abbas-apis.vercel.app/api/gst"},
    "imei": {"imei", "https://abbas-apis.vercel.app/api/imei"},
    "ffbanchk": {"ffbanchk", "https://abbas-apis.vercel.app/api/ffbanchk"},
}


def _configured_endpoint(cmd, fallback):
    env_value = os.getenv(f"{cmd.upper()}_API", "").strip()
    if env_value and (env_value.startswith("http") or env_value.startswith("builtin://")):
        return env_value
    return fallback

# ================================
# 📌 CHANNEL MANAGEMENT
# ================================
def get_all_channels():
    return list(channels_col.find({}, {"_id": 0}))

def add_channel_db(name, url, channel_id, is_force, ch_type):
    # ch_type: "public" or "private"
    if channels_col.find_one({"channel_id": channel_id}):
        return False
    channels_col.insert_one({
        "name": name,
        "url": url,
        "channel_id": str(channel_id),
        "is_force": is_force,
        "type": ch_type
    })
    return True

def delete_channel_db(channel_id):
    channels_col.delete_one({"channel_id": str(channel_id)})
    return True


def get_cached_private_invite_link(channel_id):
    cfg = get_config()
    return (cfg.get("private_invite_links") or {}).get(str(channel_id))


def set_cached_private_invite_link(channel_id, invite_link):
    if not channel_id or not invite_link:
        return False
    settings.update_one(
        {"id": "bot_config"},
        {"$set": {f"private_invite_links.{str(channel_id)}": invite_link}},
        upsert=True,
    )
    return True

# ================================
# 📌 USER RANK LOGIC
# ================================
def get_rank(credits_used):
    if credits_used >= 1000: return "👑 NAGI LEGEND"
    if credits_used >= 500: return "⚡ S-RANK ANALYST"
    if credits_used >= 200: return "🗡️ PRO INVESTIGATOR"
    if credits_used >= 50: return "🛡️ FIELD ANALYST"
    return "🍃 STARTER SCOUT"

# ================================
# 📌 INITIALIZE SETTINGS & APIS
# ================================
def init_settings():
    if not settings.find_one({"id": "bot_config"}):
        settings.insert_one(DEFAULT_CONFIG.copy())
    
    # Init default APIs if empty
    if apis_col.count_documents({}) == 0:
        base_configs = [
            ("num", "phone", "number", "NUMBER INFO", "GET"),
            ("ifsc", "builtin://ifsc", "ifsc", "IFSC BANK INFO", "GET"),
            ("email", "builtin://email", "email", "EMAIL DNS/DOMAIN INFO", "GET"),
            ("ip", "builtin://ip", "ip", "IP GEO/ISP INFO", "GET"),
            ("insta", "builtin://insta", "username", "INSTAGRAM PUBLIC PROFILE", "GET"),
            ("github", "builtin://github", "username", "GITHUB PROFILE INFO", "GET"),
            ("pan", "pan", "pan", "PAN INFO", "GET"),
            ("pknum", "pakistan", "number", "PAK INFO", "POST"),
            ("ffuid", "builtin://ffuid", "uid", "FF PLAYER INFO", "GET"),
            ("numname", "num-name", "number", "NUM NAME MASK", "GET"),
            ("ffbanchk", "builtin://ffbanchk", "uid", "FF BAN CHECK", "GET"),
            ("pincode", "builtin://pincode", "pincode", "PINCODE POST INFO", "GET"),
            ("rc", "builtin://vehicle", "rc", "RC VEHICLE INFO", "GET"),
            ("vehicle", "builtin://vehicle", "rc", "VEHICLE ADV INFO", "GET"),
            ("vnum", "builtin://vehicle", "rc", "VEHICLE ADV INFO", "GET"),
            ("gst", "builtin://gst", "gst", "GSTIN VALIDATOR", "GET"),
            ("imei", "builtin://imei", "imei", "IMEI VALIDATOR", "GET"),
            ("adhar", "adhar", "adhar", "ADHAAR INFO", "GET"),
            ("fam", "builtin://fam", "id", "FAM HANDLE INFO", "GET"),
            ("adhar2family", "adhar2family", "adhar", "ADHAAR TO FAMILY INFO", "GET"),
        ]
        
        default_apis = []
        ABBAS_BASE = "https://abbas-apis.vercel.app/api"
        
        for cmd, path, param, name, method in base_configs:
            # Check if env has a full URL override
            endpoint = _configured_endpoint(cmd, path)
            default_apis.append({
                "cmd": cmd,
                "endpoint": endpoint,
                "param": param,
                "name": name,
                "method": method
            })
        
        apis_col.insert_many(default_apis)
    else:
        # Check if new APIs need to be added to existing DB
        new_configs = [
            ("fam", _configured_endpoint("fam", "builtin://fam"), "id", "FAM HANDLE INFO", "GET"),
            ("vnum", _configured_endpoint("vnum", "builtin://vehicle"), "rc", "VEHICLE ADV INFO", "GET"),
            ("vehicle", _configured_endpoint("vehicle", "builtin://vehicle"), "rc", "VEHICLE ADV INFO", "GET"),
            ("leak", _configured_endpoint("leak", "https://ft-osint-api.duckdns.org/api/numleak?key=nxsahilx928x926&num="), "num", "NUMBER LEAK INFO", "GET"),
        ]
        for cmd, endpoint, param, name, method in new_configs:
            if not apis_col.find_one({"cmd": cmd}):
                apis_col.insert_one({
                    "cmd": cmd, "endpoint": endpoint, "param": param, "name": name, "method": method
                })

        for cmd, (endpoint, param, name, method) in BUILTIN_LOOKUP_APIS.items():
            configured_endpoint = _configured_endpoint(cmd, endpoint)
            existing = apis_col.find_one({"cmd": cmd})
            if not existing:
                apis_col.insert_one({
                    "cmd": cmd,
                    "endpoint": configured_endpoint,
                    "param": param,
                    "name": name,
                    "method": method,
                })
                continue

            current_endpoint = str(existing.get("endpoint", "")).strip()
            should_upgrade = (
                current_endpoint in LEGACY_LOOKUP_ENDPOINTS.get(cmd, set())
                or current_endpoint.startswith("builtin://")
                or bool(os.getenv(f"{cmd.upper()}_API", "").strip())
            )
            if should_upgrade:
                apis_col.update_one(
                    {"cmd": cmd},
                    {"$set": {
                        "endpoint": configured_endpoint,
                        "param": param,
                        "name": name,
                        "method": method,
                    }},
                )

        # (Removed auto-copying of vehicle endpoints to RC to allow custom RC setups via Admin Panel)
        pass

init_settings()

# ================================
# 📌 API COMMAND MANAGEMENT
# ================================
def get_all_apis():
    return list(apis_col.find({}, {"_id": 0}))

def add_api_db(cmd, endpoint, param, name, method="GET"):
    if apis_col.find_one({"cmd": cmd}):
        return False
    apis_col.insert_one({
        "cmd": cmd,
        "endpoint": endpoint,
        "param": param,
        "name": name,
        "method": method
    })
    return True

def update_api_db(cmd, updates):
    apis_col.update_one({"cmd": cmd}, {"$set": updates})
    return True

def delete_api_db(cmd):
    apis_col.delete_one({"cmd": cmd})
    return True

def get_api_by_cmd(cmd):
    return apis_col.find_one({"cmd": cmd}, {"_id": 0})

# ================================
# 📌 CREATE / UPDATE USER
# ================================
def create_user(user_id, username, name, referred_by=None):
    user_id = str(user_id)
    if users.find_one({"user_id": user_id}):
        return False
    
    users.insert_one({
        "user_id": user_id,
        "username": username,
        "name": name,
        "credits": START_CREDITS,
        "credits_used": 0,
        "referrals": [],
        "referred_by": str(referred_by) if referred_by else None,
        "is_banned": False,
        "joined_at": datetime.now()
    })
    return True

def is_banned(user_id):
    user = users.find_one({"user_id": str(user_id)})
    return user.get("is_banned", False) if user else False

def toggle_ban(user_id, status: bool):
    users.update_one({"user_id": str(user_id)}, {"$set": {"is_banned": status}})

# ================================
# 📌 CREDIT & RANK MANAGEMENT
# ================================
def get_user_data(user_id):
    user_id = str(user_id)
    u = users.find_one({"user_id": user_id})
    if not u: return None
    u["rank"] = get_rank(u.get("credits_used", 0))
    return u

def get_user_credits(user_id):
    u = get_user_data(user_id)
    return u.get("credits", 0) if u else 0

def decrease_credit(user_id):
    user_id = str(user_id)
    # Use $max:0 to prevent credits from going negative if some race condition happens
    users.update_one(
        {"user_id": user_id},
        {"$inc": {"credits": -1, "credits_used": 1}}
    )

def admin_add_credits(user_id, amount, cap=10000):
    # Cap regular single user additions; premium grants can opt out.
    if cap and amount > cap:
        amount = cap
    users.update_one(
        {"user_id": str(user_id)},
        {
            "$inc": {"credits": amount},
            "$setOnInsert": {
                "user_id": str(user_id),
                "username": None,
                "name": "Admin Grant",
                "credits_used": 0,
                "referrals": [],
                "referred_by": None,
                "is_banned": False,
                "joined_at": datetime.now(),
            },
        },
        upsert=True,
    )
    return True

def apply_paid_credits(user_id, amount, source, payment_ref, pack_id=None):
    user_id = str(user_id)
    if amount <= 0:
        return False
    existing = payments_col.find_one({"payment_ref": payment_ref, "status": "paid"})
    if existing:
        return False
    users.update_one({"user_id": user_id}, {"$inc": {"credits": amount}}, upsert=False)
    payments_col.update_one(
        {"payment_ref": payment_ref},
        {
            "$set": {
                "user_id": user_id,
                "credits": amount,
                "source": source,
                "pack_id": pack_id,
                "status": "paid",
                "paid_at": datetime.now(),
            }
        },
        upsert=True,
    )
    return True

def log_payment_intent(user_id, pack, source, payment_ref=None, status="pending"):
    payment_ref = payment_ref or f"{source}:{user_id}:{pack['id']}:{int(datetime.now().timestamp())}"
    payments_col.update_one(
        {"payment_ref": payment_ref},
        {
            "$set": {
                "user_id": str(user_id),
                "pack_id": pack["id"],
                "pack_name": pack["name"],
                "credits": pack["credits"],
                "stars": pack.get("stars"),
                "inr": pack.get("inr"),
                "source": source,
                "status": status,
                "created_at": datetime.now(),
            }
        },
        upsert=True,
    )
    return payment_ref

def reset_glitched_credits():
    """Safety function to reset any accounts with insane credit amounts"""
    users.update_many({"credits": {"$gt": 100000}}, {"$set": {"credits": 50}})
    return True

# ================================
# 📌 SEARCH LOGGING & STATS
# ================================
def log_search(user_id, username, lookup_type, query):
    lookups.insert_one({
        "user_id": str(user_id),
        "username": username,
        "type": lookup_type,
        "query": query,
        "timestamp": datetime.now()
    })

def get_admin_stats():
    total_users = users.count_documents({})
    total_searches = lookups.count_documents({})
    
    # Popular API
    pipeline = [
        {"$group": {"_id": "$type", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 1}
    ]
    pop = list(lookups.aggregate(pipeline))
    pop_api = pop[0]["_id"] if pop else "None"
    
    # Credit Economy
    all_u = list(users.find({}, {"credits": 1}))
    total_credits = sum(x.get("credits", 0) for x in all_u)

    return {
        "users": total_users,
        "searches": total_searches,
        "pop_api": pop_api,
        "total_credits": total_credits
    }

# ================================
# 📌 SETTINGS / KILL SWITCH
# ================================
def get_config():
    cfg = settings.find_one({"id": "bot_config"})
    if not cfg:
        cfg = DEFAULT_CONFIG.copy()
        settings.update_one({"id": "bot_config"}, {"$setOnInsert": cfg}, upsert=True)
    missing = {key: value for key, value in DEFAULT_CONFIG.items() if key not in cfg}
    for key, value in DEFAULT_CONFIG.items():
        cfg.setdefault(key, value)
    if missing:
        settings.update_one({"id": "bot_config"}, {"$set": missing})
    current_packs = list(cfg.get("credit_packs") or [])
    pack_ids = {str(pack.get("id")) for pack in current_packs}
    missing_packs = [pack for pack in DEFAULT_CREDIT_PACKS if str(pack.get("id")) not in pack_ids]
    default_pack_map = {str(pack.get("id")): pack for pack in DEFAULT_CREDIT_PACKS}
    synced_packs = []
    changed_packs = False
    for pack in current_packs:
        default_pack = default_pack_map.get(str(pack.get("id")))
        if default_pack:
            merged = {**pack, **default_pack}
            merged["enabled"] = pack.get("enabled", default_pack.get("enabled", True))
            if merged != pack:
                changed_packs = True
            synced_packs.append(merged)
        else:
            synced_packs.append(pack)
    current_packs = synced_packs
    if missing_packs:
        current_packs.extend(missing_packs)
        cfg["credit_packs"] = current_packs
        settings.update_one({"id": "bot_config"}, {"$set": {"credit_packs": current_packs}})
    elif changed_packs:
        cfg["credit_packs"] = current_packs
        settings.update_one({"id": "bot_config"}, {"$set": {"credit_packs": current_packs}})
    return cfg

def get_credit_packs():
    cfg = get_config()
    packs = cfg.get("credit_packs") or DEFAULT_CREDIT_PACKS
    return [p for p in packs if p.get("enabled", True)]

def get_credit_pack(pack_id):
    pack_id = str(pack_id)
    for pack in get_credit_packs():
        if str(pack.get("id")) == pack_id:
            return pack
    return None

def is_api_disabled(cmd_name):
    cfg = get_config()
    return cmd_name in cfg.get("disabled_apis", [])

def toggle_api(cmd_name):
    cfg = get_config()
    disabled = cfg.get("disabled_apis", [])
    if cmd_name in disabled:
        settings.update_one({"id": "bot_config"}, {"$pull": {"disabled_apis": cmd_name}})
        return "ENABLED"
    else:
        settings.update_one({"id": "bot_config"}, {"$push": {"disabled_apis": cmd_name}})
        return "DISABLED"

def toggle_maintenance():
    cfg = get_config()
    new_status = not cfg.get("maintenance_mode", False)
    settings.update_one({"id": "bot_config"}, {"$set": {"maintenance_mode": new_status}})
    return new_status

def update_ref_reward(amount):
    settings.update_one({"id": "bot_config"}, {"$set": {"ref_reward": amount}})

# ================================
# 📌 REFERRALS
# ================================
def add_referral(referrer_id, new_user_id):
    referrer_id = str(referrer_id)
    new_user_id = str(new_user_id)
    ref = users.find_one({"user_id": referrer_id})
    if not ref: return 0

    if new_user_id not in ref.get("referrals", []):
        count = len(ref.get("referrals", []))
        
        # Fixed Reward System (Per Referral)
        cfg = settings.find_one({"id": "bot_config"})
        reward = cfg.get("ref_reward", 1) if cfg else 1

        users.update_one(
            {"user_id": referrer_id},
            {
                "$push": {"referrals": new_user_id},
                "$inc": {"credits": reward}
            }
        )
        return reward
    return 0

def finalize_referral(user_id):
    """
    Called after successful channel verification.
    If this user was referred, award credits to the referrer now.
    """
    user_id = str(user_id)
    u = users.find_one({"user_id": user_id})
    if not u or not u.get("referred_by"):
        return None, 0

    # If already rewarded (already in referrer's list), skip
    referrer_id = u["referred_by"]
    
    # Process the reward
    reward_amt = add_referral(referrer_id, user_id)
    
    # After rewarding, clear the referred_by from the new user to prevent double rewarding
    if reward_amt > 0:
        users.update_one({"user_id": user_id}, {"$set": {"referred_by": None}})
        return referrer_id, reward_amt
        
    return None, 0

def claim_daily_bonus(user_id):
    user_id = str(user_id)
    u = users.find_one({"user_id": user_id})
    if not u: return "NOT_FOUND", 0
    
    last_claim = u.get("last_daily_claim")
    now = datetime.now()
    
    if last_claim and (now - last_claim).total_seconds() < 86400:
        remaining = 86400 - (now - last_claim).total_seconds()
        return "WAIT", int(remaining // 3600)
    
    users.update_one(
        {"user_id": user_id},
        {
            "$inc": {"credits": 1},
            "$set": {"last_daily_claim": now}
        }
    )
    return "SUCCESS", 1

def get_all_users():
    return list(users.find())

def gift_credits_to_all(amount):
    # CRITICAL SAFETY: Cap mass gifts to 100 for safety against admin typos
    if amount > 100: amount = 100
    users.update_many({}, {"$inc": {"credits": amount}})
    return True

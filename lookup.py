import aiohttp
import asyncio
import hashlib
import ipaddress
import logging
import os
import re
from html import unescape
from urllib.parse import quote

import cloudscraper
import dns.resolver
import random

from utils import clean_json

logger = logging.getLogger(__name__)
HTTP_HEADERS = {
    "User-Agent": "OSINT-X-NAGI/1.0 (+https://t.me/OsintXNagiBot)",
    "Accept": "application/json,text/plain,*/*",
}

async def fetch_api(endpoint: str, params: dict, method: str = "GET") -> dict:
    """
    Centralized async function to fetch data from APIs.
    """
    if endpoint and endpoint.startswith("builtin://"):
        return await fetch_builtin_provider(endpoint.replace("builtin://", "", 1), params or {})

    try:
        async with aiohttp.ClientSession() as session:
            if method.upper() == "POST":
                async with session.post(endpoint, params=params, timeout=25, headers=HTTP_HEADERS) as resp:
                    return await _handle_response(resp, endpoint)
            else:
                async with session.get(endpoint, params=params, timeout=25, headers=HTTP_HEADERS) as resp:
                    return await _handle_response(resp, endpoint)
    except Exception as e:
        logger.error(f"Fetch API failed: {e}")
        return {"error": "Connection timeout or API failure"}

def _fetch_with_scraper_sync(url):
    """
    Synchronous helper to run cloudscraper in a thread.
    """
    try:
        scraper = cloudscraper.create_scraper()
        resp = scraper.get(url)
        if resp.status_code == 200:
            try:
                return resp.json()
            except:
                return {"raw": resp.text}
        return {"error": f"Scraper Error: {resp.status_code}"}
    except Exception as e:
        return {"error": f"Scraper Failed: {str(e)}"}

async def _handle_response(resp, endpoint):
    if resp.status != 200:
        logger.warning(f"API Error: {resp.status} for {endpoint}")
        if resp.status in (403, 503):
            logger.warning(f"Possible WAF block (Status {resp.status}). Switching to Cloudscraper...")
            return await asyncio.to_thread(_fetch_with_scraper_sync, str(resp.url))
        return {"error": f"API returned status {resp.status}"}
    try:
        text_content = await resp.text()
        
        # 🚨 DETECT WUAZE / AES.JS CHALLENGE 🚨
        if "aes.js" in text_content or "toNumbers" in text_content:
            logger.warning(f"⚠️ JavaScript Challenge Detected for {endpoint}. Switching to Cloudscraper...")
            # Run cloudscraper in a separate thread to avoid blocking loop
            return await asyncio.to_thread(_fetch_with_scraper_sync, str(resp.url))

        try:
            data = await resp.json()
        except:
             # If json() fails but we already got text, try to parse it or return raw
             import json
             try:
                 data = json.loads(text_content)
             except:
                 return {"raw": text_content}

        return data
    except Exception as e:
        logger.error(f"Response handling error: {e}")
        return {"error": "Failed to parse API response"}


async def _get_json(session, url, *, headers=None):
    request_headers = dict(HTTP_HEADERS)
    if headers:
        request_headers.update(headers)
    async with session.get(url, timeout=25, headers=request_headers) as resp:
        return await _handle_response(resp, url)


async def _try_get_json(session, url, *, headers=None, timeout=18):
    request_headers = dict(HTTP_HEADERS)
    if headers:
        request_headers.update(headers)
    try:
        async with session.get(url, timeout=timeout, headers=request_headers) as resp:
            text_content = await resp.text()
            if resp.status != 200:
                return resp.status, {"error": f"API returned status {resp.status}", "raw": text_content[:240]}
            try:
                return resp.status, await resp.json(content_type=None)
            except Exception:
                return resp.status, {"raw": text_content}
    except Exception as exc:
        return 0, {"error": str(exc)}


def _query_from_params(params: dict) -> str:
    if not params:
        return ""
    for key in (
        "query", "value", "input", "uid", "number", "email", "mail", "username",
        "ip", "ifsc", "pincode", "gst", "imei", "rc", "vehicle", "vnum", "id",
    ):
        if key in params and params[key] is not None:
            return str(params[key]).strip()
    for value in params.values():
        if value is not None:
            return str(value).strip()
    return ""


async def fetch_builtin_provider(command: str, params: dict) -> dict:
    query = _query_from_params(params)
    command = str(command or "").lower().strip()

    if command == "ifsc":
        return await builtin_ifsc(query)
    if command == "pincode":
        return await builtin_pincode(query)
    if command == "ip":
        return await builtin_ip(query)
    if command == "github":
        return await builtin_github(query)
    if command == "email":
        return await builtin_email(query)
    if command == "gst":
        return builtin_gst(query)
    if command == "imei":
        return builtin_imei(query)
    if command == "ffbanchk":
        return await builtin_ff_ban_check(query)
    if command == "ffuid":
        return await builtin_ff_info(query)
    if command == "insta":
        return await builtin_instagram(query)
    if command == "fam":
        return await builtin_fam(query)
    if command in {"vehicle", "rc", "vnum"}:
        return await builtin_vehicle(query)

    return {"error": f"No built-in provider configured for {command}"}


async def builtin_ifsc(ifsc: str) -> dict:
    ifsc = str(ifsc or "").upper().strip()
    if not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", ifsc):
        return {"status": False, "message": "Invalid IFSC format", "ifsc": ifsc}

    async with aiohttp.ClientSession() as session:
        data = await _get_json(session, f"https://ifsc.razorpay.com/{quote(ifsc)}")

    if isinstance(data, dict) and data.get("error"):
        return data
    return {
        "status": True,
        "source": "Razorpay IFSC",
        "ifsc": ifsc,
        **data,
    }


async def builtin_pincode(pincode: str) -> dict:
    pincode = str(pincode or "").strip()
    if not re.fullmatch(r"\d{6}", pincode):
        return {"status": False, "message": "Invalid Indian PIN code format", "pincode": pincode}

    async with aiohttp.ClientSession() as session:
        data = await _get_json(session, f"https://api.postalpincode.in/pincode/{quote(pincode)}")

    item = data[0] if isinstance(data, list) and data else {}
    offices = item.get("PostOffice") or []
    return {
        "status": item.get("Status") == "Success",
        "message": item.get("Message"),
        "pincode": pincode,
        "count": len(offices),
        "results": offices,
        "source": "Postal PIN Code API",
    }


async def builtin_ip(ip_value: str) -> dict:
    ip_value = str(ip_value or "").strip()
    try:
        parsed = ipaddress.ip_address(ip_value)
    except ValueError:
        return {"status": False, "message": "Invalid IP address", "ip": ip_value}

    if parsed.is_private or parsed.is_loopback or parsed.is_multicast or parsed.is_reserved:
        return {
            "status": True,
            "query": ip_value,
            "scope": "Private/reserved IP",
            "version": parsed.version,
            "is_private": parsed.is_private,
            "is_loopback": parsed.is_loopback,
            "is_reserved": parsed.is_reserved,
            "message": "Public geolocation is not available for private/reserved IP addresses.",
        }

    fields = "status,message,continent,country,countryCode,regionName,city,zip,lat,lon,timezone,isp,org,as,query,reverse,proxy,hosting,mobile"
    async with aiohttp.ClientSession() as session:
        data = await _get_json(session, f"http://ip-api.com/json/{quote(ip_value)}?fields={fields}")

    return {"source": "IP-API.com", **data} if isinstance(data, dict) else data


async def builtin_github(username: str) -> dict:
    username = str(username or "").strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", username):
        return {"status": False, "message": "Invalid GitHub username", "username": username}

    headers = {}
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    headers["X-GitHub-Api-Version"] = "2022-11-28"

    async with aiohttp.ClientSession() as session:
        profile = await _get_json(session, f"https://api.github.com/users/{quote(username)}", headers=headers)
        repos = await _get_json(
            session,
            f"https://api.github.com/users/{quote(username)}/repos?per_page=5&sort=updated&type=owner",
            headers=headers,
        )

    if isinstance(profile, dict) and profile.get("message") == "Not Found":
        return {"status": False, "message": "GitHub user not found", "username": username}

    repo_rows = []
    if isinstance(repos, list):
        for repo in repos[:5]:
            repo_rows.append({
                "name": repo.get("name"),
                "language": repo.get("language"),
                "stars": repo.get("stargazers_count"),
                "forks": repo.get("forks_count"),
                "updated_at": repo.get("updated_at"),
                "url": repo.get("html_url"),
            })

    return {
        "status": True,
        "source": "GitHub REST API",
        "login": profile.get("login"),
        "name": profile.get("name"),
        "id": profile.get("id"),
        "profile_url": profile.get("html_url"),
        "type": profile.get("type"),
        "company": profile.get("company"),
        "blog": profile.get("blog"),
        "location": profile.get("location"),
        "bio": profile.get("bio"),
        "public_repos": profile.get("public_repos"),
        "followers": profile.get("followers"),
        "following": profile.get("following"),
        "created_at": profile.get("created_at"),
        "updated_at": profile.get("updated_at"),
        "recent_repositories": repo_rows,
    }


async def builtin_email(email: str) -> dict:
    email = str(email or "").strip().lower()
    match = re.fullmatch(r"[a-zA-Z0-9_.+-]+@([a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+)", email)
    if not match:
        return {"status": False, "message": "Invalid email format", "email": email}

    domain = match.group(1)
    disposable_domains = {
        "10minutemail.com", "guerrillamail.com", "mailinator.com", "tempmail.com",
        "temp-mail.org", "yopmail.com", "sharklasers.com", "getnada.com",
    }
    mx_records = []
    mx_error = None
    try:
        answers = await asyncio.to_thread(dns.resolver.resolve, domain, "MX")
        mx_records = [str(record.exchange).rstrip(".") for record in answers]
    except Exception as exc:
        mx_error = str(exc)

    gravatar_hash = hashlib.md5(email.encode("utf-8")).hexdigest()
    gravatar_profile = None
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(
                f"https://www.gravatar.com/{gravatar_hash}.json",
                timeout=12,
                headers=HTTP_HEADERS,
            ) as resp:
                if resp.status == 200:
                    gravatar = await resp.json(content_type=None)
                    if isinstance(gravatar, dict) and gravatar.get("entry"):
                        entry = gravatar["entry"][0]
                        gravatar_profile = {
                            "display_name": entry.get("displayName"),
                            "preferred_username": entry.get("preferredUsername"),
                            "profile_url": entry.get("profileUrl"),
                        }
        except Exception:
            gravatar_profile = None

    return {
        "status": bool(mx_records),
        "source": "DNS MX + Gravatar public profile",
        "email": email,
        "domain": domain,
        "format_valid": True,
        "mx_found": bool(mx_records),
        "mx_records": mx_records[:6],
        "mx_error": mx_error,
        "is_disposable_domain": domain in disposable_domains,
        "gravatar_profile": gravatar_profile,
        "smtp_checked": False,
    }


GST_STATE_CODES = {
    "01": "Jammu & Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
    "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan",
    "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh",
    "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura",
    "17": "Meghalaya", "18": "Assam", "19": "West Bengal", "20": "Jharkhand",
    "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "25": "Daman & Diu", "26": "Dadra & Nagar Haveli", "27": "Maharashtra",
    "28": "Andhra Pradesh", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep",
    "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry", "35": "Andaman & Nicobar Islands",
    "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh", "97": "Other Territory",
}


def _gst_check_digit(gstin14: str) -> str:
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    factor = 2
    total = 0
    for char in reversed(gstin14):
        code_point = chars.index(char)
        addend = factor * code_point
        factor = 1 if factor == 2 else 2
        addend = (addend // len(chars)) + (addend % len(chars))
        total += addend
    remainder = total % len(chars)
    check_code_point = (len(chars) - remainder) % len(chars)
    return chars[check_code_point]


def builtin_gst(gstin: str) -> dict:
    gstin = str(gstin or "").upper().strip()
    pattern_ok = bool(re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", gstin))
    if not pattern_ok:
        return {"status": False, "message": "Invalid GSTIN format", "gstin": gstin}

    state_code = gstin[:2]
    expected_check = _gst_check_digit(gstin[:14])
    return {
        "status": expected_check == gstin[-1],
        "source": "GSTIN format/checksum decoder",
        "gstin": gstin,
        "format_valid": True,
        "checksum_valid": expected_check == gstin[-1],
        "expected_check_digit": expected_check,
        "state_code": state_code,
        "state": GST_STATE_CODES.get(state_code, "Unknown"),
        "pan": gstin[2:12],
        "entity_number": gstin[12],
        "default_z": gstin[13],
        "note": "Full taxpayer legal/trade-name lookup requires an authorised GST/GSP API key.",
    }


def _luhn_check(number: str) -> bool:
    total = 0
    reverse_digits = list(map(int, reversed(number)))
    for idx, digit in enumerate(reverse_digits):
        if idx % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def builtin_imei(imei: str) -> dict:
    imei = re.sub(r"\D", "", str(imei or ""))
    if not re.fullmatch(r"\d{15}", imei):
        return {"status": False, "message": "IMEI must be 15 digits", "imei": imei}

    return {
        "status": _luhn_check(imei),
        "source": "IMEI Luhn/TAC parser",
        "imei": imei,
        "luhn_valid": _luhn_check(imei),
        "tac": imei[:8],
        "serial_number": imei[8:14],
        "check_digit": imei[-1],
        "note": "Device model/blacklist lookup requires official GSMA or paid IMEI API access.",
    }


async def builtin_ff_ban_check(uid: str) -> dict:
    uid = re.sub(r"\D", "", str(uid or ""))
    if not re.fullmatch(r"\d{5,12}", uid):
        return {"status": False, "message": "Invalid Free Fire UID", "uid": uid}

    async with aiohttp.ClientSession() as session:
        primary = await _get_json(session, f"https://bancheck.tsunstudio.pw/bancheck?uid={quote(uid)}")
        if isinstance(primary, dict) and not primary.get("error"):
            return {"source": "TSun FF Bancheck", **primary}

        garena = await _get_json(
            session,
            f"https://ff.garena.com/api/antihack/check_banned?lang=en&uid={quote(uid)}",
            headers={"Referer": "https://ff.garena.com/en/support/"},
        )

    if isinstance(garena, dict):
        return {
            "source": "Garena Free Fire public anti-hack check",
            "uid": uid,
            **garena,
        }
    return {"status": False, "message": "FF ban check provider returned unreadable data", "uid": uid}


async def builtin_ff_info(uid: str) -> dict:
    uid = re.sub(r"\D", "", str(uid or ""))
    if not re.fullmatch(r"\d{5,12}", uid):
        return {"status": False, "message": "Invalid Free Fire UID", "uid": uid}

    ban_info = await builtin_ff_ban_check(uid)
    detected_region = str(ban_info.get("region") or os.getenv("FF_DEFAULT_REGION", "")).lower()
    token = os.getenv("FREEFIRE_API_TOKEN", "").strip() or os.getenv("FF_API_TOKEN", "").strip()
    headers = {"X-Auth-Token": token} if token else {}

    candidate_urls = []
    if detected_region:
        candidate_urls.append(f"https://www.freefireapi.me/info?uid={quote(uid)}&region={quote(detected_region)}")
    candidate_urls.extend([
        f"https://www.freefireapi.me/api/info?uid={quote(uid)}",
        f"https://www.freefireapi.me/info?uid={quote(uid)}",
    ])

    hl_useruid = os.getenv("HL_FF_USERUID", "").strip()
    hl_api_key = os.getenv("HL_FF_API_KEY", "").strip()
    if hl_useruid and hl_api_key:
        region = detected_region or "ind"
        candidate_urls.insert(
            0,
            "https://proapis.hlgamingofficial.com/main/games/freefire/account/api"
            f"?sectionName=AllData&PlayerUid={quote(uid)}&region={quote(region)}"
            f"&useruid={quote(hl_useruid)}&api={quote(hl_api_key)}",
        )

    best_error = None
    async with aiohttp.ClientSession() as session:
        for url in candidate_urls:
            status, data = await _try_get_json(session, url, headers=headers)
            if isinstance(data, dict) and not data.get("error"):
                return {
                    "status": True,
                    "source": "Free Fire player info provider",
                    "uid": uid,
                    "ban_status": ban_info.get("status"),
                    "ban_source": ban_info.get("source"),
                    "profile": data,
                }
            best_error = data

    return {
        "status": bool(ban_info and not ban_info.get("error")),
        "source": "TSun FF Bancheck + profile fallback",
        "uid": uid,
        "nickname": ban_info.get("nickname"),
        "region": ban_info.get("region"),
        "account_level": ban_info.get("AccountLevel"),
        "last_login": ban_info.get("AccountLastLogin") or ban_info.get("Last_Login"),
        "ban_status": ban_info.get("status"),
        "is_banned": ban_info.get("is_banned"),
        "profile_provider_note": "Detailed FF profile provider needs a working FREEFIRE_API_TOKEN or HL_FF_API_KEY.",
        "last_provider_error": best_error,
    }


async def builtin_instagram(username: str) -> dict:
    username = str(username or "").strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", username):
        return {"status": False, "message": "Invalid Instagram username", "username": username}

    token = os.getenv("INSTAGRAM_ACCESS_TOKEN", "").strip()
    if token:
        async with aiohttp.ClientSession() as session:
            status, data = await _try_get_json(
                session,
                "https://graph.instagram.com/me"
                f"?fields=id,username,account_type,media_count&access_token={quote(token)}",
            )
            if isinstance(data, dict) and data.get("username", "").lower() == username.lower():
                return {"status": True, "source": "Instagram Basic Display API", **data}

    url = f"https://www.instagram.com/{quote(username)}/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINT-X-NAGI/1.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    async with aiohttp.ClientSession() as session:
        status, data = await _try_get_json(session, url, headers=headers)

    raw = data.get("raw", "") if isinstance(data, dict) else ""
    if status != 200 or not raw:
        return {
            "status": False,
            "source": "Instagram public profile page",
            "username": username,
            "profile_url": url,
            "message": "Profile page could not be read. Use INSTA_API or INSTAGRAM_ACCESS_TOKEN for stronger lookup.",
        }

    def meta(pattern):
        match = re.search(pattern, raw, re.I | re.S)
        return unescape(match.group(1).strip()) if match else None

    title = meta(r'<meta property="og:title" content="([^"]*)"') or meta(r"<title>(.*?)</title>")
    description = meta(r'<meta property="og:description" content="([^"]*)"')
    canonical = meta(r'<link rel="canonical" href="([^"]*)"') or url
    counts = {}
    if description:
        followers = re.search(r"([\d.,MK]+)\s+Followers", description, re.I)
        following = re.search(r"([\d.,MK]+)\s+Following", description, re.I)
        posts = re.search(r"([\d.,MK]+)\s+Posts", description, re.I)
        if followers:
            counts["followers"] = followers.group(1)
        if following:
            counts["following"] = following.group(1)
        if posts:
            counts["posts"] = posts.group(1)

    return {
        "status": True,
        "source": "Instagram public profile page",
        "username": username,
        "profile_url": canonical,
        "title": title,
        "description": description,
        **counts,
    }


async def builtin_fam(handle: str) -> dict:
    handle = str(handle or "").strip().lower()
    if not re.fullmatch(r"[a-zA-Z0-9._%+-]+@fam", handle):
        return {"status": False, "message": "Invalid FAM handle", "fam": handle}

    legacy_url = f"https://anupfam-info.vercel.app/get-number?id={quote(handle)}"
    async with aiohttp.ClientSession() as session:
        status, data = await _try_get_json(session, legacy_url)
        if status == 200 and isinstance(data, dict) and not data.get("error"):
            return {"status": True, "source": "FAM lookup provider", **data}

    return {
        "status": True,
        "source": "FAM handle validator",
        "fam_handle": handle,
        "username": handle.split("@", 1)[0],
        "vpa_domain": "fam",
        "format_valid": True,
        "upi_handle": handle,
        "note": "The old free FAM endpoint is offline. Set FAM_API to a paid VPA/FAM provider for phone/account details.",
    }


RTO_STATE_CODES = {
    "AP": "Andhra Pradesh", "AR": "Arunachal Pradesh", "AS": "Assam", "BR": "Bihar",
    "CG": "Chhattisgarh", "CH": "Chandigarh", "DD": "Daman and Diu", "DL": "Delhi",
    "DN": "Dadra and Nagar Haveli", "GA": "Goa", "GJ": "Gujarat", "HR": "Haryana",
    "HP": "Himachal Pradesh", "JH": "Jharkhand", "JK": "Jammu and Kashmir", "KA": "Karnataka",
    "KL": "Kerala", "LA": "Ladakh", "LD": "Lakshadweep", "MH": "Maharashtra",
    "ML": "Meghalaya", "MN": "Manipur", "MP": "Madhya Pradesh", "MZ": "Mizoram",
    "NL": "Nagaland", "OD": "Odisha", "OR": "Odisha", "PB": "Punjab", "PY": "Puducherry",
    "RJ": "Rajasthan", "SK": "Sikkim", "TN": "Tamil Nadu", "TS": "Telangana",
    "TR": "Tripura", "UK": "Uttarakhand", "UP": "Uttar Pradesh", "WB": "West Bengal",
}


async def builtin_vehicle(rc_number: str) -> dict:
    rc = re.sub(r"[^A-Za-z0-9]", "", str(rc_number or "")).upper()
    match = re.fullmatch(r"([A-Z]{2})(\d{2})([A-Z]{1,3})(\d{3,4})", rc)
    if not match:
        return {"status": False, "message": "Invalid Indian vehicle registration format", "rc": rc}

    state_code, rto_code, series, serial = match.groups()
    return {
        "status": True,
        "source": "Vehicle RC parser",
        "vehicle_number": rc,
        "state_code": state_code,
        "state": RTO_STATE_CODES.get(state_code, "Unknown"),
        "rto_code": rto_code,
        "series": series,
        "serial_number": serial,
        "format_valid": True,
        "note": "Full owner/insurance/fitness data requires an authorised Vehicle RC API. Set RC_API, VEHICLE_API, or VNUM_API to a paid provider endpoint.",
    }

from database import get_api_by_cmd

def route_lookup(command: str, argument: str):
    """
    Lookup router to map commands to their respective API endpoints.
    Returns (api_url, params, display_name, method)
    """
    ABBAS_BASE = "https://abbas-apis.vercel.app/api"
    
    item = get_api_by_cmd(command)
    if not item:
        return None, None, None, "GET"

    # USE DATABASE SOURCE OF TRUTH (Admin Panel Edits)
    base_url = item['endpoint']
    method = item.get("method", "GET")

    if base_url.startswith("builtin://"):
        return base_url, {item.get("param", "query"): argument, "query": argument}, item['name'], method

    if not base_url.startswith("http"):
         base_url = f"{ABBAS_BASE}/{base_url}"

    # SMART URL BUILDING
    # Case 1: URL contains a placeholder like {query}
    if "{query}" in base_url:
        final_url = base_url.replace("{query}", argument)
        return final_url, {}, item['name'], method

    # Case 2: URL already has query parameters (ends with '=' or has key=value pairs)
    if base_url.endswith("=") or base_url.endswith("&"):
        final_url = base_url + argument
        return final_url, {}, item['name'], method
    elif "?" in base_url:
        # Check if the parameter value is blank at the end (e.g. ?key=val&vehicle= or ?vehicle=)
        # If it ends with the param name followed by '=', we append directly
        # E.g. base_url = 'https://.../vehicle?key=nxsahil&vehicle='
        last_part = base_url.split("?")[-1]
        if last_part.endswith("=") or last_part.endswith("&"):
            final_url = base_url + argument
        else:
            # Check if our specific parameter is already in the query string
            # If not, we append it using an ampersand
            if f"{item['param']}=" in base_url:
                # Replace the placeholder or append if it's empty
                if base_url.endswith(f"{item['param']}="):
                    final_url = base_url + argument
                else:
                    final_url = f"{base_url}&{item['param']}={argument}"
            else:
                final_url = f"{base_url}&{item['param']}={argument}"
        return final_url, {}, item['name'], method

    # Case 3: Standard clean base URL
    params = {item['param']: argument}
    return base_url, params, item['name'], method

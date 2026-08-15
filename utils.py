import re
import json

# -------------------------------
# JSON Beautifier
# -------------------------------
def clean_json(data):
    try:
        if isinstance(data, (str, bytes)):
            try:
                data = json.loads(data)
            except:
                return str(data)
                
        return json.dumps(data, indent=2, ensure_ascii=False)
    except:
        return str(data)


# -------------------------------
# Human lookup result formatter
# -------------------------------
SKIP_RESULT_KEYS = {
    "status", "success", "ok", "error", "err", "message", "msg",
    "copyright", "key_expiry", "api_version", "count", "total", "by",
}

CONTAINER_KEYS = (
    "results", "result", "data", "records", "record", "info", "details",
    "response", "items", "list",
)

KEY_ALIASES = {
    "fname": "Father's Name",
    "father_name": "Father's Name",
    "fathername": "Father's Name",
    "mobile": "Mobile",
    "phone_number": "Phone",
    "alt": "Alternate",
    "id": "ID",
    "uid": "UID",
    "gstin": "GSTIN",
    "ifsc": "IFSC",
    "pan": "PAN",
    "imei": "IMEI",
    "rto": "Registered RTO",
    "rc": "Vehicle Number",
    "vehicle_no": "Vehicle Number",
    "vehicle_number": "Vehicle Number",
    "reg_no": "Vehicle Number",
    "pincode": "Pincode",
}

KEY_ICON_HINTS = (
    (("mobile", "phone", "contact", "alternate"), "\U0001f4de"),
    (("name", "owner", "father", "agent"), "\U0001f464"),
    (("address", "city", "state", "district", "location"), "\U0001f3e0"),
    (("email", "mail"), "\U0001f4e7"),
    (("vehicle", "rto", "chassis", "engine", "fuel", "puc"), "\U0001f697"),
    (("pan", "card", "payment"), "\U0001f4b3"),
    (("ifsc", "bank"), "\U0001f3e6"),
    (("id", "uid", "aadhaar", "aadhar"), "\U0001f194"),
    (("circle", "operator", "telecom"), "\U0001f4e1"),
    (("date", "expiry", "upto", "time"), "\U0001f4c5"),
    (("status", "active"), "\u2705"),
)

RAW_LABELS = [
    "Vehicle Number", "Owner Name", "Father's Name", "Address", "City Name",
    "Phone", "Registered RTO", "Registration Date", "Vehicle Class",
    "Model Name", "Maker Model", "Chassis Number", "Engine Number",
    "Fuel Type", "Insurance Company", "Insurance Upto", "Insurance Expiry",
    "Fitness Upto", "Tax Upto", "PUC Upto", "PUC Number", "PUC Expiry",
    "Owner Serial No", "Insurance No", "Vehicle Age", "Mobile", "Name",
    "Email", "Circle", "Alternate", "ID", "Status", "Target", "Report",
]


def _human_label(key):
    key = str(key).strip()
    if not key:
        return "Field"
    lowered = key.lower().strip()
    if lowered in KEY_ALIASES:
        return KEY_ALIASES[lowered]
    key = re.sub(r"[_\-]+", " ", key)
    key = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", key)
    label = " ".join(part.capitalize() for part in key.split())
    return (
        label
        .replace("Id", "ID")
        .replace("Uid", "UID")
        .replace("Ifsc", "IFSC")
        .replace("Gstin", "GSTIN")
        .replace("Rto", "RTO")
        .replace("Puc", "PUC")
        .replace("Imei", "IMEI")
    )


def _icon_for_key(key):
    lowered = str(key).lower()
    for tokens, icon in KEY_ICON_HINTS:
        if any(token in lowered for token in tokens):
            return icon
    return "\U0001f539"


def _markdown_code(value):
    text = str(value).replace("`", "'")
    return f"`{text}`"


def _is_empty_value(value):
    if value is None or value is False:
        return True
    if isinstance(value, str):
        return value.strip().lower() in {"", "n/a", "na", "none", "null", "false", "not found"}
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) == 0
    return False


def _compact_value(value, limit=180):
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (list, tuple, set)):
        simple = [str(item).strip() for item in value if not _is_empty_value(item)]
        text = ", ".join(simple[:4])
        if len(simple) > 4:
            text += f" +{len(simple) - 4} more"
    elif isinstance(value, dict):
        parts = []
        for key, val in value.items():
            if str(key).lower() in SKIP_RESULT_KEYS or _is_empty_value(val):
                continue
            parts.append(f"{_human_label(key)}: {_compact_value(val, 80)}")
            if len(parts) >= 4:
                break
        text = "; ".join(parts) if parts else clean_json(value)
    else:
        text = str(value)

    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        return text[: limit - 3].rstrip() + "..."
    return text


def _extract_payload(data):
    if not isinstance(data, dict):
        return data
    for key in CONTAINER_KEYS:
        if key in data and not _is_empty_value(data[key]):
            return data[key]
    return data


def _format_record(record, max_fields=10):
    if not isinstance(record, dict):
        return [f"\U0001f539 *Value:* {_markdown_code(_compact_value(record, 260))}"]

    lines = []
    for key, value in record.items():
        key_text = str(key)
        lowered = key_text.lower().strip()
        if lowered in SKIP_RESULT_KEYS or lowered in CONTAINER_KEYS or _is_empty_value(value):
            continue
        label = _human_label(key_text)
        icon = _icon_for_key(key_text)
        limit = 260 if any(token in lowered for token in ("address", "raw", "detail")) else 180
        lines.append(f"{icon} *{label}:* {_markdown_code(_compact_value(value, limit))}")
        if len(lines) >= max_fields:
            break
    return lines or [f"\U0001f539 *Value:* {_markdown_code(_compact_value(record, 260))}"]


def _format_raw_text(raw_text, max_chars=2800):
    text = str(raw_text)
    try:
        parsed = json.loads(text)
        if parsed != raw_text:
            return format_lookup_result(parsed, max_chars=max_chars)
    except Exception:
        pass

    text = re.sub(r"OSINT\s+UCHIHA\s*-\s*SCROLL\s+OF\s+TRUTH", "", text, flags=re.I)
    label_lookahead = "|".join(re.escape(label) for label in sorted(RAW_LABELS, key=len, reverse=True))
    text = re.sub(
        rf"\bTARGET:\s*\S+\s+REPORT:\s*.*?(?=\s+(?:{label_lookahead})\s*:)",
        "",
        text,
        flags=re.I,
    )
    text = re.sub(r"\braw\s*:\s*", "", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip(" -:\n\t")

    label_pattern = re.compile(
        r"(" + "|".join(re.escape(label) for label in sorted(RAW_LABELS, key=len, reverse=True)) + r")\s*:",
        re.I,
    )
    matches = list(label_pattern.finditer(text))
    if len(matches) >= 2:
        lines = []
        for idx, match in enumerate(matches[:12]):
            label = _human_label(match.group(1))
            start = match.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
            value = text[start:end].strip(" -")
            if _is_empty_value(value):
                continue
            lines.append(f"{_icon_for_key(label)} *{label}:* {_markdown_code(_compact_value(value, 240))}")
        if len(matches) > 12:
            lines.append(f"\U0001f539 *More:* `{len(matches) - 12} additional fields available in PDF`")
        if lines:
            return "\n".join(lines)

    if len(text) > max_chars:
        text = text[: max_chars - 28].rstrip() + "\n... [Result Truncated]"
    return f"\U0001f539 *Result:* {_markdown_code(text or 'No readable result returned')}"


def _limit_result_text(text, max_chars):
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 34].rstrip() + "\n\n\U0001f539 *More data available in PDF.*"


def _flatten_dict(d, parent_key='', sep=' '):
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(_flatten_dict(v, new_key, sep=sep).items())
        elif isinstance(v, list):
            items.append((new_key, v))
        else:
            items.append((new_key, v))
    return dict(items)


def _match_key(flat_key, patterns):
    decamel = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", flat_key)
    lowered = decamel.lower().strip()
    normalized = re.sub(r"[_\-\s]+", " ", lowered)
    for pat in patterns:
        pat_norm = re.sub(r"[_\-\s]+", " ", pat.lower())
        if pat_norm == normalized or f" {pat_norm}" in normalized or f"{pat_norm} " in normalized or pat_norm.replace(" ", "") in normalized.replace(" ", ""):
            return True
    return False


def format_vehicle_data(data, max_chars=2800):
    if not isinstance(data, dict):
        return str(data)

    payload = _extract_payload(data)
    while isinstance(payload, dict):
        next_payload = _extract_payload(payload)
        if next_payload is payload:
            break
        payload = next_payload

    if isinstance(payload, str):
        return _format_raw_text(payload, max_chars=max_chars)

    if not isinstance(payload, dict):
        return _format_raw_text(payload, max_chars=max_chars)

    # Filter out empty fields and skips
    payload = {
        k: v for k, v in payload.items()
        if str(k).lower().strip() not in SKIP_RESULT_KEYS and str(k).lower().strip() not in CONTAINER_KEYS
    }

    flat_data = _flatten_dict(payload)
    flat_data = {k: v for k, v in flat_data.items() if not _is_empty_value(v)}

    priority_lines = []
    remaining_lines = []

    priority_configs = [
        ("Vehicle Number", "🚗", ["vehicle number", "registration number", "reg no", "reg_no", "rc number", "rc_number", "rc", "registration_number", "vehicle_no"]),
        ("Owner Name", "👤", ["owner name", "owner_name", "ownerName", "owner"]),
        ("Father's Name", "👴", ["father name", "father_name", "fathername", "father_husband_name", "husband name", "father husband name"]),
        ("Mobile Number", "📞", ["mobile", "phone", "contact", "owner_mobile", "mobile_number", "phone_number"]),
        ("Address", "🏠", ["address", "current_address", "permanent_address", "full_address", "temp_address", "location"]),
        ("Registered RTO", "🏦", ["rto name", "rto_name", "registered rto", "registered_rto", "rto code", "rto_code", "rto"]),
        ("Registration Date", "📅", ["registration date", "registration_date", "reg date", "reg_date", "reg_date_lto"]),
    ]

    matched_keys = set()

    for label, emoji, patterns in priority_configs:
        found_key = None
        for key in flat_data:
            if key in matched_keys:
                continue
            if _match_key(key, patterns):
                found_key = key
                break

        if found_key:
            val = flat_data[found_key]
            priority_lines.append(f"{emoji} *{label}:* {_markdown_code(_compact_value(val, 260))}")
            matched_keys.add(found_key)

    for key, val in flat_data.items():
        if key in matched_keys:
            continue
        label = _human_label(key)
        emoji = _icon_for_key(key)
        remaining_lines.append(f"{emoji} *{label}:* {_markdown_code(_compact_value(val, 180))}")

    all_lines = []
    if priority_lines:
        all_lines.extend(priority_lines)

    if remaining_lines:
        if priority_lines:
            all_lines.append("────────────────")
        all_lines.extend(remaining_lines)

    if not all_lines:
        return "\u26a0\ufe0f *No readable data returned by source.*"

    text = "\n".join(all_lines).strip()
    return _limit_result_text(text, max_chars)


def format_lookup_result(data, cmd=None, display_name=None, max_records=4, max_chars=2800):
    """
    Convert API responses into compact human-readable Telegram Markdown.
    Avoids dumping raw JSON in groups while keeping enough data for quick review.
    """
    if cmd in ["vnum", "vehicle", "rc"]:
        return format_vehicle_data(data, max_chars=max_chars)

    if cmd == "fam":
        payload = _extract_payload(data)
        while isinstance(payload, dict):
            next_payload = _extract_payload(payload)
            if next_payload is payload:
                break
            payload = next_payload
        return format_fam(payload)

    if isinstance(data, dict) and "raw" in data and isinstance(data.get("raw"), str):
        return _format_raw_text(data["raw"], max_chars=max_chars)

    payload = _extract_payload(data)
    while isinstance(payload, dict):
        next_payload = _extract_payload(payload)
        if next_payload is payload:
            break
        payload = next_payload
    if isinstance(payload, str):
        return _format_raw_text(payload, max_chars=max_chars)

    if isinstance(payload, dict) and "raw" in payload and isinstance(payload.get("raw"), str):
        return _format_raw_text(payload["raw"], max_chars=max_chars)

    if isinstance(payload, dict):
        records = [payload]
    elif isinstance(payload, list):
        records = payload
    else:
        records = [payload]

    records = [record for record in records if not _is_empty_value(record)]
    if not records:
        return "\u26a0\ufe0f *No readable data returned by source.*"

    lines = []
    if len(records) > 1:
        lines.append(f"\U0001f4ca *Matches Found:* `{len(records)}`")

    for idx, record in enumerate(records[:max_records], start=1):
        if len(records) > 1:
            lines.append("")
            lines.append(f"\U0001f4a0 *Result {idx}*")
        lines.extend(_format_record(record))

    if len(records) > max_records:
        lines.append("")
        lines.append(f"\U0001f539 *More:* `{len(records) - max_records} additional matches available in PDF`")

    return _limit_result_text("\n".join(lines).strip(), max_chars)


def format_record_html(record, cmd=None):
    from html import escape as html_escape
    if not isinstance(record, dict):
        return f"<code>{html_escape(str(record))}</code>"

    flat_data_all = _flatten_dict(record)
    flat_data_clean = {
        k: v for k, v in flat_data_all.items()
        if str(k).lower().strip() not in SKIP_RESULT_KEYS and str(k).lower().strip() not in CONTAINER_KEYS and not _is_empty_value(v)
    }

    priority_configs = [
        ("Vehicle Number", "🚗", ["vehicle number", "registration number", "reg no", "reg_no", "rc number", "rc_number", "rc", "registration_number", "vehicle_no", "regno"]),
        ("Owner Name", "👤", ["owner name", "owner_name", "ownerName", "owner"]),
        ("Father's Name", "👴", ["father name", "father_name", "fathername", "father_husband_name", "husband name", "father husband name", "ownerfathername", "owner father name"]),
        ("Mobile Number", "📞", ["mobile", "phone", "contact", "owner_mobile", "mobile_number", "phone_number"]),
        ("Address", "🏠", ["address", "current_address", "permanent_address", "full_address", "temp_address", "location", "presentaddress", "present address"]),
        ("Registered RTO", "🏦", ["rto name", "rto_name", "registered rto", "registered_rto", "rto code", "rto_code", "rto", "rtoname"]),
        ("Registration Date", "📅", ["registration date", "registration_date", "reg date", "reg_date", "reg_date_lto", "regdate"]),
    ]

    rows = []
    matched_keys = set()
    displayed_values = set()

    # If it is a vehicle lookup, prioritize key fields first
    if cmd in ["vnum", "vehicle", "rc"]:
        for label, emoji, patterns in priority_configs:
            found_key = None
            for key in flat_data_all:
                if key in matched_keys:
                    continue
                if _match_key(key, patterns):
                    found_key = key
                    break
            if found_key:
                val = flat_data_all[found_key]
                val_str = _compact_value(val, 260)
                rows.append(f"<tr><td>{emoji} <b>{html_escape(label)}</b></td><td><code>{html_escape(val_str)}</code></td></tr>")
                matched_keys.add(found_key)
                if not _is_empty_value(val):
                    displayed_values.add(val_str.strip().lower())

    for key, val in flat_data_clean.items():
        if key in matched_keys:
            continue
        val_str = _compact_value(val, 260)
        val_lower = val_str.strip().lower()
        # Skip duplicate values
        if val_lower in displayed_values:
            continue
        
        label = _human_label(key)
        emoji = _icon_for_key(key)
        rows.append(f"<tr><td>{emoji} <b>{html_escape(label)}</b></td><td><code>{html_escape(val_str)}</code></td></tr>")
        displayed_values.add(val_lower)

    if not rows:
        return "<i>No data fields</i>"

    return f"<table bordered striped>{''.join(rows)}</table>"


def format_lookup_result_html(data, cmd=None, max_records=4):
    from html import escape as html_escape
    payload = _extract_payload(data)
    while isinstance(payload, dict):
        next_payload = _extract_payload(payload)
        if next_payload is payload:
            break
        payload = next_payload

    if isinstance(payload, str):
        try:
            import json
            parsed = json.loads(payload)
            if parsed != payload:
                return format_lookup_result_html(parsed, cmd=cmd, max_records=max_records)
        except:
            pass
        return f"<code>{html_escape(payload)}</code>"

    if isinstance(payload, dict):
        records = [payload]
    elif isinstance(payload, list):
        records = payload
    else:
        records = [payload]

    records = [r for r in records if not _is_empty_value(r)]
    if not records:
        return "⚠️ <i>No readable data returned by source.</i>"

    html_blocks = []
    if len(records) > 1:
        html_blocks.append(f"📊 <b>Matches Found:</b> <code>{len(records)}</code>")

    for idx, record in enumerate(records[:max_records], start=1):
        if len(records) > 1:
            html_blocks.append(f"<br/>💠 <b>Result {idx}</b>")
        html_blocks.append(format_record_html(record, cmd=cmd))

    if len(records) > max_records:
        html_blocks.append(f"<br/>🔹 <i>More: {len(records) - max_records} additional matches available in PDF</i>")

    return "\n".join(html_blocks)


# -------------------------------
# Validate Inputs
# -------------------------------
def validate_input(mode, text):
    text = text.strip()
    
    patterns = {  
        "mobile": r"^\d{10}$",
        "num": r"^\d{10,12}$",
        "gst": r"^[0-9A-Z]{15}$",
        "ifsc": r"^[A-Z]{4}0[A-Z0-9]{6}$",
        "pincode": r"^\d{6}$",
        "vehicle": r"^[A-Z]{2}\d{2}[A-Z]{1,3}\d{3,4}$",
        "rc": r"^[A-Z]{2}\d{2}[A-Z]{1,3}\d{3,4}$",
        "imei": r"^\d{15}$",
        "aadhaar": r"^\d{12}$",
        "adhar": r"^\d{12}$",
        "email": r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$",
        "ip": r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$",
        "insta": r"^[a-zA-Z0-9._]{1,30}$",
        "github": r"^[a-zA-Z0-9-]{1,39}$",
        "pan": r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$",
        "pknum": r"^3\d{9}$",
        "ffuid": r"^\d{5,12}$",
        "ffbanchk": r"^\d{5,12}$",
        "numname": r"^\d{10,12}$",
        "fam": r"^[a-zA-Z0-9._%+-]+@fam$",
        "vnum": r"^[A-Z]{2}\d{2}[A-Z]{1,3}\d{3,4}$",
        "adhar2family": r"^\d{12}$",
        "leak": r"^\d{10}$"
    }

    mode = mode.lower()
    # If it's a dynamic command not in our list, we allow it (Auto-Validate)
    if mode not in patterns:
        return True
        
    if re.fullmatch(patterns[mode], text, re.IGNORECASE if mode not in ["mobile", "num", "pincode", "imei", "aadhaar", "adhar", "pknum", "ffuid", "ffbanchk", "numname", "adhar2family", "leak"] else 0):  
        return True  
    return False

# -------------------------------
# Result Stylish Formatters
# -------------------------------

def format_fam(data):
    if not isinstance(data, dict): return str(data)
    
    name = data.get("name", "N/A")
    fam_id = data.get("fam_id", "N/A")
    phone = data.get("phone", "N/A")
    type_ = data.get("type", "N/A")
    status = "✅ Active" if data.get("status") else "❌ Inactive"
    
    return (
        f"👤 *Name*: `{name}`\n"
        f"🆔 *FAM ID*: `{fam_id}`\n"
        f"📞 *Phone*: `{phone}`\n"
        f"ℹ️ *Type*: `{type_}`\n"
        f"📡 *Status*: {status}"
    )

def format_vnum(data):
    if not isinstance(data, dict): return str(data)
    
    # Filter out copyright
    if "copyright" in data: del data["copyright"]
    
    res = ""
    emoji_map = {
        "Vehicle Number": "🚗", "Owner Name": "👤", "Father's Name": "👴",
        "Address": "🏠", "City Name": "🏙️", "Phone": "📞", 
        "Registered RTO": "🏦", "Registration Date": "📅", "Vehicle Class": "🛡️",
        "Model Name": "🏷️", "Maker Model": "🛠️", "Fuel Type": "⛽",
        "Insurance Company": "📄", "Insurance Upto": "📅", "Insurance Expiry": "📅",
        "Fitness Upto": "💪", "Tax Upto": "💰", "PUC Upto": "💨",
        "request_time": "🕒", "sources_used": "🔍"
    }

    for key, val in data.items():
        if key in ["success", "key_expiry", "api_version"]: continue
        emoji = emoji_map.get(key, "🔹")
        res += f"{emoji} *{key}*: `{val}`\n"
    
    return res.strip()


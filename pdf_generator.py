import io
import re
import unicodedata
from datetime import datetime
from html import escape as html_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


PDF_BRAND_NAME = "OSINT X NAGI"
MAX_ROWS = 520

RAW_LABELS = [
    "Vehicle Number",
    "Owner Name",
    "Father's Name",
    "Father Name",
    "Address",
    "City Name",
    "Registered RTO",
    "Registration Date",
    "Vehicle Class",
    "Maker Model",
    "Chassis Number",
    "Engine Number",
    "Fuel Type",
    "Insurance Company",
    "Insurance Upto",
    "Insurance Expiry",
    "Fitness Upto",
    "PUC Upto",
    "PUC No",
    "PUC Expiry",
    "Owner Serial No",
    "Insurance No",
    "Vehicle Age",
    "Tax Upto",
    "Mobile",
    "Alternate",
    "Name",
    "Email",
    "Circle",
    "Id",
    "ID",
]


def _safe_pdf_text(value) -> str:
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFKC", text)
    replacements = {
        "\u2013": "-",
        "\u2014": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u00a0": " ",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)

    cleaned = []
    for char in text:
        if char in "\n\t":
            cleaned.append(char)
        elif ord(char) < 32:
            cleaned.append(" ")
        elif ord(char) <= 255:
            cleaned.append(char)
        elif unicodedata.category(char).startswith("S"):
            cleaned.append("")
        else:
            cleaned.append("?")

    text = "".join(cleaned)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() or "N/A"


def _field_label(key) -> str:
    text = _safe_pdf_text(key)
    text = re.sub(r"[_\-]+", " ", text)
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    return text.strip().title() or "Field"


def _value_text(value) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, (int, float)):
        return str(value)
    return _safe_pdf_text(value)


def _parse_raw_text(text: str, prefix: str = "") -> list[tuple[str, str]]:
    clean = _safe_pdf_text(text)
    pattern = re.compile(
        r"(?i)\b(" + "|".join(re.escape(label) for label in RAW_LABELS) + r")\s*:\s*"
    )
    matches = list(pattern.finditer(clean))
    if not matches:
        chunks = [part.strip() for part in re.split(r"(?:\n+| {2,})", clean) if part.strip()]
        if not chunks:
            return [(prefix or "Result", clean)]
        return [(f"{prefix or 'Result'} {idx}", chunk) for idx, chunk in enumerate(chunks, 1)]

    rows: list[tuple[str, str]] = []
    for idx, match in enumerate(matches):
        label = _field_label(match.group(1))
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(clean)
        value = clean[start:end].strip(" ;,")
        full_label = f"{prefix} / {label}" if prefix else label
        rows.append((full_label, value or "N/A"))
    return rows


def _flatten_result(value, prefix: str = "") -> list[tuple[str, str]]:
    from utils import SKIP_RESULT_KEYS
    rows: list[tuple[str, str]] = []

    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower().strip() in SKIP_RESULT_KEYS:
                continue
            label = _field_label(key)
            full_label = f"{prefix} / {label}" if prefix else label

            if isinstance(item, (dict, list, tuple)):
                rows.extend(_flatten_result(item, full_label))
            elif label.lower() in {"raw", "result", "data"} and isinstance(item, str):
                rows.extend(_parse_raw_text(item, full_label))
            else:
                rows.append((full_label, _value_text(item)))
        return rows

    if isinstance(value, (list, tuple)):
        if not value:
            return [(prefix or "Result", "No records returned")]

        for idx, item in enumerate(value, 1):
            label = f"Result {idx}" if not prefix else f"{prefix} / Result {idx}"
            if isinstance(item, (dict, list, tuple)):
                rows.extend(_flatten_result(item, label))
            elif isinstance(item, str) and len(item) > 120:
                rows.extend(_parse_raw_text(item, label))
            else:
                rows.append((label, _value_text(item)))
        return rows

    if isinstance(value, str) and len(value) > 120:
        return _parse_raw_text(value, prefix or "Result")

    return [(prefix or "Result", _value_text(value))]


def _paragraph(text, style):
    safe = html_escape(_safe_pdf_text(text), quote=False).replace("\n", "<br/>")
    return Paragraph(safe, style)


def _table_style(header_bg="#0A66C2"):
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F7FAFC")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F7FAFC"), colors.white]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 1), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
        ]
    )


def _draw_page(canvas, doc):
    width, height = A4
    canvas.saveState()

    canvas.setFillColor(colors.HexColor("#07111F"))
    canvas.rect(0, height - 78, width, 78, stroke=0, fill=1)
    canvas.setFillColor(colors.HexColor("#00AEEF"))
    canvas.rect(0, height - 78, width, 4, stroke=0, fill=1)

    canvas.setFont("Helvetica-Bold", 19)
    canvas.setFillColor(colors.white)
    canvas.drawString(36, height - 44, PDF_BRAND_NAME)

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#B6DFFF"))
    canvas.drawRightString(width - 36, height - 36, "CONFIDENTIAL INTELLIGENCE REPORT")
    canvas.drawRightString(width - 36, height - 50, "ETHICAL OSINT USE ONLY")

    canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas.setLineWidth(0.4)
    canvas.line(36, 36, width - 36, 36)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(36, 24, "Generated by OSINT X NAGI")
    canvas.drawRightString(width - 36, 24, f"Page {doc.page}")
    canvas.restoreState()


def generate_intel_report(query_type, query_val, data_dict):
    """
    Generate a polished, readable OSINT PDF report.
    Returns a BytesIO object containing PDF bytes.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=32 * mm,
        bottomMargin=18 * mm,
    )

    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle(
            "NagiTitle",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=25,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "NagiSubtitle",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#64748B"),
            spaceAfter=12,
        ),
        "section": ParagraphStyle(
            "NagiSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=colors.HexColor("#0A66C2"),
            spaceBefore=10,
            spaceAfter=7,
        ),
        "cell": ParagraphStyle(
            "NagiCell",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=8.4,
            leading=10.8,
            textColor=colors.HexColor("#111827"),
        ),
        "cell_bold": ParagraphStyle(
            "NagiCellBold",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8.4,
            leading=10.8,
            textColor=colors.HexColor("#0F172A"),
        ),
        "header_cell": ParagraphStyle(
            "NagiHeaderCell",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=10.5,
            textColor=colors.white,
        ),
        "note": ParagraphStyle(
            "NagiNote",
            parent=base["Italic"],
            fontName="Helvetica-Oblique",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#475569"),
        ),
    }

    generated_at = datetime.now().strftime("%d %b %Y, %I:%M %p")
    query_type_text = _field_label(query_type)
    query_value_text = _value_text(query_val)

    rows = _flatten_result(data_dict)
    total_rows = len(rows)
    if total_rows > MAX_ROWS:
        visible_rows = rows[:MAX_ROWS]
        visible_rows.append(("More Data", f"{total_rows - MAX_ROWS} additional fields were omitted to keep this PDF readable."))
    else:
        visible_rows = rows

    content = [
        Paragraph(f"{PDF_BRAND_NAME} Intel Report", styles["title"]),
        Paragraph(
            f"Generated: {generated_at} | Report Type: {html_escape(query_type_text)} | Status: Verified",
            styles["subtitle"],
        ),
    ]

    summary_data = [
        [_paragraph("Query Type", styles["header_cell"]), _paragraph("Target Query", styles["header_cell"]), _paragraph("Fields", styles["header_cell"])],
        [_paragraph(query_type_text, styles["cell_bold"]), _paragraph(query_value_text, styles["cell"]), _paragraph(str(total_rows), styles["cell"])],
    ]
    summary = Table(summary_data, colWidths=[45 * mm, 82 * mm, 32 * mm], hAlign="LEFT")
    summary.setStyle(_table_style("#0F766E"))
    content.extend([summary, Spacer(1, 10)])

    content.append(Paragraph("Result Data", styles["section"]))
    table_data = [
        [_paragraph("Data Field", styles["header_cell"]), _paragraph("Value", styles["header_cell"])]
    ]
    for label, value in visible_rows:
        table_data.append([_paragraph(label, styles["cell_bold"]), _paragraph(value, styles["cell"])])

    result_table = Table(table_data, colWidths=[58 * mm, 107 * mm], repeatRows=1, hAlign="LEFT")
    result_table.setStyle(_table_style("#0A66C2"))
    content.append(result_table)

    content.extend(
        [
            Spacer(1, 14),
            Paragraph(
                "This report is generated for educational and ethical OSINT use. Verify critical records from official sources before taking action.",
                styles["note"],
            ),
        ]
    )

    doc.build(content, onFirstPage=_draw_page, onLaterPages=_draw_page)
    buffer.seek(0)
    return buffer

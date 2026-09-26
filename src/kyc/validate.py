import re
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "datagen"))
from config import TODAY

HINDI_TO_WESTERN = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩" + "۰۱۲۳۴۵۶۷۸۹",   # Arabic-Indic + Extended Arabic-Indic (Persian/Urdu style)
    "0123456789" + "0123456789"
)

# Field -> expected exact digit length (day-1 lesson: long digit strings get misread silently)
DIGIT_LENGTHS = {"id_number": 12, "license_number": 9, "tax_number": 10}
DATE_FIELDS = {"birth_date", "issue_date", "expiry_date"}

def normalize_digits(text: str) -> str:
    """Arabic-Indic -> Western digits, strip spaces."""
    return text.translate(HINDI_TO_WESTERN).strip()

def normalize_date(text: str):
    """Return a date object from common formats (YYYY/MM/DD, YYYY-MM-DD, DD/MM/YYYY,
    with Arabic-Indic digits), or None if it cannot be parsed."""
    t = normalize_digits(text).replace("-", "/").strip()
    for fmt in ("%Y/%m/%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            continue
    return None

def validate_field(doc_type: str, field: str, extracted: dict) -> dict:
    """extracted = {"value": ..., "legible": ...} from extract.py for one field.
    Returns a dict with: status (ok / format_error / unreadable / blank),
    normalized value, and a short human-readable reason."""
    value, legible = extracted.get("value"), extracted.get("legible", False)

    if value is None:
        if legible:
            return {"status": "blank", "normalized": None, "reason": "field is blank on the document"}
        return {"status": "unreadable", "normalized": None, "reason": "model could not read this field"}
    if field in DATE_FIELDS:
        d = normalize_date(str(value))
        if d is None:
            return {"status": "format_error", "normalized": None,
                     "reason": f"could not parse date from '{value}'"}
        if field != "expiry_date" and d > TODAY:
            return {"status": "format_error", "normalized": d.isoformat(),
                     "reason": f"{field} is in the future, which is not plausible"}
        return {"status": "ok", "normalized": d.isoformat(), "reason": ""}
    if field in DATE_FIELDS:
        d = normalize_date(str(value))
        if d is None:
            return {"status": "format_error", "normalized": None,
                     "reason": f"could not parse date from '{value}'"}
        if d > TODAY:
            return {"status": "format_error", "normalized": d.isoformat(),
                     "reason": "date is in the future"}
        return {"status": "ok", "normalized": d.isoformat(), "reason": ""}

    # text field (names, business name, activity, address): just normalize whitespace
    text = " ".join(str(value).split())
    if not text:
        return {"status": "blank", "normalized": None, "reason": "empty after cleanup"}
    return {"status": "ok", "normalized": text, "reason": ""}

def validate_document(doc_type: str, extracted_fields: dict) -> dict:
    """Run validate_field on every field of one document. Also adds document-level
    checks: issue_date must be before expiry_date when both exist."""
    results = {f: validate_field(doc_type, f, extracted_fields.get(f, {"value": None, "legible": False}))
               for f in extracted_fields}

    doc_flags = []
    issue = results.get("issue_date")
    expiry = results.get("expiry_date")
    if issue and expiry and issue["status"] == "ok" and expiry["status"] == "ok":
        if date.fromisoformat(issue["normalized"]) >= date.fromisoformat(expiry["normalized"]):
            doc_flags.append("issue_date is not before expiry_date")
        if date.fromisoformat(expiry["normalized"]) < TODAY:
            doc_flags.append("document is expired")

    return {"fields": results, "document_flags": doc_flags}

if __name__ == "__main__":
    # quick manual test: python src/kyc/validate.py data/images/clean/P001_id.png id
    import json
    from extract import extract_fields
    sys.stdout.reconfigure(encoding="utf-8")
    img, doc_type = Path(sys.argv[1]), sys.argv[2]
    extracted = extract_fields(img, doc_type)
    result = validate_document(doc_type, extracted)
    print(json.dumps(result, ensure_ascii=False, indent=2))
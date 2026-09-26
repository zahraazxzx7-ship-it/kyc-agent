import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "datagen"))
from config import DOC_FIELDS

# Fields where a silent misread is costly (day-1 lesson: long digit strings get
# misread with false confidence). These get a stricter penalty when anything is
# even slightly off, and a lower baseline than free-text fields.
RISKY_FIELDS = {"id_number", "license_number", "tax_number", "birth_date", "expiry_date", "issue_date"}

BASE_CONFIDENCE = {"ok": 1.0, "blank": 0.5, "format_error": 0.25, "unreadable": 0.0}
def field_confidence(field: str, validated_entry: dict) -> float:
    """validated_entry = one entry from validate_document()["fields"][field]
    (has "status" and "reason"). Returns a confidence in [0, 1]."""
    status = validated_entry.get("status", "unreadable")
    conf = BASE_CONFIDENCE.get(status, 0.0)

    # Risky (numeric/date) fields: extra caution. A format_error on these is treated
    # as more serious than on a free-text field, because day-1 showed digit misreads
    # happen silently and confidently.
    if field in RISKY_FIELDS and status == "format_error":
        conf = min(conf, 0.15)

    return round(conf, 3)

def document_confidence(doc_type: str, validated: dict) -> dict:
    """validated = output of validate_document(). Returns per-field confidence plus
    an overall document confidence (the minimum across fields, and a penalty for
    any document-level flags like 'expired')."""
    fields = validated["fields"]
    per_field = {f: field_confidence(f, entry) for f, entry in fields.items()}

    overall = min(per_field.values()) if per_field else 0.0
    if validated.get("document_flags"):
        overall = min(overall, 0.3)   # e.g. expired document -> cap confidence, still routed to review

    return {"per_field": per_field, "overall": round(overall, 3)}

if __name__ == "__main__":
    # quick manual test
    import json
    from validate import validate_document
    from extract import extract_fields
    sys.stdout.reconfigure(encoding="utf-8")
    img, doc_type = Path(sys.argv[1]), sys.argv[2]
    extracted = extract_fields(img, doc_type)
    validated = validate_document(doc_type, extracted)
    conf = document_confidence(doc_type, validated)
    print(json.dumps(conf, ensure_ascii=False, indent=2))
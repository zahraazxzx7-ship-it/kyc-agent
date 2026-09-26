import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
from pipeline import process_identity
from confidence import document_confidence

# Below this, a document/identity is routed to a human reviewer instead of passed
# automatically. Chosen to be strict: ANY field below this on ANY document forces
# review, because day-1 showed the model can be confidently wrong on digit fields.
CONFIDENCE_THRESHOLD = 0.7

FIELD_LABELS_AR = {   # for the reviewer summary, in Arabic
    "full_name": "الاسم الرباعي (الهوية)", "mother_name": "اسم الأم", "birth_date": "تاريخ الميلاد",
    "id_number": "رقم الهوية", "issue_date": "تاريخ الإصدار", "expiry_date": "تاريخ الانتهاء",
    "business_name": "اسم المحل", "owner_name": "اسم المالك (الإجازة)", "license_number": "رقم الإجازة",
    "activity": "نوع النشاط", "address": "العنوان",
    "taxpayer_name": "اسم المكلف (الضريبية)", "tax_number": "الرقم الضريبي",
}

def decide_identity(person_id: str, source: str = "clean") -> dict:
    """Run the full pipeline for one identity and produce a final PASS/REVIEW
    decision with a human-readable reason list for the reviewer."""
    report = process_identity(person_id, source)

    doc_confidences = {}
    reasons = []
    for doc_type, doc_report in report["documents"].items():
        conf = document_confidence(doc_type, doc_report["validated"])
        doc_confidences[doc_type] = conf

        for field, score in conf["per_field"].items():
            if score < CONFIDENCE_THRESHOLD:
                entry = doc_report["validated"]["fields"][field]
                label = FIELD_LABELS_AR.get(field, field)
                reasons.append(f"{label}: {entry['reason'] or entry['status']} (confidence {score})")

        for flag in doc_report["validated"]["document_flags"]:
            reasons.append(f"{doc_type}: {flag}")

    for flag in report["crosscheck"]["flags"]:
        reasons.append(flag)

    lowest_confidence = min(c["overall"] for c in doc_confidences.values())
    decision = "PASS" if not reasons and lowest_confidence >= CONFIDENCE_THRESHOLD else "REVIEW"

    return {
        "person_id": person_id,
        "source": source,
        "decision": decision,
        "lowest_document_confidence": lowest_confidence,
        "reviewer_summary": reasons if reasons else ["all fields read with high confidence, no flags"],
        "document_confidences": doc_confidences,
        "full_report": report,
    }

if __name__ == "__main__":
    # usage: python src/kyc/decide.py P001 [clean|camera]
    sys.stdout.reconfigure(encoding="utf-8")
    person_id = sys.argv[1]
    source = sys.argv[2] if len(sys.argv) > 2 else "clean"
    result = decide_identity(person_id, source)
    # print a short view by default; pass --full for everything
    if "--full" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        short = {k: v for k, v in result.items() if k != "full_report"}
        print(json.dumps(short, ensure_ascii=False, indent=2))
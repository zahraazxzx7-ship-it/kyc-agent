import json
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
sys.path.append(str(Path(__file__).resolve().parents[2] / "datagen"))
from extract import extract_fields
from validate import validate_document
from crosscheck import crosscheck_identity
from config import ROOT

# Map each document type to the field that holds the person's full name on it,
# used for cross-checking identity across documents.
NAME_FIELD = {"id": "full_name", "owner": None, "license": "owner_name", "tax": "taxpayer_name"}

IMAGE_DIRS = {
    "clean": ROOT / "data/images/clean",
    "camera": ROOT / "data/images/camera",
}

def find_image(person_id: str, doc_type: str, source: str = "clean") -> Path:
    """Locate the image file for a document. source: 'clean' or 'camera'."""
    path = IMAGE_DIRS[source] / f"{person_id}_{doc_type}.png"
    if not path.exists():
        raise FileNotFoundError(f"no image found at {path}")
    return path

def process_identity(person_id: str, source: str = "clean") -> dict:
    """Run extract -> validate for each of the 3 documents, then crosscheck names
    across them. Returns one combined report for the identity."""
    doc_reports = {}
    for doc_type in ("id", "license", "tax"):
        img_path = find_image(person_id, doc_type, source)
        extracted = extract_fields(img_path, doc_type)
        validated = validate_document(doc_type, extracted)
        doc_reports[doc_type] = {"image": str(img_path.relative_to(ROOT)),
                                  "extracted": extracted, "validated": validated}
        time.sleep(3)   # stay under the free-tier 15 requests/minute limit

    id_name = doc_reports["id"]["validated"]["fields"].get("full_name", {}).get("normalized")
    license_name = doc_reports["license"]["validated"]["fields"].get("owner_name", {}).get("normalized")
    tax_name = doc_reports["tax"]["validated"]["fields"].get("taxpayer_name", {}).get("normalized")
    license_activity = doc_reports["license"]["validated"]["fields"].get("activity", {}).get("normalized")
    tax_activity = doc_reports["tax"]["validated"]["fields"].get("activity", {}).get("normalized")
    cross = crosscheck_identity(id_name or "", license_name or "", tax_name or "",
                                 license_activity, tax_activity)

    return {"person_id": person_id, "source": source, "documents": doc_reports, "crosscheck": cross}

if __name__ == "__main__":
    # usage: python src/kyc/pipeline.py P001 [clean|camera]
    sys.stdout.reconfigure(encoding="utf-8")
    person_id = sys.argv[1]
    source = sys.argv[2] if len(sys.argv) > 2 else "clean"
    report = process_identity(person_id, source)
    print(json.dumps(report, ensure_ascii=False, indent=2))
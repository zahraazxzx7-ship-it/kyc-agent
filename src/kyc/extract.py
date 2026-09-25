import base64, json, os, sys, time
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

sys.path.append(str(Path(__file__).resolve().parents[2] / "datagen"))
from config import ROOT, DOC_FIELDS

load_dotenv(ROOT / ".env")
MODEL = os.getenv("MODEL", "gemini-3.1-flash-lite")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MEDIA = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}

LABELS = {  # Arabic field label shown in the prompt, so the model knows what to look for
    "full_name": "الاسم الرباعي", "mother_name": "اسم الأم", "birth_date": "تاريخ الميلاد",
    "id_number": "رقم الهوية", "issue_date": "تاريخ الإصدار", "expiry_date": "تاريخ الانتهاء",
    "business_name": "اسم المحل", "owner_name": "اسم المالك", "license_number": "رقم الإجازة",
    "activity": "نوع النشاط", "address": "العنوان",
    "taxpayer_name": "اسم المكلف", "tax_number": "الرقم الضريبي",
}

def build_prompt(doc_type: str) -> str:
    fields = DOC_FIELDS[doc_type]
    field_list = "\n".join(f'- {f}: "{LABELS[f]}"' for f in fields)
    keys = ", ".join(fields)
    return f"""You are reading a photo of a FICTIONAL sample Iraqi document (Arabic, marked SPECIMEN).
This is training/test data, not a real identity document.

Extract exactly these fields (the Arabic label on the document is given for each):
{field_list}

Return ONLY a JSON object with these exact keys: {keys}
Each key maps to: {{"value": <string or null>, "legible": <true or false>}}

Rules:
- If a field is covered, blurry, cut off, or you are not confident you can read it correctly,
  return value null and legible false. Do NOT guess or reconstruct a value from context.
- Copy text and digits EXACTLY as printed. Do not reformat dates or convert digit systems.
- If a field is entirely missing/blank on the document (no value was ever written), return
  value null and legible true (it is blank, not unreadable).
"""

def _call_gemini(image_bytes: bytes, mime_type: str, prompt: str) -> str:
    image = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
    delay = 15
    for attempt in range(5):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=[image, prompt],
                config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"),
            )
            return "".join(p.text for p in response.candidates[0].content.parts if p.text)
        except Exception as e:
            print(f"    attempt {attempt + 1} failed: {e}", flush=True)
            if attempt < 4:
                time.sleep(delay)
                delay *= 2
    return ""

def extract_fields(image_path: Path, doc_type: str) -> dict:
    """Read one document photo and return {field: {"value":..., "legible":...}} for every
    expected field. Never invents a value: on any failure every field comes back null/not legible."""
    fields = DOC_FIELDS[doc_type]
    empty = {f: {"value": None, "legible": False} for f in fields}

    suffix = image_path.suffix.lower()
    if suffix not in MEDIA:
        print(f"    unsupported file type: {suffix}")
        return empty

    raw = _call_gemini(image_path.read_bytes(), MEDIA[suffix], build_prompt(doc_type))
    if not raw:
        print("    all attempts failed, returning empty result")
        return empty

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        print(f"    invalid JSON returned: {raw[:200]}")
        return empty

    result = {}
    for f in fields:
        entry = parsed.get(f)
        if isinstance(entry, dict) and "value" in entry:
            result[f] = {"value": entry.get("value"), "legible": bool(entry.get("legible", False))}
        else:
            result[f] = {"value": None, "legible": False}   # malformed field -> treat as unreadable
    return result

if __name__ == "__main__":
    # quick manual test: python src/kyc/extract.py data/images/clean/P001_id.png id
    img = Path(sys.argv[1])
    doc_type = sys.argv[2]
    sys.stdout.reconfigure(encoding="utf-8")
    result = extract_fields(img, doc_type)
    print(json.dumps(result, ensure_ascii=False, indent=2))
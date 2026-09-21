import json, os, sys, time
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

sys.stdout.reconfigure(encoding="utf-8")   # so Arabic prints correctly on Windows
load_dotenv()
MODEL = os.getenv("MODEL", "gemini-3.5-flash")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

PROMPT = """You are reading a photo of a FICTIONAL sample Iraqi ID card (Arabic).
Return ONLY a JSON object with these keys:
full_name, mother_name, birth_date, id_number, expiry_date
Each key maps to: {"value": <string or null>, "legible": <true or false>}
Rules:
- If a field is covered, blurry or cut off, return value null and legible false.
- NEVER guess or complete a field from context.
- Copy digits exactly as printed (keep Arabic-Indic digits if printed).
"""

MEDIA = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}

def read_document(path: Path) -> str:
    image = types.Part.from_bytes(data=path.read_bytes(),
                                  mime_type=MEDIA[path.suffix.lower()])
    for attempt in range(3):                       # free tier can rate-limit us
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=[image, PROMPT],
                config=types.GenerateContentConfig(
                    temperature=0,
                    response_mime_type="application/json",
                ),
            )
            return response.text
        except Exception as e:
            print(f"  attempt {attempt + 1} failed: {e}")
            time.sleep(20)
    return ""

if __name__ == "__main__":
    out = []
    for img in sorted(Path("data/smoke").glob("*")):
        if img.suffix.lower() not in MEDIA:
            continue
        raw = read_document(img)
        try:
            parsed = json.loads(raw)
            status = "valid JSON"
        except (json.JSONDecodeError, TypeError):
            parsed, status = raw, "INVALID JSON"
        print(f"{img.name}: {status}")
        out.append({"image": img.name, "status": status, "result": parsed})
        time.sleep(5)                              # stay under the free rate limit
    Path("data/smoke/results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved to data/smoke/results.json")
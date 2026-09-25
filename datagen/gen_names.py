import json, os, sys, time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from config import ROOT, N_PEOPLE, N_LLM, ACTIVITIES

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv(ROOT / ".env")
MODEL = os.getenv("MODEL", "gemini-3.5-flash")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

ACTS = [ACTIVITIES[i % len(ACTIVITIES)] for i in range(N_LLM)]
ACT_LINES = "\n".join(f"{i + 1}: {a}" for i, a in enumerate(ACTS))

PROMPT = f"""Generate {N_LLM} FICTIONAL Iraqi people for synthetic test documents.
Return ONLY a JSON array of {N_LLM} objects with these keys:
- index: integer 1..{N_LLM}, matching the activity list below
- full_name: Arabic four-part Iraqi name (given name, father, grandfather, family/tribal surname)
- mother_name: Arabic, two words (her given name + her father's name)
- business_name: Arabic, a plausible small-shop name that fits the person's activity
- address: Arabic, "governorate - district - street" with an invented street name or number

Rules:
- Mix common and less common names; at least a quarter should be uncommon.
- Include several names starting with عبد (e.g. عبد الله, عبد الرحمن), some with أ or إ, and some surnames ending in ي or ة.
- Reflect the diversity of Iraq across governorates and communities.
- No famous people, politicians or public figures. All names different. Businesses fictional.

Activities by index:
{ACT_LINES}
"""

def call() -> str:
    r = client.models.generate_content(
        model=MODEL, contents=PROMPT,
        config=types.GenerateContentConfig(temperature=1.0, response_mime_type="application/json"),
    )
    return "".join(p.text for p in r.candidates[0].content.parts if p.text)

def ok(p) -> bool:
    return (isinstance(p, dict)
            and isinstance(p.get("index"), int) and 1 <= p["index"] <= N_LLM
            and all(isinstance(p.get(k), str) and p[k].strip()
                    for k in ("full_name", "mother_name", "business_name", "address"))
            and len(p["full_name"].split()) >= 3)

people, seen = [], set()
for attempt in range(3):
    try:
        for p in json.loads(call()):
            if not ok(p) or p["full_name"].strip() in seen:
                continue
            seen.add(p["full_name"].strip())
            people.append({
                "full_name": p["full_name"].strip(),
                "mother_name": p["mother_name"].strip(),
                "business_name": p["business_name"].strip(),
                "address": p["address"].strip(),
                "activity": ACTS[p["index"] - 1],   # activity assigned by us, not trusted from the LLM
            })
        break
    except Exception as e:
        print(f"attempt {attempt + 1} failed: {e}")
        time.sleep(20)

if len(people) < N_PEOPLE:
    sys.exit(f"Only {len(people)} valid people, need {N_PEOPLE}. Run again.")

out = ROOT / "data" / "raw" / "people_llm.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(people, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"saved {len(people)} people to {out}")
for p in people[:10]:
    print(" ", p["full_name"], "|", p["mother_name"], "|", p["business_name"])
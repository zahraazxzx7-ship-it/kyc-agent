import json, re, sys
from config import ROOT

sys.stdout.reconfigure(encoding="utf-8")

CONDITION_BY_PHONE = {
    "phone1": "normal light, straight angle",
    "phone2": "dim light",
    "phone3": "tilted angle",
}

phys_dir = ROOT / "data" / "images" / "physical"
pattern = re.compile(r"^(P\d{3})_(id|license|tax)_(phone[123])\.jpg$")

entries = []
skipped = []
for f in sorted(phys_dir.glob("*.jpg")):
    m = pattern.match(f.name)
    if not m:
        skipped.append(f.name)
        continue
    person_id, doc_type, phone = m.groups()
    entries.append({
        "person_id": person_id,
        "doc_type": doc_type,
        "file": f.name,
        "condition": CONDITION_BY_PHONE[phone],
    })

out = phys_dir.parent / "physical_manifest.json"
out.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"saved {len(entries)} entries -> {out}")
people = sorted(set(e["person_id"] for e in entries))
print("people covered:", people)
if skipped:
    print("WARNING: files that did not match the expected naming pattern:")
    for s in skipped:
        print(" -", s)
import json, random, sys
from collections import Counter
from datetime import date, timedelta
from config import ROOT, SEED, TODAY, SCENARIOS, ACTIVITIES

sys.stdout.reconfigure(encoding="utf-8")
rng = random.Random(SEED)

def make_variant(name):
    words = name.split()
    for i, w in enumerate(words[:-1]):
        if w == "عبد":
            return " ".join(words[:i] + [w + words[i + 1]] + words[i + 2:])
    for i, w in enumerate(words):
        if w.startswith("عبدال"):
            return " ".join(words[:i] + ["عبد", w[3:]] + words[i + 1:])
    v = name.replace("أ", "ا").replace("إ", "ا")
    if v != name:
        return v
    v = " ".join(w[:-1] + "ه" if w.endswith("ة") else w for w in words)
    if v != name:
        return v
    v = " ".join(w[:-1] + "ى" if w.endswith("ي") else w for w in words)
    return v if v != name else None

def make_mismatch(name, other):
    r = " ".join(name.split()[:2] + other.split()[-2:])
    return r if r != name else other

def rand_date(a, b):
    return a + timedelta(days=rng.randint(0, (b - a).days))

def plus_years(d, y):
    return d.replace(year=d.year + y, day=min(d.day, 28))

def digits(n):
    return str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(n - 1))

def style():
    return "arabic" if rng.random() < 0.4 else "western"

def hw(keys):
    return keys if rng.random() < 0.35 else []

FLAGS = {
    "clean": [], "spelling_variant": [],
    "name_mismatch": ["name_mismatch"], "expired_id": ["id_expired"],
    "expired_license": ["license_expired"],
    "missing_field": ["missing_field:license.expiry_date"],
    "activity_mismatch": ["activity_mismatch"],
}

def build(person, scenario, all_people):
    name = person["full_name"]
    birth = rand_date(date(1966, 1, 1), date(2003, 12, 28))
    id_issue = (rand_date(date(2012, 1, 1), date(2015, 12, 28)) if scenario == "expired_id"
                else rand_date(date(2019, 1, 1), date(2025, 12, 28)))
    lic_issue = (rand_date(date(2020, 1, 1), date(2022, 12, 28)) if scenario == "expired_license"
                 else rand_date(date(2024, 1, 1), date(2026, 6, 28)))
    tax_issue = rand_date(date(2019, 1, 1), date(2025, 12, 28))

    owner = name
    if scenario == "spelling_variant":
        owner = make_variant(name)
    elif scenario == "name_mismatch":
        other = rng.choice([p for p in all_people if p["full_name"] != name])
        owner = make_mismatch(name, other["full_name"])

    tax_activity = person["activity"]
    if scenario == "activity_mismatch":
        tax_activity = rng.choice([a for a in ACTIVITIES if a != person["activity"]])

    lic_expiry = None if scenario == "missing_field" else plus_years(lic_issue, 3).isoformat()

    docs = {
        "id": {"digits": style(), "handwritten_fields": [], "fields": {
            "full_name": name, "mother_name": person["mother_name"],
            "birth_date": birth.isoformat(), "id_number": digits(12),
            "issue_date": id_issue.isoformat(), "expiry_date": plus_years(id_issue, 10).isoformat()}},
        "license": {"digits": style(), "handwritten_fields": hw(["owner_name", "license_number"]), "fields": {
            "business_name": person["business_name"], "owner_name": owner,
            "license_number": digits(9), "activity": person["activity"], "address": person["address"],
            "issue_date": lic_issue.isoformat(), "expiry_date": lic_expiry}},
        "tax": {"digits": style(), "handwritten_fields": hw(["taxpayer_name", "tax_number"]), "fields": {
            "taxpayer_name": name, "tax_number": digits(10), "activity": tax_activity,
            "issue_date": tax_issue.isoformat()}},
    }
    flags = FLAGS[scenario]
    return {"scenario": scenario, "expected_decision": "REVIEW" if flags else "PASS",
            "expected_flags": flags, "documents": docs}

people = json.loads((ROOT / "data/raw/people_llm.json").read_text(encoding="utf-8"))
rng.shuffle(people)
pool = people[:]

plan = ["spelling_variant"] * SCENARIOS["spelling_variant"]
for s, n in SCENARIOS.items():
    if s != "spelling_variant":
        plan += [s] * n

identities = []
for scenario in plan:
    if scenario == "spelling_variant":
        k = next((k for k, p in enumerate(pool) if make_variant(p["full_name"])), None)
        if k is None:
            sys.exit("Not enough names with a possible spelling variant. Re-run gen_names.py.")
        person = pool.pop(k)
    else:
        person = pool.pop(0)
    identities.append(build(person, scenario, people))

rng.shuffle(identities)
for i, x in enumerate(identities):
    x["person_id"] = f"P{i + 1:03d}"

pattern = ["test", "dev", "calib", "test", "calib", "dev", "test", "calib", "dev", "test"]
for s in SCENARIOS:
    group = [x for x in identities if x["scenario"] == s]
    for i, x in enumerate(group):
        x["split"] = pattern[i % 10]

ids = [x["documents"]["id"]["fields"]["id_number"] for x in identities]
assert len(set(ids)) == len(ids), "duplicate ID numbers"
for x in identities:
    d = x["documents"]
    assert (date.fromisoformat(d["id"]["fields"]["expiry_date"]) < TODAY) == (x["scenario"] == "expired_id")
    le = d["license"]["fields"]["expiry_date"]
    if le:
        assert (date.fromisoformat(le) < TODAY) == (x["scenario"] == "expired_license")

out = ROOT / "data" / "truth" / "identities.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(identities, ensure_ascii=False, indent=2), encoding="utf-8")

print("saved", len(identities), "identities ->", out)
print("splits:", dict(Counter(x["split"] for x in identities)))
for s in SCENARIOS:
    print(f"  {s:18}", dict(Counter(x["split"] for x in identities if x["scenario"] == s)))
import re
import sys
from pathlib import Path

def normalize_name(name: str) -> str:
    """Collapse common Iraqi Arabic spelling variants so they compare equal:
    - alef variants (أ إ آ -> ا)
    - taa marbuta / haa (ة -> ه)
    - alef maqsura / yaa (ى -> ي)
    - 'عبد X' vs 'عبدX' (merge/split after عبد)
    - strip diacritics and extra whitespace
    """
    if not name:
        return ""
    t = name.strip()
    t = re.sub(r"[\u064B-\u0652]", "", t)          # strip Arabic diacritics (tashkeel)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    t = t.replace("ة", "ه")
    t = t.replace("ى", "ي")
    t = re.sub(r"\bعبد\s+", "عبد", t)               # "عبد الله" -> "عبدالله"
    t = re.sub(r"\s+", " ", t).strip()
    return t

def name_tokens(name: str) -> list:
    return normalize_name(name).split()

def compare_names(name_a: str, name_b: str) -> dict:
    """Compare two full names (expected 3-4 tokens each: given, father, grandfather,
    [surname]). Returns a verdict:
    - "match": identical after normalization
    - "spelling_variant": same tokens, only normalization differences (safe to pass)
    - "partial_match": first two tokens match, rest differ (could still be a real
      mismatch -- e.g. same person with surname typo, OR a different person who
      shares a father's name -- so this is NOT auto-passed, always reviewed)
    - "mismatch": first two tokens differ -> very likely a different person
    """
    if not name_a or not name_b:
        return {"verdict": "mismatch", "reason": "one of the names is missing"}

    raw_equal = name_a.strip() == name_b.strip()
    norm_a, norm_b = normalize_name(name_a), normalize_name(name_b)

    if norm_a == norm_b:
        return {"verdict": "match" if raw_equal else "spelling_variant",
                "reason": "identical" if raw_equal else "only spelling/diacritic differences"}

    tokens_a, tokens_b = name_tokens(name_a), name_tokens(name_b)
    if len(tokens_a) >= 2 and len(tokens_b) >= 2 and tokens_a[:2] == tokens_b[:2]:
        return {"verdict": "partial_match",
                "reason": "given name and father's name match, rest differs -- needs human review"}

    return {"verdict": "mismatch", "reason": "given name or father's name differ -- likely a different person"}

def crosscheck_identity(id_name: str, license_name: str, tax_name: str) -> dict:
    """Cross-check the person's name across all three documents.
    id vs tax should always be the exact same person's own name.
    id vs license (owner_name) may legitimately differ in spelling only."""
    id_vs_tax = compare_names(id_name, tax_name)
    id_vs_license = compare_names(id_name, license_name)

    flags = []
    if id_vs_tax["verdict"] not in ("match", "spelling_variant"):
        flags.append(f"ID name vs tax card name: {id_vs_tax['verdict']} -- {id_vs_tax['reason']}")
    if id_vs_license["verdict"] not in ("match", "spelling_variant"):
        flags.append(f"ID name vs license owner name: {id_vs_license['verdict']} -- {id_vs_license['reason']}")

    return {"id_vs_tax": id_vs_tax, "id_vs_license": id_vs_license, "flags": flags}

if __name__ == "__main__":
    # quick manual test: python src/kyc/crosscheck.py "عبد الله جاسم" "عبدالله جاسم" "عبد الله جاسم"
    sys.stdout.reconfigure(encoding="utf-8")
    id_name, license_name, tax_name = sys.argv[1], sys.argv[2], sys.argv[3]
    import json
    print(json.dumps(crosscheck_identity(id_name, license_name, tax_name), ensure_ascii=False, indent=2))
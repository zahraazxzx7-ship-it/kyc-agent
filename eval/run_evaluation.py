import json
import sys
import time
from pathlib import Path
from collections import Counter

sys.path.append(str(Path(__file__).resolve().parents[1] / "src" / "kyc"))
sys.path.append(str(Path(__file__).resolve().parents[1] / "datagen"))
from decide import decide_identity
from config import ROOT

def run_split(split: str, source: str = "clean", limit=None):
    identities = json.loads((ROOT / "data/truth/identities.json").read_text(encoding="utf-8"))
    targets = [x for x in identities if x["split"] == split]
    if limit:
        targets = targets[:limit]

    results = []
    for i, x in enumerate(targets, 1):
        pid = x["person_id"]
        print(f"[{i}/{len(targets)}] {pid} ({x['scenario']})...", flush=True)
        try:
            decision = decide_identity(pid, source)
        except Exception as e:
            print(f"  ERROR: {e}")
            decision = {"person_id": pid, "decision": "ERROR", "reviewer_summary": [str(e)]}
        results.append({
            "person_id": pid, "scenario": x["scenario"],
            "expected": x["expected_decision"], "actual": decision["decision"],
            "correct": decision["decision"] == x["expected_decision"],
            "reviewer_summary": decision.get("reviewer_summary", []),
        })
        time.sleep(1)   # be gentle with the free tier across many calls

    return results

def summarize(results):
    total = len(results)
    correct = sum(r["correct"] for r in results)
    confusion = Counter((r["expected"], r["actual"]) for r in results)
    by_scenario = {}
    for r in results:
        s = r["scenario"]
        by_scenario.setdefault(s, {"total": 0, "correct": 0})
        by_scenario[s]["total"] += 1
        by_scenario[s]["correct"] += r["correct"]

    print("\n" + "=" * 50)
    print(f"Overall accuracy: {correct}/{total} = {correct/total:.1%}")
    print("\nConfusion (expected -> actual):")
    for (exp, act), n in sorted(confusion.items()):
        print(f"  {exp:8} -> {act:8}: {n}")
    print("\nBy scenario:")
    for s, v in sorted(by_scenario.items()):
        print(f"  {s:20} {v['correct']}/{v['total']}")

    mistakes = [r for r in results if not r["correct"]]
    if mistakes:
        print("\nMistakes:")
        for r in mistakes:
            print(f"  {r['person_id']} ({r['scenario']}): expected {r['expected']}, got {r['actual']}")
            for reason in r["reviewer_summary"]:
                print(f"    - {reason}")

if __name__ == "__main__":
    # usage: python eval/run_evaluation.py dev [clean|camera] [limit]
    sys.stdout.reconfigure(encoding="utf-8")
    split = sys.argv[1] if len(sys.argv) > 1 else "dev"
    source = sys.argv[2] if len(sys.argv) > 2 else "clean"
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else None

    results = run_split(split, source, limit)
    summarize(results)

    out = ROOT / "eval" / f"results_{split}_{source}.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nsaved -> {out}")
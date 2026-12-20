"""Check local evidence and optionally regrade both transfer panels offline."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog/studies.json"
CATALOG_DIGEST = "cd67f5230eb7fd0e8b87b378a68e3ea642141856e16cc2e6f3463dfd2db4a48f"


def require(ok, label):
    if not ok:
        raise ValueError("Evidence mismatch in " + label)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((ROOT / name).read_bytes())


def catalog():
    require(digest(CATALOG) == CATALOG_DIGEST, "catalog/studies.json")
    studies = read("catalog/studies.json")["studies"]
    ids = {s["id"] for s in studies}
    require(len(ids) == len(studies) and all(f"engine-cycle-{i}" in ids for i in range(1, 11)),
            "cycle index")
    checked = set()
    for study in studies:
        require(bool(study["files"]) == (study["level"] != "ledger"), study["id"])
        for name, expected in study["files"].items():
            path = ROOT / name
            require(path.resolve().is_relative_to(ROOT) and not path.is_symlink()
                    and path.is_file() and digest(path) == expected, name)
            checked.add(name)
    for folder, counts, statuses in (
        ("cycle9_generalization/challenge", [(141,46,249), (167,6,224), (145,6,246)], 2160),
        ("cycle10_generalization", [(297,6,615)] * 4, 5376),
    ):
        audit = read(f"research/{folder}/audit-results.json")
        require(audit["verified_statuses"] == audit["explicit_enumeration_statuses"] == statuses, folder)
        totals = [tuple(m["counts"][k] for k in ("correct","wrong","withheld"))
                  for m in audit["methods"].values()]
        require(totals == counts, folder)
    material = read("research/cycle10_emergence/audit.json")
    require(material["verified"]["linear_history_scalar_symbols"] == 5952, "material")
    require(material["arms"]["brace"]["high_readout_differs"] == 0, "material control")
    boolean = "research/cycle10_emergence/context_challenge/"
    require(read(boolean+"memory-audit.json")["status"] == "FAIL"
            and read(boolean+"memory-audit-corrected.json")["status"] == "PASS", "timing correction")
    print(f"Checked {len(ids)} catalog entries and {len(checked)} distinct files. "
          "Historical aggregates checked as records only.", flush=True)


def regrade():
    # Run only the original grading routines. This path does not check a local
    # Engine build or recreate the process transcripts and runtime measurements.
    from verify_transfer import verify
    primary = ROOT / "studies/transfer/formal-01/receipt.json"
    verify(primary)
    secondary = ROOT / "studies/budget"
    spec = importlib.util.spec_from_file_location("budget", secondary / "study.py")
    budget = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(budget)
    manifest = secondary / "registration.json"
    result = read("studies/budget/formal/summary.json")
    require(result["manifest"] == digest(manifest), "budget registration")
    cases = [json.loads(line) for line in (secondary / "formal/trials.jsonl").read_bytes().splitlines()]
    seen, repeats = {}, []
    for case in cases:
        require(case["scores"] == budget.evaluate(case, seen, repeats), "budget scores")
    require(result["summary"] == budget.grade(cases, False) and result["repeats"] == repeats,
            "budget summary")
    print(f"Verified {len(cases)} secondary cases. No Engine executable was used.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regrade", action="store_true", help="recompute both synthetic panel studies")
    args = parser.parse_args()
    catalog()
    if args.regrade:
        regrade()

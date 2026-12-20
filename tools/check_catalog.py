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
    data = read("catalog/studies.json")
    base = {k:data[k] for k in ("schema","studies")}
    original = (json.dumps(base,indent=2,ensure_ascii=False)+"\n").encode()
    require(hashlib.sha256(original).hexdigest()==CATALOG_DIGEST, "original ledger")
    require(digest(CATALOG)=="24ed347fb5a74d1e34f7e1ed2753d44887dee051c8dff21b29c0558b36b2ecd0", "extended study record")
    study_record()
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



def study_record():
    """Validate the dated editorial projection separately from the original 17 records."""
    data = read("catalog/studies.json")
    rows = data["record"]
    latest = data["latest_cycle"]
    require([r["cycle"] for r in rows] == list(range(11,latest+1)), "missing study")
    for r in rows:
        require(r["source"] in (f"catalog/cycle{r['cycle']}.json", f"data/cycle{r['cycle']}-sources.json"), "source")
        require(digest(ROOT/r["source"]) == r["sha256"], r["source"])
        require((ROOT/r["page"].split("#")[0]).is_file(), "no study page")
        if r["cycle"] <= 14:
            continue
        v = read(r["source"])
        require(v["id"] == r["cycle"] and v["question"] == r["question"], "study mismatch")
        for metric in v["metrics"]:
            require(metric["distinct_ids"] <= metric["positions"] and
                    metric["cpu_ms"][metric["best_conventional"]] > 0, "cost denominator")
    for file in ("index.html","updates.html","science.html"):
        text = (ROOT/file).read_text()
        require(f'data-latest="{latest}"' in text and f'href="cycle-{latest}.html"' in text, file)
    def total(n, field):
        return sum(p[field] for p in read(f"catalog/cycle{n}.json")["metrics"])
    require([total(16,k) for k in ("positions","accepted","reuse_requests")] == [1796,265,985], "16 counts")
    for n, a, b in ((15,720,656),(16,1796,1684),(17,526,478),(18,566,518)):
        require((total(n,"positions"),total(n,"distinct_ids")) == (a,b), f"{n} prefixes")
    timing = read("catalog/cycle17.json")["metrics"][0]["separate_n11_median_us"]
    require(round(timing["disabled"][0]/timing["candidate"][0],1) == 11.7
            and timing["generic"][0] < timing["candidate"][0], "17 controls")
    keys = ("proposed","verified","rejected","strict","later_uses","changed","unused",
            "depth_two","reused_depth_two","depth_two_applications")
    require([total(18,k) for k in keys] == [289,271,18,235,708,664,163,17,3,7], "18 counts")
    panels = read("catalog/cycle18.json")["metrics"]
    require(panels[0]["recorded_work"] == dict(candidate=142,ordinary=142,disabled=159), "18 example")
    for m, overhead, saving in zip(panels, (34.4,30.5), (13.5,15.9), strict=True):
        c, a = m["cpu_ms"], m["application_cpu_ms"]
        require(m["proposed"] == m["verified"] + m["rejected"] and
                m["reused"] + m["unused"] == m["verified"] and
                round((c["candidate"]/c[m["best_conventional"]]-1)*100,1) == overhead and
                round((1-a["candidate"]/a["direct"])*100,1) == saving, "18 comparisons")
    print(f"Study extracts through Cycle {latest} match their record. Aggregate checks only.")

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

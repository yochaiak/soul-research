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
    require(digest(CATALOG)=="29d3b35aac460657c0029f7d933a5cf91bb977405e5c05d0901e6b27271fa260", "extended study record")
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
    panels = read("catalog/cycle19.json")["metrics"]
    require([total(19,k) for k in ("parent_enabled_events","later_used_enabled_events","repeated_answer_checks","matched_traces")] == [34,15,12864,312], "19 events and repeats")
    for p, gain, passes in zip(panels, (20.76,19.98), (True,False), strict=True):
        require(p["proposed"] == p["verified"] + p["rejected"] and
                p["composed_events"] == p["parent_enabled_events"] + p["also_in_raw"] + p["without_matched_control"], "19 controls")
        require(p["shared_prefix_positions"]*4 + p["target_positions"]*8*5 == p["repeated_answer_checks"], "19 repeated answers")
        cpu, used = p["cpu_ms"], p["later_used_by_history"]
        rates = {k:1000*n/cpu[k] for k,n in used.items()}
        require(p["unused"] + used["guided"] == p["distinct_by_history"]["guided"], "19 within-history classes")
        require({k:round(v,2) for k,v in rates.items()} == p["useful_per_cpu_second"] and
                round(100*(rates["guided"]/rates["base"]-1),2) == p["guided_vs_raw_pct"] == gain, "19 rate")
        for k,control in p["guided_comparisons"].items():
            require(round(100*(cpu["guided"]/cpu[k]-1),2) == control["extra_cpu_pct"] and
                    round(rates["guided"]-rates[k],2) == control["difference_per_second"], "19 costs and differences")
        require((p["guided_comparisons"]["base"]["interval95_per_second"][0] > 0) == passes, "19 registered decision")
        f = p["finance"]
        require(f["repeated_calculations"] == 22*6*3 and f["denials"] == 18 and
                min(f["cpu_ms"], key=f["cpu_ms"].get) == "moment-all" and
                not p["physical"]["history_specific"], "19 separate comparisons")
    case = panels[1]["recorded_examples"][0]
    require({k for k,v in case["fixed_trace"].items() if v["admitted"]} == {"guided","irrelevant","restored"} and
            case["guided_reuse_positions"] == [6,7,11,12,16] and
            [case["continuation"][k]["applications"] for k in ("guided","base","conventional","restored")] == [5,0,5,5], "19 recorded replay")
    delay, final = panels[0]["recorded_examples"]
    require([delay["continuation"][k]["first_admission"] for k in ("guided","remove","base")] == [1,2,2] and
            [final["fixed_trace"][k]["extra_proof_work_units"] for k in ("guided","remove")] == [88,0] and
            final["continuation"]["guided"]["applications"] == 0, "19 counterexamples")
    pooled = read("catalog/cycle19.json")["pooled_events"]
    require(pooled["parent_enabled"] == total(19,"parent_enabled_events") and
            pooled["later_used"] == total(19,"later_used_enabled_events") and
            pooled["later_applications"] == total(19,"later_enabled_applications") == 72 and
            (pooled["classes"], pooled["later_used_classes"]) == (15,6), "19 pooled counts")
    panels = read("catalog/cycle20.json")["metrics"]
    require(len(panels) == 2 and [sum(p[k] for p in panels) for k in (
        "parent_enabled_events", "later_used_enabled_events", "later_enabled_applications",
        "each_single_removal_blocked_admission", "repeated_answer_checks"
    )] == [136, 63, 299, 133, 51456], "20 admissions, applications and checks")
    for i, p in enumerate(panels):
        require(p["histories"] == 2*p["independent_pairs"] == 48 and p["distinct_ids"] == 672 and
                p["shared_prefix_positions"] + p["target_positions"] == p["positions"] == 816 and
                p["shared_prefix_positions"]*4 + p["target_positions"]*8*5 == p["repeated_answer_checks"] and
                p["matched_traces"] == p["target_positions"] == 624, "20 A denominators")
        require(p["proposed"] == p["verified"] + p["rejected"] and
                p["composed_events"] == p["parent_enabled_events"] + p["also_in_raw"] + p["without_matched_control"],
                "20 A control exclusions")
        cpu, used, controls = p["cpu_ms"], p["later_used_by_history"], p["guided_comparisons"]
        rates = {k:1000*n/cpu[k] for k,n in used.items()}
        require(p["unused"] + used["guided"] == p["distinct_by_history"]["guided"] and
                {k:round(v,3) for k,v in rates.items()} == p["useful_per_cpu_second"] and
                round(100*(rates["guided"]/rates["base"]-1),2) == p["guided_vs_raw_pct"] == (24.00,24.05)[i],
                "20 A useful forms per full CPU second")
        for k in ("base", "conventional", "direct"):
            require(round(100*(cpu["guided"]/cpu[k]-1),2) == controls[k]["extra_cpu_pct"] > 0, "20 A total CPU")
            if k != "direct":
                lo, hi = controls[k]["interval95_per_second"]
                require(lo < controls[k]["difference_per_second"] < hi and
                        round(rates["guided"]-rates[k],3) == controls[k]["difference_per_second"] and
                        (lo > 0) == (k == "base" or i == 0), "20 A recorded rate intervals")
        require(p["rate_gate"] and not p["payback_gate"] and not p["competitive_gate"] and
                min(cpu,key=cpu.get) == p["best_conventional"] == "direct", "20 A decisions")
        b = p["economics"]
        costs, best = b["cpu_ms"], b["best_conventional"]
        require((b["shared_prefix_positions"]+b["target_positions"])*8*5 == b["repeated_answer_checks"] == 38080
                and b["distinct_ids"] == 808 and b["histories"] == 2*b["independent_pairs"] == 48, "20 B denominators")
        require(min(costs,key=costs.get) == best == ("fast-cache","legacy-direct")[i] and
                round((costs[best]-costs["selective-guided"])/b["independent_pairs"],3) == b["mean_pair_saving_vs_best_ms"]
                and b["mean_pair_saving_interval95_ms"][1] < 0, "20 B strongest comparison")
        for k, change in b["selective_guided_extra_cpu_pct"].items():
            require(round(100*(costs["selective-guided"]/costs[k]-1),2) == change, "20 B cost differences")
        loss = b["recorded_loss"]
        require(loss["applications"] == (4,3)[i] and loss["local_proof_saving_ns"]-loss["allocated_acquisition_ns"]
                == loss["conditional_net_saving_ns"] < 0, "20 B conditional cost")
        for future in b["shared_decision"]["futures"]:
            # Each CPU figure and the difference were rounded independently to 0.001 ms.
            require(abs(future["fast_off_cpu_ms"] - future["selective_cpu_ms"] -
                        future["saving_vs_fast_off_ms"]) < 0.00151, "20 B allocated cost")
        g, f = p["physical"], p["finance"]
        crossed = g["crossed_minus_matched_pp"]["mean"]
        require(abs(g["crossed_activity_pct"] - g["matched_activity_pct"] - crossed) < 0.00151 and
                crossed >= 5 > g["shuffled_minus_matched_pp"]["mean"] and
                g["progression_pp"]["interval95"][0] <= 0 and not g["qualified"], "20 activity and learning")
        require(f["repeated_calculations"] == 22*9*3 and f["denials"] == 9*3 and f["repeated_turns"] == 23*9*3
                and f["current_citations"] == 3*f["repeated_calculations"]
                and min(f["cpu_ms"],key=f["cpu_ms"].get) == f["best_conventional"] == "moment-all" and
                round(100*(f["cpu_ms"]["moment-selective-guided"]/f["cpu_ms"]["moment-all"]-1),2)
                == f["extra_cpu_pct"] == (3.38,1.27)[i], "20 workflow repeats and fastest method")
    for case, uses in zip(panels[1]["recorded_examples"], ((17,15,17),(4,2,4)), strict=True):
        trace, later = case["fixed_trace"], case["continuation"]
        require(set(trace) == {"base","guided","remove-0","remove-1","remove","irrelevant","restored"} and
                all(v["generated"] == v["admitted"] == (k in ("guided","irrelevant","restored"))
                    for k,v in trace.items()), "20 A fixed proposal replay")
        require(tuple(later[k]["first_admission"] for k in ("guided","base","conventional")) == (1,2,1) and
                tuple(later[k]["applications"] for k in ("guided","base","conventional")) == uses and
                later["direct"]["full_cpu_ms"] < later["base"]["full_cpu_ms"] < later["guided"]["full_cpu_ms"],
                "20 A recorded continuations")
    panels = read("catalog/cycle21.json")["metrics"]
    require(len(panels) == 2 and sum(p["repeated_answer_checks"] for p in panels) == 466560, "21 repeats")
    for i,p in enumerate(panels):
        cpu, comparisons = p["cpu_ms"], p["comparisons"]
        require(p["histories"] == 2*p["independent_pairs"] == 32 and
                (p["positions"],p["distinct_ids"],p["requests"],p["distinct_requests"]) == (120,88,5832,4392) and
                len(cpu) == 8 and p["requests"]*8*5 == p["repeated_answer_checks"], "21 denominators")
        require(min(cpu,key=cpu.get) == p["best_conventional"] == "direct" and
                p["losses_vs_direct"] == (30,28)[i], "21 strongest comparator")
        for key, method, ref in (
            ("always_vs_disabled","cover-always","cover-disabled"),
            ("selective_vs_always","cover-selective","cover-always"),
            ("selective_vs_adaptive","cover-selective","adaptive"),
            ("selective_vs_direct","cover-selective","direct"),
        ):
            c = comparisons[key]
            lo,hi = c["interval95_ms"]
            require(round(100*(1-cpu[method]/cpu[ref]),2) == c["saving_pct"] and
                    round((cpu[ref]-cpu[method])/p["independent_pairs"],3) == c["mean_pair_saving_ms"] and
                    lo < c["mean_pair_saving_ms"] < hi, "21 paired CPU savings")
        require(comparisons["always_vs_disabled"]["interval95_ms"][0] > 0 and
                comparisons["always_vs_disabled"]["saving_pct"] == (11.23,9.94)[i] and
                comparisons["selective_vs_direct"]["saving_pct"] == (-14.75,-12.39)[i] and
                (comparisons["selective_vs_direct"]["interval95_ms"][1] > 0) == bool(i), "21 conditional result")
        for key,attempts,accepted in (("always",84,66),("selective",5,3)):
            c = p[key]
            require(c["attempts"] == attempts == c["accepted"]+c["rejected"] and c["accepted"] == accepted,
                    "21 accepted and rejected maps")
        require((p["always"]["accepted_output_checks"],p["always"]["accepted_transition_checks"]) == (26832,93424)
                and (p["always"]["distinct_current"],p["always"]["distinct_sources"]) == (50,16), "21 map receipts")
        example, bad = p["recorded_example"], p["rejected_example"]
        a = example["branches"]
        require(a["retained"] == a["restored"] and a["retained"]["verified"] and
                a["retained"]["output_checks"] == example["states"] == 24 and
                a["retained"]["transition_checks"] == example["states"]*example["actions"] == 72 and
                a["retained"]["seeds"] == 5+i and not a["output_only"]["verified"] and
                a["output_only"]["reason"] == ("transition-conflict","output-mismatch")[i] and
                example["cold_classes"] == example["prior_classes"] == 6 and example["cold_equivalent"] and
                not example["donor_available"], "21 recorded control")
        require(bad["fallback_exact"] and (bad["prior_classes"],bad["states"]) == (12,192)
                and bad["reason"] == ("unknown-class","output-mismatch")[i], "21 rejection")
        g = p["physical"]
        require(g["worlds"] == g["exact_predictor_matches"] == 36 and not g["qualified"] and
                g["crossed_minus_matched_pp"]["mean"] == (-2.588,-7.637)[i] and
                g["shuffled_minus_matched_pp"]["interval95"][1] < 0, "21 steady activity")
    print(f"Study extracts through Cycle {latest} match their record. Aggregate checks only.")

def explain19():
    """Explain the archived decision offline using only the public extract."""
    data = read("catalog/cycle19.json")
    pooled = data["pooled_events"]
    print("Cycle 19 · recorded results · arithmetic only")
    print(f'{pooled["parent_enabled"]} enabled events across {pooled["classes"]} patterns')
    print(f'{pooled["later_used"]} reused instances across {pooled["later_used_classes"]} patterns, '
          f'{pooled["later_applications"]} applications')
    print("Rates count useful classes once per history. CPU includes prior learning.")
    passes = []
    for p in data["metrics"]:
        print(p["panel"])
        seconds = {k:v/1000 for k,v in p["cpu_ms"].items()}
        rates = {}
        for k, label in (("guided","Guided"), ("base","Raw")):
            n = p["later_used_by_history"][k]
            rates[k] = n / seconds[k]
            print(f"  {label} · {n} / {seconds[k]:.6f} s = {rates[k]:.2f} useful classes/s")
        gain = rates["guided"] / rates["base"] - 1
        lo, hi = p["guided_comparisons"]["base"]["interval95_per_second"]
        print(f"  Rate change {gain:+.2%} · recorded 95% interval for difference [{lo:.3f}, {hi:.3f}] classes/s")
        for k, label in (("base","raw discovery"), ("direct","direct calculation"),
                         ("conventional","cost-ranked search")):
            extra = seconds["guided"] / seconds[k] - 1
            print(f"  Total CPU vs {label} {extra:+.2%}")
        passes.append(lo > 0)
    print("Registered rate test passed." if all(passes) else
          "Registered rate test failed. Both lower bounds had to exceed zero.")


def explain20():
    """Recompute the published ratios and read the recorded paired intervals."""
    panels = read("catalog/cycle20.json")["metrics"]
    print("Cycle 20 · recorded results · arithmetic only")
    print("A · Useful rule forms count once per history. Full CPU includes prior learning.")
    for p in panels:
        cpu, used = p["cpu_ms"], p["later_used_by_history"]
        print(p["panel"])
        rates = {}
        for k, label in (("guided","Guided"), ("base","Raw"), ("conventional","Conventional composer")):
            seconds = cpu[k]/1000
            rates[k] = used[k]/seconds
            print(f"  {label} · {used[k]} / {seconds:.6f} s = {rates[k]:.3f} useful forms/s")
        for k, label in (("base","raw search"), ("conventional","conventional composer")):
            change = rates["guided"]/rates[k]-1
            difference = rates["guided"]-rates[k]
            lo, hi = p["guided_comparisons"][k]["interval95_per_second"]
            print(f"  Guided vs {label} · rate {change:+.2%} · difference {difference:+.3f} forms/s")
            print(f"  Recorded paired 95% interval for the difference [{lo:.3f}, {hi:.3f}] forms/s")
        for k, label in (("base","raw search"), ("direct","direct verification"), ("conventional","composer")):
            print(f'  Full CPU vs {label} {cpu["guided"]/cpu[k]-1:+.2%}')
    print("Both rate intervals against raw search exclude zero. The second interval against the composer spans zero.")
    print("Guided search took more total CPU than raw search or direct verification in both cohorts.")
    print("B · Separate selective discovery study · complete CPU")
    for p in panels:
        b = p["economics"]
        cpu, best = b["cpu_ms"], b["best_conventional"]
        lo, hi = b["mean_pair_saving_interval95_ms"]
        print(f'  {p["panel"]} · selective {cpu["selective-guided"]:.3f} ms vs {best} {cpu[best]:.3f} ms'
              f' · {cpu["selective-guided"]/cpu[best]-1:+.2%}')
        print(f"  Recorded 95% interval for mean saving per pair [{lo:.3f}, {hi:.3f}] ms")
    print("These checks use recorded aggregates. Independent reproduction of the experiments remains open.")


def explain21():
    """Check transfer savings against each named comparator using the recorded totals."""
    panels = read("catalog/cycle21.json")["metrics"]
    print("Cycle 21 · recorded results · arithmetic only")
    print("A positive saving means less CPU. The intervals use paired histories and are recorded in ms.")
    for p in panels:
        cpu = p["cpu_ms"]
        print(f'{p["panel"]} · {p["requests"]:,} requests × 8 methods × 5 passes'
              f' = {p["repeated_answer_checks"]:,} repeated answer checks')
        print(f'  Mandatory classification · {p["always"]["accepted"]} accepted maps'
              f' in {p["always"]["attempts"]} attempts')
        for label, key, method, ref in (
            ("Mandatory reuse vs disabled","always_vs_disabled","cover-always","cover-disabled"),
            ("Selective vs always","selective_vs_always","cover-selective","cover-always"),
            ("Selective vs adaptive","selective_vs_adaptive","cover-selective","adaptive"),
            ("Selective vs direct","selective_vs_direct","cover-selective","direct"),
        ):
            delta = cpu[ref]-cpu[method]
            lo,hi = p["comparisons"][key]["interval95_ms"]
            print(f"  {label} · {cpu[method]:.3f} vs {cpu[ref]:.3f} ms · saving {delta/cpu[ref]:+.2%}")
            print(f'    Mean per pair {delta/p["independent_pairs"]:+.3f} ms · recorded 95% interval [{lo:.3f}, {hi:.3f}]')
    print("Reuse saved CPU when both methods classified the full graph. Direct queries took the least CPU.")
    print("These extracts support arithmetic checks. Full outside reproduction remains open.")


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
    parser.add_argument("--explain-19", action="store_true", help="show Cycle 19 arithmetic and interpreted checks")
    parser.add_argument("--explain-20", action="store_true", help="show Cycle 20 arithmetic and interpreted checks")
    parser.add_argument("--explain-21", action="store_true", help="show Cycle 21 arithmetic and interpreted checks")
    args = parser.parse_args()
    catalog()
    if args.explain_19:
        explain19()
    if args.explain_20:
        explain20()
    if args.explain_21:
        explain21()
    if args.regrade:
        regrade()

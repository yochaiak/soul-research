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
    require(digest(CATALOG)=="0b9708b9be13422463fab19adf96db3876b0ff296a505280812c5e3cbd5b4c7c", "extended study record")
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
        if r["cycle"] == 25:
            require(set(v["metrics"]) == {"rotor","disclosed_matrix"}, "25 evidence groups")
            continue
        if r["cycle"] == 26:
            require(set(v["metrics"]) == {"example","arithmetic","intervals","arithmetic_cpu_ms_first_then_second","full_trace_rotations","task_rotations","disclosed_proofs"}, "26 evidence groups")
            continue
        if r["cycle"] == 27:
            require(set(v["metrics"]) == {"assignment","example","full_trace_rotations","intervals","lookup_cpu_ms_first_then_second","material","material_example","task_rotations"}, "27 evidence groups")
            continue
        if r["cycle"] == 28:
            require(sorted(v["metrics"]) == ['arithmetic', 'example', 'isolation'], "28 evidence groups")
            continue
        if r["cycle"] == 29:
            require(sorted(v["metrics"]) == ['arithmetic', 'composition'], "29 evidence groups")
            continue
        if r["cycle"] == 30:
            require(sorted(v["metrics"]) == ['cohorts', 'counts', 'examples', 'metadata'], "30 evidence groups")
            continue
        if r["cycle"] == 31:
            require(sorted(v["metrics"]) == ['cohorts', 'counts', 'examples', 'information', 'intrinsic'], "31 evidence groups")
            continue
        if r["cycle"] == 32:
            require(sorted(v["metrics"]) == ['cohorts', 'counts', 'report_only'], "32 evidence groups")
            continue
        if r["cycle"] == 33:
            require(sorted(v["metrics"]) == ['cohorts', 'correction', 'counts', 'memory32', 'new_numeric_execution', 'projected_gate_pct', 'response33', 'retrospective_metadata_only'], "33 evidence groups")
            continue
        if r["cycle"] == 34:
            require(sorted(v["metrics"]) == ['candidate', 'conventional_same_semantics', 'counts', 'cpu_ms', 'disclosed_only', 'economics', 'external_replication', 'modeled_scalar_work', 'numeric_execution', 'resources', 'sharing', 'structural_only', 'targets'], "34 evidence groups")
            continue
        if r["cycle"] == 35:
            require(sorted(v["metrics"]) == ['compatibility', 'core_tests', 'cpu_measured', 'detail_limit', 'external_replication', 'full_export_v2_qualified', 'installed_app_tested', 'loose_native_or_raw_logs_opened', 'model_calls', 'office_export_timed', 'prior_key_discovery_timed', 'proof_formats', 'queries_uncached', 'rerun', 'source_package', 'supplemental_tests', 'supplied_sql', 'timing', 'typed_cases', 'warm_comparison'], "35 evidence groups")
            continue
        if r["cycle"] == 36:
            require(sorted(v["metrics"]) == ['assignment', 'directOrPacked', 'followUp', 'historical', 'medians', 'profiles', 'queries', 'scope', 'signedPairs35', 'withheldInitial'], "36 evidence groups")
            continue
        if r["cycle"] == 37:
            require(sorted(v["metrics"]) == ['batches', 'candidates', 'compatibility', 'composition', 'followUp', 'historical', 'inputRows', 'medians', 'profiles', 'queries', 'scope', 'transport'], "37 evidence groups")
            continue
        if r["cycle"] == 38:
            require(sorted(v["metrics"]) == ['baseLaws', 'conflict', 'degrees', 'duplicate', 'guardedSteps', 'held', 'heldResults', 'material', 'nativeTests', 'observations', 'perLaw', 'records', 'scope', 'second', 'steps', 'third', 'words', 'workflowMs'], "38 evidence groups")
            continue
        if r["cycle"] == 39:
            require(sorted(v["metrics"]) == ['cases', 'compiles', 'doubling', 'groupColumns', 'groups', 'nativeTests', 'perGroup', 'records', 'repeats', 'scope', 'searches', 'shifts', 'steps', 'visits', 'words'], "39 evidence groups")
            continue
        if r["cycle"] == 40:
            require(sorted(v["metrics"]) == ['baseDegree', 'collision', 'conflict', 'derivedDegree', 'first', 'nativeSizes', 'nativeTests', 'receipts', 'records', 'refused', 'saturation', 'saved', 'scope', 'snapshots', 'story', 'wasmSizes', 'words'], "40 evidence groups")
            continue
        if r["cycle"] == 41:
            require(sorted(v["metrics"]) == ['A', 'B', 'fullRecovery', 'g', 'history', 'pilot', 'rates', 'scope', 'start', 'stay', 'switch'], "41 evidence groups")
            continue
        if r["cycle"] == 42:
            require(sorted(v["metrics"]) == ['columns', 'fading', 'fixed', 'generators', 'matched', 'retained', 'rows', 'scope', 'unbound', 'unchanged', 'work'], "42 evidence groups")
            continue
        if r["cycle"] == 43:
            require(sorted(v["metrics"]) == ['available', 'evaluation', 'holes', 'minimum', 'primitive', 'program', 'refusals', 'routes', 'scope', 'sequential', 'unavailable'], "43 evidence groups")
            continue
        if r["cycle"] == 44:
            require(sorted(v["metrics"]) == ['dimensions', 'extreme', 'firstStageOnly', 'moderate', 'scope'], "44 evidence groups")
            continue
        for metric in v["metrics"]:
            require(metric["distinct_ids"] <= metric["positions"] and
                    metric["cpu_ms"][metric["best_conventional"]] > 0, "cost denominator")
    # Both study indexes must keep a link to every dated study page.
    for file in ("updates.html","science.html"):
        text = (ROOT/file).read_text(encoding="utf-8")
        for r in rows:
            require(r["cycle"] < 15 or f'href="{r["page"]}"' in text, f"{file} · cycle {r['cycle']}")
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
    panels = read("catalog/cycle22.json")["metrics"]
    require(len(panels) == 2 and sum(p["repeated_answer_checks"] for p in panels) == 222880, "22 repeated answers")
    for i,p in enumerate(panels):
        cpu = p["cpu_ms"]
        require(p["histories"] == p["independent_pairs"]*2 == 32 and
                (p["positions"],p["distinct_ids"],p["requests"],p["distinct_requests"]) == (142,110,2786,2146)
                and p["requests"]*len(cpu)*(3+1+1) == p["repeated_answer_checks"] == 111440, "22 denominators")
        require(len(cpu) == 8 and min(cpu,key=cpu.get) == p["best_conventional"] == "direct"
                and p["losses_vs_direct"] == 31, "22 comparator and losses")
        for key,method,ref in (
            ("guided_vs_direct","certificate-guided","direct"),
            ("guided_vs_unguided","certificate-guided","certificate-unguided"),
            ("always_vs_disabled","certificate-always","certificate-disabled"),
            ("template-only_vs_direct","template-only","direct"),
        ):
            c = p["comparisons"][key]
            delta = cpu[ref]-cpu[method]
            lo,hi = c["interval95_ms"]
            require(round(100*delta/cpu[ref],2 if ref=="direct" else 3) == c["saving_pct"]
                    and abs(delta/p["independent_pairs"]-c["mean_pair_saving_ms"]) <= .000051
                    and lo < c["mean_pair_saving_ms"] < hi, "22 paired cost arithmetic")
            require(lo < 0 and ((hi > 0) == (ref != "direct" or (method == "template-only" and i == 1))),
                    "22 direction and uncertainty")
        require(p["comparisons"]["guided_vs_direct"]["saving_pct"] == (-25.65,-21.08)[i]
                and p["comparisons"]["guided_vs_unguided"]["saving_pct"] == (-.476,.043)[i], "22 economic result")
        for key in ("guided","template","incremental","witness","always","fixed"):
            x = p[key]
            require(x["attempts"] == x["accepted"]+x["rejected"] and
                    x["cross_version_negative"]+x["cross_version_positive"] == x["cross_version"] <= x["accepted"]
                    and x["distinct_shapes"] <= x["cross_version"], "22 reuse events")
        positive, guided = p["template"], p["guided"]
        require(positive["cross_version_positive"] == 57 and positive["distinct_shapes"] == 24+i
                and p["incremental"]["cross_version_positive"] == 42
                and p["witness"]["cross_version_negative"] == (248,282)[i], "22 transfer controls")
        require(guided["cross_version"] == guided["cross_version_negative"] == 52 and
                guided["accepted"] == (55,60)[i] and guided["never_used"] == (700,705)[i] and
                guided["retained_positive"]+guided["retained_negative"]-guided["never_used"] == (26,33)[i]
                and guided["incomplete_rejected"] == (3,1)[i], "22 capture and rejection")
        e,failed,w = p["recorded_example"],p["rejected_example"],p["witness_example"]
        require(e["equivalent"] and e["states"] == 135 and e["expanded_rows"] == 2*e["relation_pairs"] == 24
                and e["transitions"] == 48 and e["frontier"] == 2
                and e["expanded_rows"]+e["frontier"] == e["mapped"] == e["states"]-e["omitted"] == 26
                and e["replay_work"] == 74 and e["direct_merges"]+e["direct_successors"] == e["direct_work"] == 36,
                "22 local support")
        require(failed["reason"] == "output-conflict" and failed["fallback_exact"] and not failed["equivalent"]
                and w["word"] == ([1,0,1,0],[1,1])[i] and w["separated_labels"] == ([3,0],[1,3])[i]
                and w["stale_labels"] == ([3,3],[0,0])[i], "22 adverse examples")
        g = p["physical"]
        require(not g["qualified"] and g["worlds"] == g["reset_equal_worlds"] == 32 and g["pairs"] == 192
                and g["changed_cycle"] == (122,162)[i] and g["changed_activity"] == (99,137)[i]
                and g["verified_future_probes"] == 1344 and g["raw_output_checks"] == 1120
                and g["resolved_orbits"] == 1024, "22 geometry denominator")
        for phase,means in (("late",((.343,-2.377,.648),(-.199,-.417,-.322))),
                            ("recurrent",((.365,-2.363,.677),(-.184,-.399,-.298)))):
            for k,v in zip(("crossed_minus_matched_pp","shuffled_minus_matched_pp","geometry_residual_pp"),means[i],strict=True):
                c = g[phase][k]
                require(c["mean"] == v and c["interval95"][0] < min(v,0) and c["interval95"][1] > max(v,0),
                        "22 activity comparisons")
        same = g["full_output_cpu_ms"]
        require(min(same,key=same.get) == "packed-memo" and same["packed-memo"] == (336.780,348.020)[i]
                and all(abs(x-g["median_before_rounding_ms"][k]) <= .00050001 for k,x in same.items()),
                "22 complete output cost")
    item = panels[1]["physical"]["recorded_geometry"]
    require((item["side"],item["attempts"],item["switches"],item["sites_changed"]) == (6,144,37,16)
            and item["activity_before"] == 1 and item["activity_after"] == .5 and item["joint_period"] == 3,
            "22 geometry example")
    from statistics import median
    panels = read("catalog/cycle23.json")["metrics"]
    require(len(panels)==2 and sum(p["repeated_answer_checks"] for p in panels)==544320,
            "23 repeated checks")
    for i, p in enumerate(panels):
        cpu=p["cpu_ms"]
        require(p["independent_pairs"]*2 == p["histories"] == 24 and
                [p[n] for n in ("positions","distinct_ids","requests","wide_answers")] == [96,72,5670,100] and
                p["requests"]*len(cpu)*(3+1)==p["repeated_answer_checks"]==272160,"23 denominators")
        require(len(cpu)==12 and min(cpu,key=cpu.get)==p["best_conventional"]=="direct" and
                p["factor_events"]==76 and p["factored_answers"]==p["ordinary_factored_answers"]==3552 and
                p["overlay_answers"]==p["ordinary_overlay_answers"]==448,"23 method and matched reuse")
        require(round(100*(cpu["adaptive"]/cpu["direct"]-1),2)==p["overhead_pct"]==[51.15,50.09][i]
                and round(100*(cpu["fixed"]/cpu["disabled"]-1),2)==p["fixed_vs_disabled_overhead_pct"]
                and p["interval95_ms"][0]<p["mean_saving_ms"]<p["interval95_ms"][1]<0
                and p["pairs_lost"]==12, "23 complete CPU and reported pair intervals")
        runs=p["normal_rotations"]
        require(len(runs)==3 and median(x["total_ms"] for x in runs)==cpu["adaptive"]
                and median(x["direct_ms"] for x in runs)==cpu["direct"]
                and round(median((x["total_ms"]-x["acquisition_ms"]-x["observation_ms"])/x["direct_ms"]*100-100
                                 for x in runs),2)==p["without_setup_overhead_pct"]==[18.39,20.48][i],
                "23 diagnostic ratios within timing rotations")
        m=p["movement"]
        require(m["worlds"]==24 and m["pulse_checks"]==211968 and
                all(0<m[key+"_deficits"]<=48 and
                    m[key+"_interval95_pp"][0]<m[key+"_protected_pp"]<m[key+"_interval95_pp"][1]<0
                    for key in ("crossed","shuffled")), "23 movement conditions")
    e=panels[0]["worked_example"]
    require(e["rows"]*e["columns"]==e["direct_terms"]==196608 and
            e["rank"]*(e["rows"]+e["columns"])==e["factor_terms"]==7168 and
            len(panels[0]["changed_rows"])*e["columns"]==e["correction_terms"]==1536 and
            e["factor_terms"]+e["correction_terms"]==8704 and e["remaining_answers"]==112 and
            e["rejection_row"]==81,"23 sparse correction")
    m=panels[1]["movement"]["worked_example"]
    require(round(100*(m["shuffled_activity"]-m["matched_activity"])/m["denominator"],3)==10.889
            and m["shuffled_moves"]-m["matched_moves"]==70 and m["protected_positive_credit"]==0,
            "23 apparent activity gain loses movement")
    panels = read("catalog/cycle24.json")["metrics"]
    require(len(panels)==2 and sum(p["repeated_exact_answer_checks"] for p in panels)==12584640,
            "24 repeated result-vector checks")
    for i,p in enumerate(panels):
        costs=p["costs"]
        require(len(costs)==15 and p["requests_per_mode"]*15*4==p["repeated_exact_answer_checks"]
                and p["positions"]==p["version_positions"]==96 and p["distinct_ids"]==72
                and p["independent_pairs"]*2==p["histories"]==24, "24 denominator")
        for key,c in costs.items():
            require(len(c["rotations"])==3 and median(c["rotations"])==p["cpu_ms"][key]==c["ordinary"]
                    and round(c["ordinary"]+(0 if key=="numpy-direct" else p["compile_ms"]),3)==c["cold"],"24 CPU accounting")
        require(min(costs,key=lambda k:costs[k]["ordinary"])=="eager-field" and
                min(costs,key=lambda k:costs[k]["cold"])=="numpy-direct","24 observed minima")
        for view,c in p["comparisons"].items():
            measure="cold" if view=="cold" else "ordinary"
            a,b=(costs[c[k]][measure] for k in ("candidate","baseline"))
            require(round(100*(b-a)/b,3)==c["savings_pct"],"24 whole-run savings")
            require(c["ci95_ms"][0]<=c["mean_ms"]<=c["ci95_ms"][1] and
                    (c["ci95_ms"][0]>0 if view=="matched" else c["ci95_ms"][1]<0),"24 paired direction")
        m=p["comparisons"]
        require(m["matched"]["wins"]==(10,12)[i] and m["adaptive"]["wins"]==m["cold"]["wins"]==0
                and m["matched"]["savings_pct"]==(3.649,5.013)[i] and
                round(-m["adaptive"]["savings_pct"],2)==(39.42,40.19)[i]
                and p["primary_gate_passed"] is False, "24 conditional benefit and failed primary test")
        a=p["audit"]
        require(a["field_answers"]+a["lift_answers"]==a["factor_answers"]
                and a["direct_answers"]+a["memo_hits"]+a["factor_answers"]==p["requests_per_mode"]
                and a["cross_version_lift_answers"]<=a["lift_answers"]
                and a["lift_field_unsafe_answers"]==70 and a["wide_bound_direct"]==20,"24 actual answers")
        w=p["movement"]
        require(w["worlds"]==24 and w["pulses"]==299520 and w["passed"]==0 and w["conditions"]==8
                and min(w["extra_vs_frozen_pp"],w["extra_vs_stripe_pp"])>0,"24 separate simulation")
    e=panels[1]["example"]
    require(e["direct"]+e["memo"]+e["lift"]==e["requests"]==1536 and
            e["rejected"]==6 and e["proved"]==60 and e["previous_lift"]==116 and e["lift"]==434,
            "24 recorded denominator check")
    study = read("catalog/cycle25.json")["metrics"]
    groups = study["rotor"]
    require(len(groups) == 2 and sum(g["packet_checks"] for g in groups) == 179712
            and sum(g["rotor_hops_and_updates"] for g in groups) == 5139506, "25 combined checks")
    for i,g in enumerate(groups):
        require(g["worlds"] * 6 == g["paired_streams"] == g["aligned_before_late"] == 144
                and g["packet_checks"] == 89856 and g["deliveries_per_method"] == 15360, "25 denominator")
        require(g["last_alignment"] == [17,27][i] and g["passed_tests"] == 1-i
                and g["tests"] == 9 and not g["qualified"], "25 alignment and controls")
        require(g["crossed_late_pp"] == g["shuffled_late_pp"] == g["boundary_neutral_late_pp"] == 0, "25 matched late savings")
        v = g["example"]
        require(v["prefix_hops_inclusive"] == [[284,355],[815,805]][i]
                and v["last_prefix_packet_hops"] == [[9,48],[16,18]][i]
                and v["late_hops"] == [[1606,1606],[1511,1511]][i], "25 recorded paths")
        rt,bt = (g["task_cpu_repeats_ms"][k] for k in ("rotor","cached_shortest"))
        require(len(rt) == len(bt) == 3 and sum(rt) < sum(bt)
                and g["task_cpu_median_ms"]["cached_shortest"] == median(bt) < median(rt)
                == g["task_cpu_median_ms"]["rotor"], "25 task medians and slow repeats")
        require(g["task_hops"]["rotor"] > g["task_hops"]["cached_shortest"] > 0, "25 shortest paths")
    matrix = study["disclosed_matrix"]
    require(sum(matrix["positions"])*matrix["methods"]*matrix["variants"]*
            (matrix["ordinary_runs"] + matrix["audit_runs"]) == matrix["repeated_checks"] == 1047360
            and matrix["errors"] == 0, "25 repeated exact vector checks")
    costs = matrix["sums_of_version_medians_ms"]
    for i in range(3):
        require(matrix["whole_history_median_ms"]["direct"][i] < matrix["whole_history_median_ms"]["adaptive"][i],
                "25 measured whole-history cost")
        for k in ("hindsight","free_acquisition"):
            savings = 100*(1-costs[k][i]/costs["ordinary"][i])
            require(0 < savings < matrix["threshold_pct"] == 5 and
                    abs(savings-matrix["reported_savings_pct"][k][i]) < .01, "25 disclosed diagnostic only")
    study26 = read("catalog/cycle26.json")["metrics"]
    example = study26["example"]
    late,whole = example["final_96"],example["whole_320"]
    for costs in (late,whole):
        for r in costs.values():
            require(r["update"]+r["exchange"]+r["readout"] == r["total"],"26 inclusive event count")
    left,right = late["history_a"],late["history_b"]
    require([left[k]-right[k] for k in ("update","exchange","readout","total")] == [-135,116,24,5],
            "26 matched minus opposite")
    require([late[k]["total"] for k in ("history_a","history_b","shuffled","paused")] == [7795,7790,7823,5612]
            and [whole[k]["total"] for k in ("matched","no_swap","one_register")] == [25963,18970,13485],
            "26 separate scopes")
    groups = study26["arithmetic"]
    require(len(groups)==2 and sum(g["pulse_checks"] for g in groups)==915456
            and sum(g["fixed_input_inverse_checks"] for g in groups)==780288,"26 checks")
    for g in groups:
        require(g["worlds"] == 24 and g["passed"] == 0 and g["gates"] == 10
                and g["distinct_pairs"] * example["common_inputs"] == g["common_input_checks"] == 55296
                and g["exact_task_checks"] == 5*g["outputs_per_task_method"] == 307200, "26 worlds and tasks")
        for comparison in ("crossed","shuffled"):
            value,low,high = g["late_savings_percent"][comparison]
            require(low < value < high and low < 0 < high, "26 intervals")
    proofs = study26["disclosed_proofs"]
    samples = proofs["histories"]
    counts = proofs["counts"]
    require(len(samples) * proofs["methods"] * proofs["repeats"] * proofs["requests_per_history"]
            == counts["repeated_target_positions"] == 594 and counts["recorded_sat_models"]==330
            and sum(h["verified_sources"] for h in samples) == counts["accepted_sources"] == 3
            and counts["logged_source_solves"] == 4, "26 disclosed repeated decisions")
    for i,h in enumerate(samples):
        costs = h["cpu_ms_target_then_total"]
        require(len(costs) == 11 and costs["exact-cache"][0] < costs["oracle-binding"][0] < costs["actual-acquired"][0]
                and costs["exact-cache"][1] < costs["actual-acquired"][1], "26 complete costs")
        require(h["actual_transferred_answers"] == 1-i and h["supplied_mapping_answers"] == 2*(1-i),
                "26 actual and supplied matches")
        base,estimated = h["version_sums_ms_cache_then_hindsight"]
        require(abs(100*(1-estimated/base)-h["hindsight_saving_percent"]) < .01
                and not h["free_mapping_passed"] and h["hindsight_saving_percent"] < proofs["target_saving_percent"],
                "26 version sums and decision")
    study27 = read("catalog/cycle27.json")["metrics"]
    x = study27["example"]
    require(x["size"] == 96 and x["mapped_cost_each"] == 186447 and x["optimal_cost"] == 31196, "27 current objective")
    require(x["outside_union"] + x["matched_inside"] == 96 and x["matched_inside"] == 4 < x["retained_capacity"] == 14
            and x["components_each"] == 4 and x["union_components"] == 1
            and x["union_edges"] == 365 < 2*x["retained_edges_each"] == 376, "27 capacity and pairs used")
    a = study27["assignment"]
    c = a["counts"]
    histories = a["histories"]
    require(c["distinct_sources"] + c["distinct_targets"] == a["distinct_matrices"] == 13
            and len(histories)*a["targets_per_history"] == c["distinct_targets"] == 9, "27 distinct matrices")
    require(c["distinct_targets"]*a["methods"]*a["repeats"] == c["target_checks"] == 216
            and c["distinct_sources"]*a["repeats"] == c["shared_source_checks"] == 12
            and c["shared_source_checks"]*a["direct_source_methods"] == c["direct_source_checks"] == 36
            and sum(c[k] for k in ("target_checks","direct_source_checks","shared_source_checks"))
            == a["timed_checks"] == 264, "27 repeated checks")
    for history in histories:
        costs = history["cpu_ms_target_then_total"]
        require(len(costs) == 8 and all(0 < target <= whole for target,whole in costs.values()), "27 timing")
        best = min(costs[k][1] for k in ("scipy-JV","native-greedy","native-zero","ordinary-warm-oracle"))
        require(best < min(costs[k][1] for k in ("forest-actual","forest-single-oracle","forest-union-oracle")),
                "27 complete histories")
    require(histories[1]["targets_ordinary_free_roles_actual"][0] ==
            [x["ordinary_ms"],x["supplied_single_ms"],x["actual_ms"]] == [.078,.084,.205], "27 single target")
    costs = histories[2]["cpu_ms_target_then_total"]
    require(costs["forest-single-oracle"] == [.937,1.520] and costs["native-zero"] == [1.067,1.472]
            and histories[2]["targets_ordinary_free_roles_actual"][0] == [.566,.182,1.600]
            and not a["passed"] and a["prospective_cohorts"] == 0, "27 supplied mapping and whole history")
    groups = study27["material"]
    require(len(groups) == 2 and [sum(g[k] for g in groups) for k in ("positions","misses","hops","swaps")]
            == [1083264,63687,3715674,496192], "27 lookup counts")
    for i,g in enumerate(groups):
        paired = g["paired"]
        require(sum(paired.values()) == 192 and [paired[k] for k in ("initially_equal","later_equal","still_distinct")]
                == [[32,118,42],[44,112,36]][i], "27 equal starts and later convergence")
        require(g["swaps"]*2 == g["record_transfers"] and g["task_methods"]*g["outputs_per_task_method"]
                == g["exact_task_checks"] == 391680 and g["worlds"] == 2*g["worlds_per_panel"] == 24
                and g["passed_per_panel"] == 2 and g["gates_per_panel"] == 12, "27 separate lookup denominators")
        for panel in ("association","temporal"):
            s = g["panels"][panel]
            for comparison in ("crossed","shuffled"):
                value,low,high = s["late"][comparison]
                require(low < value < high and low < 0 < high, "27 late intervals")
            require(all(s["lifetime"][k][0] < 0 for k in ("none","count-frozen","directory"))
                    and all(s["lifetime"][k][0] > 0 for k in ("front","count")), "27 controls")
    lookup = study27["material_example"]
    require(lookup["future_inputs"] == 2*lookup["late_outputs"] == 408
            and [lookup["events"][k] for k in ("matched","crossed","shuffled","frozen")] == [5078,5050,4964,3940],
            "27 same final outputs")
    clocks = study27["lookup_cpu_ms_first_then_second"]
    require(all(clocks["dictionary"][i] < clocks["transpose"][i] and clocks["full_explicit"][i] < clocks["full_indexed"][i]
                for i in range(2)), "27 separate CPU scopes")
    study28 = read("catalog/cycle28.json")["metrics"]
    root28 = study28["example"]
    require(root28["initial_roots"] == root28["degree"] == 12 and root28["first_edit_old_roots_remaining"] == 0,
            "28 old root answers")
    batches28 = root28["batches"]
    require([v["version"] for v in batches28] == [0,1] and [v["samples"] for v in batches28] == [25,25]
            and not any(v["alone_complete"] for v in batches28) and root28["shared_position"] == "0",
            "28 partial evidence from two versions")
    from fractions import Fraction
    require(root28["points"] == [["-17/4","-257/64","-255/64"],["0","1/64","1/4"]]
            and [s["id"] for s in root28["steps"]] == ["first","revision","fallback"],
            "28 recorded positions and edits")
    root_data28 = study28["isolation"]
    require(root_data28["width_limit"] == "1/2", "28 requested width")
    for i,s in enumerate(root28["steps"]):
        require(s["group_queries"] == 2 and s["certified"]+s["refreshed"] == 50
                and s["certified"] == [49,0,0][i] and s["roots"] == [12,12,0][i]
                and s["valid_original_narrow_regions"] == [12,10,0][i] and s["disjoint_proof"] == (i<2),
                "28 exact refresh and fallback")
        require(s["signs"] == [[[-1,-1,1],[1,-1,-1]], [[-1,1,1],[1,1,-1]], [[1,1,1],[1,1,1]]][i]
                and len(s["returned_intervals"]) == 2, "28 recorded signs")
        for points, signs, answer in zip(root28["points"], s["signs"], s["returned_intervals"]):
            pairs = [points[j:j+2] for j in (0,1) if signs[j]*signs[j+1] < 0]
            require(pairs == ([answer] if i<2 else []) and (i<2 or answer is None), "28 interval witness")
            if answer:
                require(0 < Fraction(answer[1])-Fraction(answer[0]) <= Fraction(root_data28["width_limit"]),
                        "28 interval width")
    histories28 = root_data28["histories"]
    counts28 = root_data28["checks"]
    require([h["degree"] for h in histories28] == [12,24] and root_data28["repeats"] == 3
            and root_data28["methods"] == 10 and root_data28["target_order"] == ["first","revision","fallback","unrelated"]
            and len(histories28)*root_data28["repeats"] == counts28["shared"] == 6
            and counts28["shared"]*root_data28["methods"]*len(root_data28["target_order"]) == counts28["targets"] == 240
            and counts28["targets"]+counts28["shared"] == counts28["total"] == 246
            and sum(h["observations"] for h in histories28)*root_data28["repeats"] == counts28["source_evaluations"] == 444
            and counts28["current_signs"] == 10284 and root_data28["all_exact_checks_passed"],
            "28 separate denominators")
    for i,h in enumerate(histories28):
        require(h["degree"]*4+2 == h["observations"] == h["distinct_positions"]+1
                and h["first_target_certified"] == h["distinct_positions"] and h["first_target_warm_points"] == 2*h["degree"]
                and h["revised_narrow_regions"] == 2 and h["unrelated_root_zero_multiplicity"] == h["degree"]-2,
                "28 observation counts and distinct coordinates")
        costs = h["cpu_ms_targets_then_whole"]
        require(len(costs) == 10 and all(0 < current <= full for current,full in costs.values())
                and all(costs["warm"][k] == min(v[k] for v in costs.values()) < costs["envelope"][k]
                        < min(costs["cold"][k],costs["disabled"][k]) for k in (0,1)), "28 warm method")
        require(round(100*(1-costs["envelope"][1]/costs["cold"][1]),2) == [44.97,67.96][i]
                and round(100*(costs["envelope"][1]/costs["warm"][1]-1),2) == [27.93,14.10][i],
                "28 complete cost relative to two baselines")
        tasks = h["cpu_ms_each"]
        phases = h["cpu_ms_first_signs_then_intervals"]
        require(len(tasks["warm"]) == len(tasks["envelope"]) == 4
                and all(0 < w < e for w,e in zip(tasks["warm"], tasks["envelope"]))
                and phases["envelope"][0] < phases["warm"][0] and phases["envelope"][1] > phases["warm"][1]
                and not root_data28["cost_gate_passed"] and root_data28["prospective_cohorts"] == 0,
                "28 phase reversal and cost decision")
    digits28 = study28["arithmetic"]
    ledger28 = digits28["combined_checks"]
    require(digits28["cohorts"] == 2 and digits28["worlds_per_cohort"] == 2*digits28["worlds_per_panel"] == 24
            and digits28["reads_per_episode"]["sparse"]*32 == digits28["reads_per_episode"]["dense"]
            == digits28["acknowledged_updates_per_episode"] == 320
            and sum(digits28["late_crossed_identical"]) == digits28["paired_futures_per_cohort"]*2 == 384
            and digits28["shuffled_still_distinct"] == [4,0] and digits28["qualified_conditions"] == [0,0]
            and digits28["conditions_per_cohort"] == 8 and digits28["criteria_per_condition"] == 11,
            "28 signed digit controls")
    require(ledger28["updates_and_ledgers"] == 538880 and ledger28["sparse_reads"] == 16840
            and ledger28["signed_potential"] == 467968 and ledger28["all_width_task_outputs"] == 1117440
            and ledger28["native_subset_outputs"] == 744960 and ledger28["scaling_outputs"] == 279360,
            "28 distinct arithmetic checks")
    work28 = digits28["work_saving_percent_vs_binary_mean_95_low_high_by_cohort"]
    require(len(work28) == 8 and all(len(values) == 2 for values in work28.values()), "28 arithmetic conditions")
    for name,values in work28.items():
        positive = name in ("boundary_canonical_sparse","boundary_uniform_sparse")
        require(all(low < average < high and (low > 0 if positive else high < 0) for average,low,high in values),
                "28 operation counts and intervals")
    for contract in ("sparse","dense"):
        t = digits28["all_width_task_cpu_ms_by_cohort"][contract]
        require(all(0 < t["direct"][i] < min(t["signed_scalar"][i],t["signed_packed"][i]) for i in (0,1)),
                "28 equal-output software CPU")
    study29 = read("catalog/cycle29.json")
    require(len(study29["evidence"]) == 11, "29 published fingerprints")
    block29 = study29["metrics"]["arithmetic"]
    ck = block29["checks"]
    require(ck["target"] + ck["ordinary_source"] + ck["shared_source"] == 2691
            and ck["nodes"] == 596715 and block29["unique_plan_records"] == 99
            and block29["node_order"] == ["full","partial","unrelated","short"], "29 repeated checks")
    require(len(block29["profiles"]) == 2, "29 profiles")
    for i, sample in enumerate(block29["profiles"]):
        require(sample["ordinary_nodes"][1] == [751,2587][i] and sample["acquired_nodes"][1] == [633,1572][i]
                and sample["acquired_nodes"][0] == sample["full_current_only_basis"] == [508,1320][i]
                and sample["acquired_nodes"][2:] == sample["ordinary_nodes"][2:], "29 node counts")
        require([c[2] for c in sample["composition_rows"]] == [[4,4,0,0],[8,7,0,0]][i],
                "29 recorded multi-source rows")
        cost = sample["whole_cpu_ms"]
        require(cost["acquired-DAG"] == [14.779,71.114][i]
                and cost[sample["strongest_fixed"]] == [1.366,28.936][i]
                and cost["free-selection-DAG"] == [2.295,18.240][i], "29 total costs")
    local29 = study29["metrics"]["composition"]
    totals = local29["combined_checks"]
    require(totals["exactFreshVectorOutputs"] == totals["exactFullPhysicalCostChecks"] == 13536
            and totals["exactTaskOnlyTaggedVectorOutputs"] == 13440 and local29["persistent_history_pairs"] == 384,
            "29 local study denominators")
    cohorts = local29["cohorts"]
    for i, name in enumerate(("primary","replication")):
        panel = cohorts[name]
        for label, value in totals.items():
            require(value == sum(c["official_checks"][label] for c in cohorts.values()), "29 cohort counts")
        for label, expected in (("pair",2),("higher",3+i)):
            outcome = panel["panels"][label]
            require(outcome["n"] == 12 and len(outcome["gates"]) == 17 and not outcome["qualified"]
                    and sum(outcome["gates"].values()) == outcome["passed_gates"] == expected, "29 registered decision")
            for control in ("crossed","shuffled"):
                mean, lower, upper = outcome["complete_work_percent"]["late"][control]
                require(lower <= mean <= upper and mean < 5, "29 late criterion")
        witness = panel["example"]
        recorded = witness["late_work"]
        require([recorded[k] for k in ("matched","crossed","shuffled","equal_rates","frozen","direct")] ==
                [[18907,19229,19197,20079,17664,2000],[18715,18602,18418,19456,17174,2000]][i]
                and recorded["crossed"] - recorded["matched"] == [322,-113][i]
                and witness["changed_trees"] == 4-i, "29 late example and reversal")
        require(witness["lifetime_work"]["composition"] == [63327,64397][i]
                and witness["lifetime_work"]["direct"] == 7000, "29 complete example")
        for width in (2,4,8):
            bound = panel["bounds"][str(width)]
            require(bound["queries"] == 2256 and bound["minimum_excess"] >= bound["lower_bound"] ==
                    18*(9*width*width-width), "29 modeled lower bound")
    require(local29["task_only_cpu_ms"]["direct"] == [59.087,60.216] and
            local29["task_only_cpu_ms"]["composition"] == [268.108,271.335], "29 software trials")
    study30 = read("catalog/cycle30.json")
    require(len(study30["evidence"]) == 9, "30 evidence identities")
    m30 = study30["metrics"]
    totals = m30["counts"]
    require(totals["worlds"] == 48 and totals["events"] == 34224 and
            totals["vectors"] == 27840 and totals["updates"] == 6384 and
            totals["events"] == totals["vectors"] + totals["updates"] and
            totals["task_outputs"] == 38208, "30 counts and repeated outputs")
    methods = ["candidate", "direct", "global", "tree", "frozen", "reset"]
    for j, name in enumerate(["stable", "churn"]):
        example = m30["examples"][name]
        work = example["lifetime"]
        require([work[k] for k in methods] ==
                [[32947,41648,23886,29455,29427,39312],[22780,10904,16499,9621,18470,23032]][j]
                and work["direct"] - work["candidate"] == [8701,-11876][j], "30 full work")
        require(example["world"] == j and example["early"] == [[2488,8599,6663],[2726]*3][j]
                and example["late"] == [[2488]*3,[2726]*3][j], "30 histories")
    for j, name in enumerate(["primary", "replication"]):
        group = m30["cohorts"][name]
        stable, churn = group["stable"], group["churn"]
        require([stable["passed"], churn["passed"]] == [2,1], "30 qualification")
        require(stable["early"]["crossed"][0] == 77.914 and stable["full"]["crossed"][0] == 48.106
                and stable["early"]["shuffled"][0] == [30.586,31.060][j], "30 initial effect")
        for condition in [stable, churn]:
            for period in ["late", "revised_late"]:
                require(all(condition[period][h] == [0,0,0] for h in ("crossed", "shuffled")),
                        "30 no late advantage")
            for triple in condition["lifetime"].values():
                require(len(triple) == 3 and triple[1] <= triple[0] <= triple[2], "30 interval")
        require([stable["lifetime"][k][0] for k in methods[1:5]] ==
                [[28.762,-27.334,-9.443,-7.890],[28.792,-27.281,-6.244,-7.895]][j] and
                stable["lifetime"]["direct"][1] > 0 and
                churn["lifetime"]["direct"][0] == [-113.785,-113.786][j], "30 savings vs complete work")
        times = group["task_cpu_ms"]
        require([times[k] for k in methods[:4]] ==
                [[92.772,94.264,97.811,81.694],[93.031,93.858,97.407,83.798]][j]
                and times["tree"] == min(times.values()), "30 measured task CPU")
    meta30 = m30["metadata"]
    require(meta30["programs"] == 420 and meta30["nodes"] == 412188 and meta30["pairs"] == 1680
            and meta30["incremental_ms"] == 1.393 and meta30["budget_ms"] == 0.884,
            "30 separate timing check")
    study31 = read("catalog/cycle31.json")
    require(len(study31["evidence"]) == 7, "31 evidence identities")
    m31 = study31["metrics"]
    require(m31["counts"]==dict(worlds=48, pulses=280080, replacements=279552, gate_contacts=175104,
        gate_changes=60747, exchanges=62755, null_exchanges=17996, causal_probes=1152,
        ordinary_outputs=444096), "31 event counts")
    for i, group in enumerate(("primary", "replication")):
        rows = m31["examples"][group]
        c31 = m31["cohorts"][group]
        require(len(rows)==12 and all(row["out_of"]==64 for row in rows), "31 world counts")
        h31=c31["B8"]["late_hits"]
        require(h31["out_of"]==768 and all(h31[k]==sum(r[k] for r in rows) for k in h31), "31 late prediction counts")
        require([h31[k] for k in ("matched","crossed","shuffled","none","transition")]==
                [[323,270,297,319,342],[314,291,286,319,337]][i], "31 history controls")
        require([c31[b]["gates_passed"] for b in ("B4","B8")]==[[1,5],[2,4]][i] and
                all(c31[b]["qualified"] is False for b in ("B4","B8")), "31 qualification")
        require(c31["B8"]["contrasts_pp"]["raw_specific"][1]>0 and
                c31["B8"]["contrasts_pp"]["raw_vs_none"][1]<0, "31 different controls")
    for j, info in enumerate(m31["information"]):
        require(info["B"]==1+j and info["L"]==1 and info["known_law_predictive_bits"]==0 and
                0 < info["raw_predictive_bits"] < info["predictive_bits"] < info["retained_bits"], "31 tiny models")
    plans31=m31["intrinsic"]
    require([sum(x[k] for x in plans31.values()) for k in ("programs","nodes","match_rows")]==[420,414967,1260], "31 plans")
    q31=plans31["q6"]
    require(q31["selected"]==[1320,1572,2587,563] and q31["ordinary"]==[1320,2587,2587,563] and
            q31["absolute_ms"]==1.557 and q31["incremental_ms"]==0.339 and
            q31["native_ms"]["source-bucket-count-once"]==1.302 and
            q31["native_ms"]["source-bucket-double-build"]==2.183, "31 separate planning cost")
    study32 = read("catalog/cycle32.json")
    require(len(study32["evidence"]) == 4, "32 evidence identities")
    m32 = study32["metrics"]
    count32 = m32["counts"]
    require(count32 == dict(actual_requests=17280, exact_scalar_outputs=136320,
                            exact_structural_programs=13632, exact_structural_nodes=23009079,
                            verified_mode_histories=640, exact_paired_source_prefix_semantics=960,
                            identical_mechanism_histories=32), "32 repeated totals")
    groups32 = [m32["cohorts"][g] for g in ("primary", "replication")]
    require(all(count32[k] == sum(g["checks"][k] for g in groups32) for k in count32),
            "32 checks across both groups")
    report32 = m32["report_only"]
    require(report32["also_faster"] == [1,2] and report32["free_oracle_pct"] == [2.01,1.97] and
            report32["hypothetical_matches"] == [134,124] and report32["hypothetical_smaller"] == [6,4] and
            report32["hypothetical_ops_removed"] == [4116,4440], "32 report diagnostics")
    examples32 = report32["smaller_than_fixed_examples"]
    require(examples32[0][0] == [506,756,0.301,0.268] and examples32[0][2] == [1190,1964,2.187,2.479],
            "32 two worked requests")
    for i, group in enumerate(groups32):
        checks = group["checks"]
        require(group["unique_numeric_requests"] == 104 and checks["actual_requests"] == 16*9*20*3 and
                checks["exact_scalar_outputs"] == 68160 and checks["verified_mode_histories"] == 16*20 and
                checks["exact_paired_source_prefix_semantics"] == 8*20*3 and
                checks["identical_mechanism_histories"] == 16, "32 denominators")
        cases32 = examples32[i]
        require(len(cases32) == group["smaller_request_positions"] == [4,5][i] and
                all(0 < a < b and x > 0 and y > 0 for a,b,x,y in cases32) and
                sum(x < y for a,b,x,y in cases32) == report32["also_faster"][i],
                "32 fewer steps versus less CPU")
        rows32 = group["distinct_row_positions"]
        require([rows32[k] for k in ("selected_novel_cross_source_pair_rows",
                "selected_cross_source_nonterminal_pair_rows","selected_later_novel_pair_rows",
                "selected_later_target_origin_rows","selected_later_nonterminal_target_origin_rows")] ==
                [[38,36,24,24,0],[44,43,25,26,2]][i], "32 reuse positions")
        times32 = group["complete_cpu_ms"]
        eligible32 = set(times32) - {"source-selective","conventional-same"}
        best32 = group["best"]
        require(len(eligible32) == 18 and min(eligible32,key=times32.get) == best32 ==
                ["native-current-basis-role","native-current-basis"][i], "32 best fixed method")
        require([times32[k] for k in ("source-selective",best32,"source-fixed","source-eager",
                "source-disabled","conventional-same")] == [[370.645,347.120,374.580,420.254,364.879,371.112],
                [374.457,346.537,371.823,421.086,365.205,371.646]][i], "32 complete CPU")
        require(round((times32["source-selective"]/times32[best32]-1)*100,3) ==
                group["cost_increase_pct"] == [6.777,8.057][i] and
                group["paired_saving_interval_pct"] == [[-9.971,-5.675],[-11.043,-6.424]][i] and
                group["gate"] is False, "32 negative paired intervals and decision")
    study33 = read("catalog/cycle33.json")
    m33 = study33["metrics"]
    c33 = m33["counts"]
    require(study33["id"] == 33 and m33["retrospective_metadata_only"] and
            not m33["new_numeric_execution"] and m33["projected_gate_pct"] == 5, "33 scope")
    require(c33["histories"] == 32 and c33["request_positions"] == c33["source_positions"] +
            c33["target_positions"] == 288 and c33["source_positions"] == c33["source_certificates"] == 64
            and c33["target_positions"] == 224 and c33["nontrivial_target_positions"] == 220,
            "33 historical positions")
    require(c33["modes"] == 11 and c33["repeats"] == 3 and c33["current_plan_checks"] ==
            c33["nontrivial_target_positions"] * c33["modes"] * c33["repeats"] == 7260 and
            c33["current_nodes"] == 9256452, "33 repeated structural checks")
    require(c33["historical_target_programs"] == 23 and c33["historical_pair_proofs"] == 127 and
            c33["implicit_pair_admissions"] == 3 * c33["repeats"] * c33["historical_pair_proofs"] == 1143 and
            c33["capacity_recovered"] == 3 * c33["repeats"] * c33["previously_declined_sources"] == 144,
            "33 unique inputs versus repeated positions")
    correction33 = m33["correction"]
    require(correction33["initial_failure"] == "AssertionError" and
            correction33["corrected_receipts"] == c33["modes"] * c33["repeats"] * c33["histories"] == 1056 and
            set(correction33["changed_in_memory_only"]) == {"source.wall_ns","current.wall_ns","whole.wall_ns"} and
            correction33["reconstructed_from_individual_receipts"] and not correction33["retimed"] and
            not correction33["cpu_or_semantic_fields_changed"], "33 elapsed time correction only")
    groups33 = [m33["cohorts"][k] for k in ("primary","replication")]
    for k33 in ("histories","source_positions","target_positions","nontrivial_target_positions",
                "historical_pair_proofs","previously_declined_sources"):
        require(sum(g33[k33] for g33 in groups33) == c33[k33], "33 combined "+k33)
    for i33, g33 in enumerate(groups33):
        cpu33, best33, p33 = g33["cpu_ms"], g33["best"], g33["projection"]
        require(g33["histories"] == 16 and g33["previously_declined_sources"] == 8 and
                g33["nontrivial_target_positions"] == 110 and len(cpu33) == 11 and
                min(cpu33,key=cpu33.get) == best33 == ["basis-role","basis-identity"][i33], "33 comparison")
        require([cpu33[k] for k in ("full-capped","full-expanded","implicit-lazy","conventional-same",
                best33,"implicit-scan")] == [[72.651,70.424,35.635,35.221,25.660,37.772],
                [71.685,69.634,35.319,35.502,25.591,37.686]][i33] and
                round(100*(cpu33["implicit-lazy"]/cpu33[best33]-1),2) == g33["cost_increase_pct"] and
                round(g33["corrected_wall_ms"]["implicit-lazy"],3) == [35.638,35.312][i33],
                "33 total CPU and corrected wall time")
        require([g33["estimated_peak_bytes"][k] for k in ("implicit-lazy","implicit-scan","full-capped",
                "full-expanded")] == [[114360,35808,3815680,6101044],[113276,36084,3812228,6104220]][i33],
                "33 estimated storage")
        nodes33 = g33["planned_nodes"]
        require(nodes33["implicit-lazy"] == nodes33["conventional-same"] and
                nodes33["full-expanded"]-nodes33["implicit-lazy"] == [5,3][i33] and
                nodes33[best33]-nodes33["implicit-lazy"] == p33["net_nodes"] == [6653,6722][i33] and
                p33["positive_only_nodes"] == [6653,6732][i33] and
                p33["smaller_than_capped_requests"] == [9,7][i33] and
                p33["smaller_than_old_ordinary_requests"] == 16, "33 changes in planned steps")
        old33 = read("catalog/cycle32.json")["metrics"]["cohorts"][("primary","replication")[i33]]
        require(old33["best"] == p33["old_best_mode"] and old33["complete_cpu_ms"][old33["best"]] ==
                p33["old_complete_cpu_ms"] == p33["old_best_whole_cpu_ns"]/1e6,
                "33 earlier execution baseline")
        gain33 = p33["positive_only_proportional_arithmetic_ns"]
        extra33 = p33["actual_metadata_extra_ns"]
        initial33 = p33["old_binary_source_extra_ns"]
        net33 = gain33-extra33-initial33
        require(round((cpu33["implicit-lazy"]-cpu33[best33])*1e6) == extra33 and
                abs(net33-p33["projected_positive_only_savings_ns"]) < 0.01 and
                [round(v/1e6,3) for v in (gain33,extra33,initial33,net33)] ==
                [p33[k] for k in ("opportunity_ms","extra_metadata_ms","source_surcharge_ms","net_ms")],
                "33 projection accounting")
        require(round(100*net33/p33["old_best_whole_cpu_ns"],3) == p33["savings_pct"] == [0.602,1.045][i33] and
                round(100*gain33/p33["old_best_whole_cpu_ns"],2) == p33["free_overhead_pct"] == [3.65,3.86][i33] and
                p33["savings_pct"] < p33["free_overhead_pct"] < m33["projected_gate_pct"] and
                not p33["prospective_gate"] and not p33["measured_numeric"], "33 failed projection threshold")
    mem33 = m33["memory32"]
    dev33, panel33 = mem33["development"], mem33["analytic_panel"]
    require(mem33["exact_expectations"] and mem33["ordinary_count_equivalent"] and
            not mem33["slow_switch_gate"] and mem33["fresh_cohorts_run"] == 0 and
            dev33["fixtures"] == 6 and dev33["literal_count_digest_identical"] and
            dev33["exhaustive_B2_rows"]*dev33["marks_per_row"] == dev33["check_counts"]["color_symmetry"] == 2880 and
            dev33["check_counts"]["pulses"] == 3744 and dev33["check_counts"]["ordinary_outputs"] == 720,
            "32 supplement, fixed checks and trial limits")
    require(panel33["horizons"] == [16,64,256] and panel33["prefix_checks"] == panel33["prefix_panels"]*255 == 2040
            and [panel33[k] for k in ("stationary","finite","revision")] == [24,48,12] and
            mem33["reversal_first_change_mean_ticks"] == {"reactive":"40/9","direct":"10/9"},
            "32 supplement, model expectations")
    for i33, b33 in enumerate(("B2","B8")):
        data33 = mem33["finite"][b33]
        for h33 in panel33["horizons"]:
            stable33 = data33["0"][str(h33)]
            slow33 = data33["1/32"][str(h33)]
            require(all(abs(r["reactive_pct"]-r["direct_pct"]-r["difference_pp"]) < 1e-6 for r in
                        (stable33,slow33)) and slow33["difference_pp"] < 0 and slow33["efficiency_ratio"] < 1 and
                    (stable33["efficiency_ratio"] > 1) == (h33 >= [64,256][i33]),
                    "32 supplement, observed windows of calculated work")
        forecast33 = mem33["bayes"][b33]["1/32"]
        require(round(data33["0"]["256"]["difference_pp"],3) == 4.820 and
                round(data33["1/32"]["256"]["difference_pp"],3) == [-1.504,-3.412][i33] and
                forecast33["tick"] == 8 and round(forecast33["optimal_pct"],2) == 83.76 and
                round(forecast33["material_pct"],2) == [76.75,62.75][i33], "32 supplement, two comparisons")

    response33=m33["response33"]
    stationary33=response33["slow_switch"]["B8"]
    rc33=response33["counts"]
    require(rc33["finite_cases"]*256 == rc33["ticks_in_internal_grade"] == 12288 and
            rc33["nested_horizon_totals"] == 144 and rc33["stationary_cases"] == 32 and
            rc33["fresh_cohorts"] == 0, "33 analytical scope")
    for k33 in ("reactive","direct"):
        point33=stationary33[k33]
        require(abs(point33["hit"]-(1+0.8*point33["C"])/2) < 1e-12 and
                abs(point33["alignment"]-point33["U"]/point33["V"]) < 1e-12 and
                point33["work"]>=point33["minimum_with_base"], "33 stationary check")
    require(stationary33["reactive"]["hit"] < stationary33["direct"]["hit"] and
            stationary33["reactive"]["work"] > stationary33["direct"]["work"], "33 cost tradeoff")
    study34 = read("catalog/cycle34.json")
    m34 = study34["metrics"]
    c34, checks34, targets34 = m34["counts"], m34["counts"]["checks"], m34["targets"]
    require(study34["id"] == 34 and m34["disclosed_only"] and m34["structural_only"]
            and not m34["numeric_execution"] and not m34["external_replication"], "34 study scope")
    require(c34["paired_prefixes"]*2 == c34["histories"] == 8 and
            c34["sources"] == 16 and c34["targets"] == 24 and
            c34["explicit_roles"] == c34["opaque"] == 20 and
            c34["sources"] + c34["targets"] == c34["explicit_roles"] + c34["opaque"] and
            c34["feasible_targets"] == len(targets34) == 22 and
            c34["targets"]-len(targets34) == c34["required_refusal_targets"] == 2,
            "34 positions in paired histories")
    trials34 = c34["modes"] * c34["repeats"]
    require(c34["modes"] == 11 and c34["repeats"] == 3 and
            checks34["source_plans"] == c34["sources"] * trials34 == 528 and
            checks34["plans"] - checks34["source_plans"] == len(targets34)*trials34 == 726 and
            checks34["exact_refusals"] == c34["required_refusal_targets"]*trials34 == 66 and
            checks34["cost_receipts"] == checks34["plans"] + checks34["exact_refusals"] == 1320 and
            checks34["candidate_plans"] == 204 and checks34["mapped_subtrees"] == 348,
            "34 plan checks versus alternatives and repeated refusals")
    indexed34 = {(r["history"],r["id"]):r for r in targets34}
    require(set(indexed34) == {("h0"+str(h),"t"+str(t)) for h in range(8) for t in range(3)}
            - {("h06","t2"),("h07","t2")}, "34 feasible requests and two required refusals")
    for (h34,t34), row34 in indexed34.items():
        earlier34 = row34["prior_request_ids"]
        require(len(earlier34) == len(set(earlier34)) and
                set(earlier34) <= set(["s0","s1"] + ["t"+str(t) for t in range(int(t34[1]))])
                and row34["selected_prior"] == bool(earlier34)
                and (not earlier34 or row34["distinct_prior_traces"] == len(earlier34)),
                "34 selected earlier blocks "+h34+" "+t34)
        require(0 < row34["global_optimum"] <= min(row34["candidate_work"], row34["ordinary_portfolio_work"])
                and row34["candidate_work"]-row34["ordinary_portfolio_work"] == row34["difference"],
                "34 target work "+h34+" "+t34)
    require(sum(r["selected_prior"] for r in targets34) == c34["selected_prior"] == 6 and
            sum(len(r["prior_request_ids"]) >= 2 for r in targets34) == c34["selected_distinct_traces"] == 5,
            "34 earlier plans actually selected")
    differences34 = [r["difference"] for r in targets34]
    require(sum(x < 0 for x in differences34) == c34["better_than_portfolio"] == 1 and
            differences34.count(0) == c34["tied_with_portfolio"] == 15 and
            sum(x > 0 for x in differences34) == c34["worse_than_portfolio"] == 6,
            "34 target outcomes")
    for key34, values34 in [(("h04","t1"),[1836,1881,1836,["s0","s1"]]),
                            (("h00","t0"),[6151,6151,6151,["s0","s1"]]),
                            (("h02","t1"),[3250,2869,2845,["s1"]])]:
        require([indexed34[key34][k] for k in ("candidate_work","ordinary_portfolio_work","global_optimum",
                 "prior_request_ids")] == values34, "34 worked example "+str(key34))
    cpu34, work34 = m34["cpu_ms"], m34["modeled_scalar_work"]
    candidate34 = m34["candidate"]
    totals34 = {"prior-compose-lazy":(3.193,89573), "portfolio":(3.297,89089),
                "weighted-minfill":(0.799,89844), "exact-dp":(104.261,85347),
                "conventional-same":(3.149,89573), "greedy-cost":(1.188,283126),
                "greedy-size":(1.217,181757), "separator-dp":(2.019,245218),
                "prior-full-cache":(4.386,89089), "prior-compose-portfolio":(4.516,89044),
                "conventional-eager":(3.724,89555)}
    require(set(totals34) == set(cpu34) == set(work34) and
            all((cpu34[k],work34[k]) == v for k,v in totals34.items()) and
            min(cpu34,key=cpu34.get) == "weighted-minfill" and min(work34,key=work34.get) == "exact-dp" and
            candidate34 == "prior-compose-lazy" and m34["conventional_same_semantics"] and
            work34[candidate34] == work34["conventional-same"] and
            work34[candidate34]-work34["portfolio"] == sum(differences34) == 484,
            "34 planning time and modeled operations")
    economics34 = m34["economics"]
    frozen34, extra34 = economics34["frozen"], economics34["supplemental"]
    require(not frozen34["passed"] and frozen34["status2_excluded"] and frozen34["eligible_modes"] == 0 and
            not extra34["passed"] and extra34["refusal_planning_charged"] and extra34["refusal_work"] == 0 and
            extra34["same_totals"] and extra34["common_ns_per_op_interval"] is None and
            not economics34["hypothetical_only"]["executed"], "34 original and supplemental findings")
    require(economics34["required_gain_pct"] == 5 and len(economics34["fixed_comparators"]) == 8 and
            set(economics34["fixed_comparators"]) == set(totals34) -
            {candidate34, "conventional-same", "prior-compose-portfolio"} and
            100 * round(cpu34[candidate34]*1000) > 95 * round(cpu34["portfolio"]*1000) and
            100 * work34[candidate34] > 95 * work34["portfolio"],
            "34 five percent saving impossible against the current portfolio at a common nonnegative price")

    shared34 = m34["sharing"]
    require(shared34["finite_pairs"] == 75 and shared34["finite_wins"] == 0 and shared34["analytical_only"]
            and not shared34["prospective_gate_passed"] and shared34["prospective_cohorts_opened"] == 0
            and shared34["shift_windows"] == [16,64] and len(shared34["lifetime128"]) == 3
            and all(r["correct_per_work"] < r["direct"] for r in shared34["lifetime128"]),
            "34 modeled sharing scope and controls")
    require([r["n"] for r in shared34["examples"]] == [16,64,256] and
            all(r["accuracy"] > r["direct"] and r["relative_efficiency"] < 1 and
                abs((r["accuracy"] * r["direct_work"]) / (r["direct"] * r["paid_work"]) - r["relative_efficiency"]) < 1e-10
                for r in shared34["examples"]), "34 sharing accuracy and efficiency")
    study35 = read("catalog/cycle35.json")
    m35 = study35["metrics"]
    t35 = m35["timing"]
    pairs35 = t35["cold_pairs"]
    require(study35["id"] == 35 and m35["source_package"] == "0.73.0" and
            m35["proof_formats"] == [1, 2] and m35["supplied_sql"] is True and
            m35["detail_limit"] == 32 and m35["model_calls"] == 0 and
            m35["core_tests"] == 3 and m35["supplemental_tests"] == 1 and m35["typed_cases"] == 3,
            "35 supplied SQL and scope of the core checks")
    require(all(m35[k] is False for k in ("prior_key_discovery_timed", "office_export_timed",
            "cpu_measured", "warm_comparison", "full_export_v2_qualified", "installed_app_tested",
            "external_replication", "rerun", "loose_native_or_raw_logs_opened")),
            "35 timing study limits")
    require(t35["one_synthetic_fixture"] is True and t35["measured_followups"] == 2*len(pairs35) == 6 and
            t35["order_for_values"] == ["split", "fused"] and m35["queries_uncached"] is True and
            t35["queries"] == {"split":4, "fused":3},
            "35 three uncached pairs on one fixture")
    from decimal import Decimal as D35

    def reduced35(split, fused, reported, tolerance):
        # The source calculated percentages before rounding the elapsed times.
        pct, half = D35(reported), D35("0.0005")
        low = 100 * (1 - (fused + tolerance) / (split - tolerance))
        high = 100 * (1 - (fused - tolerance) / (split + tolerance))
        return low <= pct + half and high >= pct - half

    observed35 = [
        (["545.463", "421.302"], [491, 360], "22.763"),
        (["549.368", "410.244"], [497, 359], "25.324"),
        (["548.082", "413.173"], [484, 362], "24.615"),
    ]
    half35 = D35("0.0005")
    for i35, pair35 in enumerate(pairs35):
        order35 = ["fused", "split"] if i35 == 1 else ["split", "fused"]
        require(pair35["order"] == order35 and
                (pair35["turn_ms"], pair35["query_ms"], pair35["turn_pct"]) == observed35[i35],
                "35 run order, follow-up and query times in pair " + str(i35+1))
        split35, fused35 = map(D35, pair35["turn_ms"])
        require(0 < pair35["query_ms"][0] <= split35 <= 600 and
                0 < pair35["query_ms"][1] <= fused35 < split35 and
                reduced35(split35, fused35, pair35["turn_pct"], half35),
                "35 query time within each elapsed time and split baseline")
    for key35, field35, saved35, pct35, tol35 in (
            ("wallMs", "turn_ms", "134.909", "24.615", half35),
            ("nativeQueryMs", "query_ms", "131", "26.680", D35(0))):
        a35, b35 = (sorted(D35(pair[field35][col]) for pair in pairs35)[1] for col in (0, 1))
        med35 = t35["route_medians"][key35]
        require(med35 == {"split_ms":str(a35), "fused_ms":str(b35), "saved_ms":saved35, "lower_pct":pct35}
                and a35-b35 == D35(saved35) and reduced35(a35,b35,pct35,tol35),
                "35 separate route medians and savings for " + key35)

    later35 = m35["compatibility"]
    require(not m35["full_export_v2_qualified"] and later35["migrated_v1"] and
            later35["historical_cases"] == 19 and later35["grouped_cases"] == 20 and
            later35["v1_recoveries"] == 1 and later35["v1_repeat_writes"] == later35["v1_resume_queries"] == 0
            and later35["alternate_retained_after_deletion"] and later35["final_version_substitution_refused"]
            and not any(later35[k] for k in ("installed_app_tested","power_loss_tested","concurrent_render_revocation_tested")),
            "35 later document controls are separate from elapsed timing")
    # Work from the selected measurements. No database or worker is needed.
    from decimal import Decimal as D36
    from statistics import median as median36
    from fractions import Fraction as F36
    study36 = read("catalog/cycle36.json")
    m36 = study36["metrics"]
    history36 = m36["historical"]
    scope36 = m36["scope"]
    require(study36["id"] == 36 and len(study36["evidence"]) == 12 and
            m36["followUp"] == dict(positions=22,matches=3,restored=True,rechecked=3,queries=3,actual=31,expected=30,unused=1,timed=False) and
            all(not scope36[k] for k in ("priorKnowledge", "engineRun", "modelCalls", "totalCPU", "energy",
                                        "installed", "externalReplication")), "36 recorded comparison only")
    require(m36["profiles"] == 2 and [m36["profiles"]+n for n in m36["directOrPacked"]] ==
            m36["queries"] == [34, 11] and m36["withheldInitial"] == "data_duplicate_join", "36 query accounting")
    require(history36["controlAcceptedProofs"] + scope36["withheldControls"] == history36["controlTurns"] == 11
            and history36["controlCandidatePositions"] == 332 and history36["controlCompleteMatches"] == 44
            and history36["focusedTurns"] == 2 and history36["focusedCandidatePositions"] == 256
            and history36["focusedCompleteMatches"] == 144, "36 additional controls")
    totals36 = [0, 0, 0]
    def diff36(pair):
        return 100 * (1 - pair[1] / pair[0])
    for kind36, hits36 in (("aliases",128),("near-alias",16)):
        row36 = m36["medians"][kind36]
        trials36 = row36["trials"]
        require(len(trials36) == scope36["pairedRepeats"] == 3 and
                [v["firstMethod"] for v in trials36] == ["legacy","pool","legacy"], "36 order of methods")
        wall36 = [median36(v["wallMs"][i] for v in trials36) for i in (0,1)]
        pair36 = [diff36(v["wallMs"]) for v in trials36]
        require(min(pair36)>0 and wall36 == row36["wallMs"] and row36["fullMatchesPerTurn"]==hits36
                and round(diff36(wall36),3)==row36["wallReductionPct"]
                and round(median36(pair36),3)==row36["pairedMedianPct"]
                and [round(min(pair36),3),round(max(pair36),3)]==row36["rangePct"], "36 time and pair summaries")
        require(round(-diff36(row36["peakBytes"]),3)==row36["peakIncreasePct"]>0
                and round(diff36(row36["nativeWallMs"]),3)==row36["nativeWallReductionPct"]
                and round(diff36(row36["rendererUs"]),2)==row36["rendererReductionPct"], "36 distinct resources")
        x36,y36 = map(D36,row36["firstUnroundedMs"])
        require([float(round(v,3)) for v in (x36,y36)]==row36["firstResultMs"] and
                round(y36-x36,3)==D36(str(row36["firstDelayMs"]))>0, "36 first result uses original precision")
        totals36[0]+=2*len(trials36)
        totals36[1]+=2*len(trials36)*hits36
        totals36[2]+=len(trials36)*sum(m36["queries"])
    require(len(m36["medians"])==scope36["syntheticInputs"]==2 and
            totals36==[history36["pairedTurns"],history36["pairedCompleteMatches"],history36["pairedQueries"]]==[12,864,270]
            and totals36[0]*scope36["positionsPerRequest"]==history36["pairedCandidatePositions"]==1536,
            "36 repeated positions and contacts")
    a36=m36["assignment"]
    q36=F36(a36["repeatProbability"])
    require(a36["clients"]==6 and a36["switchMean"]==49 and a36["switchShortest"]==7 and
            F36(a36["switchWithinSeven"])==F36(1,64) and
            q36+(1-q36)*a36["switchMean"]==a36["retained"]==13 and a36["reset"]==25 and
            q36+(1-q36)*a36["switchShortest"]==F36(a36["shortest"])==F36(5,2) and
            a36["states"]*2==a36["checks"]==190 and a36["cases"]==24 and a36["mixtures"]==30,
            "36 assignment handoffs separate from time")
    require(m36["signedPairs35"]==dict(supplied=True,accuracyRatioLimit="9/8",base=7,strictExtraLimit=1),
            "35 ideal supplied pair bound")
    # The timings are recorded measurements. No native service is invoked.
    from statistics import median as middle37
    from fractions import Fraction as Q37
    study37=read("catalog/cycle37.json")
    m37=study37["metrics"]
    h37=m37["historical"]
    s37=m37["scope"]
    require(study37['id']==37 and len(study37['evidence'])==14 and all(not s37[k] for k in
            ('priorKnowledge','engineRun','modelCalls','totalCPU','energy','installed','externalReplication')), "37 scope")
    require(m37["profiles"]==2 and m37["candidates"]==[9,1] and [2+x for x in m37["candidates"]]==m37["queries"]==[11,3]
            and (m37["batches"],m37["inputRows"])==(2,4), "37 queries and batches")
    def saving37(t):
        return 100*(t[0]-t[1])/t[0]
    totals37=[0,0,0]
    for k37,hits37,size37 in (("aliases",128,176),("near-alias",16,224)):
        d37=m37["medians"][k37]
        t37=d37["trials"]
        require(len(t37)==s37["pairedRepeats"]==3 and [x["firstMethod"] for x in t37]==["pool","program","pool"] and d37["fullMatchesPerTurn"]==hits37 and d37["sourceBytes"]==size37,"37 inputs")
        wall37=[middle37(x["wallMs"][i]for x in t37)for i in (0,1)]
        pair37=[saving37(x["wallMs"]) for x in t37]
        require(wall37==d37["wallMs"] and min(pair37)>0 and round(saving37(wall37),3)==d37["wallReductionPct"]
                and round(middle37(pair37),3)==d37["pairedMedianPct"]
                and [round(min(pair37),3),round(max(pair37),3)]==d37["rangePct"],"37 median versus paired reductions")
        require(round(saving37(d37["workerPeakBytes"]),3)==d37["peakReductionPct"]>0 and
                all(d37[field][0]>d37[field][1]>0 for field in ("rendererCPUTotalUs","nativeQueryWallMs","firstNativeReadyMs")),"37 resources")
        totals37[0]+=len(t37)*2
        totals37[1]+=len(t37)*2*hits37
        totals37[2]+=len(t37)*sum(m37["queries"])
    require(len(m37["medians"])==s37["syntheticInputs"]==2 and totals37==[12,864,84]==
            [h37["pairedTurns"],h37["pairedCompleteMatches"],h37["pairedNativeQueries"]]
            and h37["pairedTurns"]*s37["positionsPerRequest"]==h37["pairedCandidatePositions"]==1536,"37 denominators")
    require(h37["primaryControlAcceptedProofs"]+h37["primaryControlWithheldProofs"]==h37["primaryControlTurns"]==18
            and h37["primaryControlCandidatePositions"]==301 and h37["primaryControlCompleteMatches"]==125
            and h37["focusedTurns"]==2 and h37["focusedCandidatePositions"]==256 and h37["focusedCompleteMatches"]==144,"37 controls")
    require(m37["compatibility"]==dict(normalAndGrouped=10,earlierRoute=4,sameWorker=False,timed=False),"37 later checks separate")
    f37=m37["followUp"]
    require(f37["paid"]==f37["expected"]==15 and sum(f37["offsets"])==0 and sum(map(abs,f37["offsets"]))==f37["absoluteDifference"]==10
            and f37["rechecked"]==3 and f37["financeQueries"]==[3,0,0] and not f37["timed"],"37 report follows a separate request")
    c37=m37["composition"]
    visits37=[]
    for direct37,pairs37 in c37["directAndPairMasks"]:
        inner37=direct37
        for bit37 in range(64):
            if pairs37 & (1<<bit37):
                inner37|=1<<(bit37//8)
        visits37.append(inner37.bit_count()+pairs37.bit_count())
    require(c37["positions"]==48 and c37["records"]==104 and c37["words"]==1682 and c37["observations"]==[0,1,2,6]
            and visits37==c37["visits"]==[12,4,2,0] and not c37["measuredSpeed"] and
            2*Q37(5,12)**2+Q37(5,12)-1==Q37(c37["answer"])==Q37(-17,72),"37 conditional value and derived visits")
    transport37=m37["transport"]
    stat37=transport37['stationary']
    require(transport37["settings"]==25 and transport37["policies_per_setting"]==4 and
            Q37(stat37["known"])<Q37(stat37["material"])<Q37(stat37["fixed_toward_lower_bound"]),"37 material controls")
    require([x["horizon"] for x in transport37["rows"]]==[4,8,16,32],"37 horizons")
    for row37 in transport37["rows"]:
        elem37,prior37,reset37,aware37,best37=map(Q37,row37["switched"])
        require(min(prior37,reset37)>elem37>aware37>=best37 and Q37(row37["stable"][2])<Q37(row37["stable"][0]),"37 stronger comparisons")
    # Recalculate only the published examples. No engine, timing or device run.
    from fractions import Fraction as Q38
    study38 = read("catalog/cycle38.json")
    m38 = study38["metrics"]
    require(study38["id"] == 38 and len(study38["evidence"]) == 9 and
            all(m38["scope"][k] is False for k in
                ("speedClaim", "physicalRun", "installed", "externalReplication", "inquiryRun")), "38 scope")
    require((m38["baseLaws"], m38["perLaw"], m38["observations"]) == (8, 4, [4, 4, 3]) and
            (m38["records"], m38["words"], m38["nativeTests"]) == (124, 7145, 26+12+6) and
            (m38["guardedSteps"], m38["workflowMs"]) == (16, 11730), "38 recorded denominators")
    steps38 = m38["steps"]
    require(steps38 == ["AB", "ABH", "ABHAB"] and
            [2**len(s) for s in steps38] == m38["degrees"] == [4, 8, 32], "38 selected programs")

    # Ordinary exact arithmetic on the expanded quartic is a separate control.
    def p38(x):
        return (2*x**4 + 8*x**3 + 11*x*x + 6*x - 9) / 9
    def r38(x):
        return 1 + (p38(x)-1)**2 / 2
    def t38(x):
        return p38(r38(x))
    def chain38(steps, x):
        for op in steps:
            if op == "A":
                x = (x*x + 2*x) / 3
            elif op == "B":
                x = 2*x*x + x - 1
            elif op == "H":
                x = (x*x - 2*x + 3) / 2
            else:
                require(op == "K", "38 constant entry")
                x = Q38(3)
        return x

    # Retain caller positions even if multiple entries give the same value.
    def counts38(entries, evidence):
        candidates = list(entries) + [inner+outer for inner in entries for outer in entries]
        counts = [len(candidates)]
        for x, y in evidence:
            candidates = [s for s in candidates if chain38(s, Q38(x)) == y]
            counts.append(len(candidates))
        return counts
    require(counts38(["AB", "H", "K"], [(0, 3), (1, Q38(3, 2))]) == m38["second"] == [12, 6, 1] and
            counts38(["ABH", "AB"], [(0, 54)]) == m38["third"] == [6, 1], "38 observed candidate positions")
    require(m38["held"] == [48, 5] and set(m38["heldResults"]) == {"R", "T"}, "38 held sets")
    for key38, inputs38, oracle38, seq38 in (
            ("R", [Q38(n,d) for n in range(-8,9) if n for d in (11,-13,17)], r38, steps38[1]),
            ("T", [Q38(1,3), Q38(-1,3), Q38(1,2), Q38(-2,5), Q38(2,3)], t38, steps38[2])):
        pairs38 = [[str(x), str(oracle38(x))] for x in inputs38]
        require(sorted(pairs38) == sorted(m38["heldResults"][key38]) and
                all(chain38(seq38, x) == oracle38(x) for x in inputs38), "38 exact held pairs " + key38)
    conflict38 = m38["conflict"]
    require(conflict38["input"] == 2 and conflict38["remaining"] == 0 and
            chain38(steps38[1], Q38(2)) == r38(Q38(2)) == Q38(conflict38["copy"]) == Q38(9059,81) and
            Q38(conflict38["later"]) == Q38(9140,81) != r38(Q38(2)) and
            m38["duplicate"] == 4, "38 immutable copy and separate duplicate positions")

    # Ideal two-mode formulas in normalized time, with zero gating overhead.
    mat38 = m38["material"]
    u38, b38, w38, threshold38, gate38 = (Q38(mat38[k]) for k in
        ("uniform", "matched", "swapped", "threshold", "gated"))
    require(u38 == 2 and b38 == gate38 == 1 + Q38(1,4) and w38 == 5 and
            threshold38 == (w38-u38)/(w38-b38) == Q38(4,5), "38 ideal time crossover")
    eps38 = Q38(1,2)
    uniform38 = (1-eps38**2)/2 + (1-eps38**8)/8
    balanced38 = (1-eps38**2) * Q38(5,8)
    den38 = mat38["denominator"]
    require(den38 == 2048 and uniform38*den38 == mat38["uniformLoss"] == 1023 and
            balanced38*den38 == mat38["matchedLoss"] == 960 and
            (uniform38-balanced38)*den38 == 63, "38 calculated overshoot at a shared stop")
    # Recalculate the recorded group statistics, without timing new runs.
    from statistics import median as median39
    from fractions import Fraction as Ratio39
    r39 = read("catalog/cycle39.json")
    m39 = r39["metrics"]
    require(r39["id"] == 39 and len(r39["evidence"]) == 7 and
            all(m39["scope"][k] is False for k in
                ("acquisitionTimed", "wasmTimed", "installed", "externalReplication", "defaultPlan")),
            "39 interpretation")
    require((m39["nativeTests"], m39["records"], m39["words"]) == (44, 97, 3648)
            and m39["visits"] == 50 and m39["steps"] == [1341, 949], "39 recorded counts")
    require(Ratio39(2,3)*2**8 == Ratio39(512,3) and
            m39["doubling"] == [23+7*15, 8] and m39["shifts"] == [8*4+64*4]*2, "39 execution examples")
    require([c["key"] for c in m39["cases"]] == ["doubling","shifts","acquired","tiny"] and
            [c["prefixes"] for c in m39["cases"]] == [8,288,16,2] and
            m39["groupColumns"] == ["direct","buildEach","planReady","buildOnly"], "39 comparison")
    per39 = m39["perGroup"]
    require(per39 == 128 and m39["groups"] == 4*5*4 and m39["repeats"] == 5 and
            m39["searches"] == 4*5*3*per39 and m39["compiles"] == 4*5*per39, "39 operations")
    for idx39, case39 in enumerate(m39["cases"]):
        g39 = case39["groupNs"]
        require(len(g39) == 5 and all(len(v)==4 and all(type(t) is int and t>0 for t in v) for v in g39),
                "39 group totals")
        direct39, each39, ready39, build39 = zip(*g39)
        # Add one build to the 128-search total in each repeat before taking the median.
        paid39 = [w + Ratio39(b, per39) for w,b in zip(ready39,build39)]
        require(case39["us"] == [round(float(median39(v)/(1000*per39)),4)
                for v in [direct39,each39,ready39,build39,paid39]], "39 time per operation")
        for label39, run39 in [("cold",each39), ("warm",ready39)]:
            pairs39 = sorted(Ratio39(100*(d-t), d) for d,t in zip(direct39,run39))
            require(case39[label39] == [round(float(pairs39[i]),3) for i in (2,0,4)],
                    "39 paired median and range")
        wins39 = [1 + b // (per39*(d-w)) if d>w else None for d,_,w,b in g39]
        require(wins39 == [case39["breakEven"]]*5 == ([1] if idx39==0 else [None])*5,
                "39 first strict advantage")
    require([v["warm"][0] for v in m39["cases"]] == [96.535,-6.590,-4.505,-2.089],
            "39 preserve all three losses")
    # Check the selected examples and their arithmetic, without a new study.
    from fractions import Fraction as F40
    r40 = read("catalog/cycle40.json")
    m40 = r40["metrics"]
    require(r40["id"] == 40 and len(r40["evidence"]) == 8 and
            all(m40["scope"][k] is False for k in
                ("timed","installed","serialized","externalReplication","physicalRun")), "40 limits")
    require((m40["records"],m40["words"],m40["snapshots"],m40["refused"],m40["receipts"],m40["nativeTests"])
            == (658,16555,577,12,25,44), "40 totals and repeats")
    require(m40["nativeSizes"] == [48,120,1136,528,6960] and m40["wasmSizes"] == [40,112,1104,528,6952],
            "40 object sizes")
    def path40(x):
        a = x*x+1
        u = 2*x*x+3
        b = a*a+1
        v = F40(u*u-2*u+5,4)
        return (a,b,b*b+1),(u,v,v*v+1)
    xs40 = [F40(0),F40(0,-7),F40(1,2),F40(2,4),F40(-1,-2),*range(-8,-1)]
    tags40 = [112,115,116,117,118,120,122,124,126,128,130,132]
    require(m40["story"] == [[t,i,len(set(xs40[:i]))] for i,t in enumerate(tags40,1)], "40 distinct trajectory")
    require(path40(0) == ((1,2,5),(3,2,5)) and path40(2) == path40(-2) == ((5,26,677),(11,26,677))
            and path40(xs40[2])[0][-1] == F40(1937,256)
            and all(path40(x)[0][-1] == path40(x)[1][-1] for x in xs40),
            "40 rational examples")
    require(m40["first"] == dict(tag=133, accepted=len(xs40), lower=9, distinct=len(set(xs40)))
            and m40["first"]["lower"] == m40["baseDegree"]+1 == 2**3+1
            and m40["derivedDegree"] == 4*m40["baseDegree"] == 32, "40 sufficient bound")
    require(m40["conflict"] == dict(x=9,survivors=0)
            and m40["saved"] == dict(x=2,left=path40(2)[0][-1],right=path40(2)[1][-1]), "40 conflict and saved pair")
    require(m40["collision"] == dict(inputs=[29,50,0],buckets=[137,137,364])
            and m40["saturation"] == dict(accepted=513,distinct=513,lower=512), "40 counter limits")
    require(all(not -(2**127) <= x*2 < 2**127 for x in (-(2**127),2**127-1)), "40 intermediate overflow")
    # Arithmetic for the published idealized example. No device experiment.
    from fractions import Fraction as F41
    r41 = read("catalog/cycle41.json")
    m41 = r41["metrics"]
    require(r41["id"] == 41 and len(r41["evidence"]) == 2 and
            all(m41["scope"][k] is False for k in ("physicalRun","simulation","timed","advantage")),
            "41 analytical scope")
    require((m41["start"],m41["g"],m41["pilot"]) == (1,2,[1,4]),"41 settings")
    rates41 = [(F41(2)**i+F41(2)**(-i)-2)/4 for i in range(5)]
    require(m41["rates"]==list(map(str,rates41)) and m41["fullRecovery"]==0, "41 unrecovered energy")
    def path41(start,targets):
        taps,gaps=[start],[]
        for target in targets:
            diff=target-taps[-1]
            gaps.append(abs(diff))
            taps.append(taps[-1]+(diff>0)-(diff<0))
        return taps,gaps
    def delta41(a,b):
        return str(sum(rates41[i] for i in a)-sum(rates41[i] for i in b)),sum(map(bool,a))-sum(map(bool,b))
    for label41,orders41 in zip(("A","B"),([0,0,4,4],[0,4,0,4])):
        h41=m41[label41]
        taps41,gaps41=path41(1,orders41)
        require(h41 == dict(targets=orders41,taps=taps41,distances=gaps41,moves=sum(map(bool,gaps41))),
                "41 initial paths")
    require(delta41(m41["A"]["distances"],m41["B"]["distances"])==
            (m41["history"]["delta"],m41["history"]["moves"])==("-135/64",-1),"41 unequal histories")
    for name41,load41,count41,sign41 in (("stay",4,3,("-49/32",-1)),("switch",0,2,("9/16",1))):
        case41=m41[name41]
        for side41 in ("A","B"):
            taps41,gaps41=path41(m41[side41]["taps"][-1],[load41]*count41)
            require(case41[side41]==gaps41 and case41["target"]==taps41[-1]==load41,"41 coalescence")
        require(delta41(case41["A"],case41["B"])==(case41["delta"],case41["moves"])==sign41,
                "41 future difference")
    # Reconcile the published deterministic rows. Bond counts are not energy.
    from fractions import Fraction as F42
    r42=read("catalog/cycle42.json")
    m42=r42["metrics"]
    require(r42["id"]==42 and m42["rows"]==[180,1170,480,6] and sum(m42["rows"])==1836, "42 row groups")
    require(m42["work"]==[59,3,73] and sum(m42["work"])==135 and m42["unchanged"]==45 and
            sum(m42["work"])+m42["unchanged"]==180 and m42["generators"]==360, "42 changed rates")
    require(m42["columns"]==["captureRate","ordinaryTime","readyTime","ordinaryBonds","readyBonds"],"42 columns")
    for actual42,target42 in zip(m42["fixed"],[[1,"6","14/3","12","56/3"],[6,"8/3","4/3","16/3","16/3"],[12,"7/3","1","14/3","4"]]):
        require(actual42==target42,"42 fixed cases")
        c42,t42,u42,b42,v42=map(F42,actual42)
        require(t42-u42==F42(4,3) and b42-v42=={1:F42(-20,3),6:0,12:F42(2,3)}[c42],"42 costs")
    require(len(m42["fixed"])==3 and m42["unbound"]==["173/72","223/36"]
            and F42(173,72)>F42(7,3) and F42(223,36)>F42(14,3),"42 adverse capture")
    require(m42["matched"]==16 and m42["retained"]==["16/3","8/3"] and
            m42["fading"]==["21845/65536","21845/131072"], "42 history budgets")
    require(all(m42["scope"][k] is False for k in ("measuredEnergy","device","stochastic","economicAdvantage")),
            "42 interpretation")
    # Single-rule observations and available program queries have different denominators.
    from fractions import Fraction as F43
    r43=read("catalog/cycle43.json")
    m43=r43["metrics"]
    require(r43["id"]==43 and len(r43["evidence"])==4, "43 sources")
    require(m43["primitive"]==[13,91,74,178,5376] and sum(m43["primitive"][:3])==m43["primitive"][3]
            and m43["evaluation"]==[44,2,9,0,3,16] and sum(m43["evaluation"])==m43["primitive"][2],
            "43 single rules")
    require(m43["program"]==[16,64,17,12,5,118,169,6640] and sum(m43["program"][3:5])==m43["program"][2],
            "43 programs and plans")
    require(m43["routes"]==[48,38,5,27] and sum(m43["routes"])==m43["program"][5]
            and sum(m43["routes"][:3])==91 and m43["refusals"]==[34,2],"43 query routes")
    a43=m43["available"]
    u43=m43["unavailable"]
    require(a43==[48,3,0,0,15,25] and sum(a43)==91 and u43==[15,1,11] and sum(u43)==m43["routes"][3]
            and m43["sequential"]==[63,3,0,0,16,36] and sum(m43["sequential"])==118
            and [a43[0]+u43[0],*a43[1:4],a43[4]+u43[1],a43[5]+u43[2]]==m43["sequential"],
            "43 original outcomes for queries without a plan")
    require(m43["routes"][:3]==[36+12,12+3+23,3+2] and a43==[36+12,3,0,0,12+3,23+2],
            "43 shortcut, fallback and input refusals")
    x43=F43(-1,2)
    require(x43==F43(2,-4) and 1/x43==-2 and 1/(1/x43)==x43
            and m43["holes"]==[["0"],["1/2","1/3"]] and F43(2,4)==F43(m43["holes"][1][0]),
            "43 reciprocal and excluded inputs")
    require(m43["minimum"]==str(-(2**127)) and F43(1,int(m43["minimum"])).denominator>2**127-1,
            "43 reciprocal denominator exceeds signed range")
    require(m43["scope"]["measuredSpeed"] is False and m43["scope"]["newPublicAPI"] is False
            and m43["scope"]["conventionalParity"] is True,"43 interpretation")
    # The dimensions are separate categories of exact checks, not independent samples.
    from fractions import Fraction as F44
    r44=read("catalog/cycle44.json")
    m44=r44["metrics"]
    require(r44["id"]==44 and len(r44["evidence"])==2, "44 internal sources")
    require(m44["dimensions"]==[5,48,10,48,2,12,8,1792] and
            m44["firstStageOnly"]==m44["dimensions"][5]==12, "44 comparable completed tasks")
    require(m44["moderate"]["time"]==["25/8","121/64","119/128"] and
            m44["moderate"]["flips"]==["23/3","503/48","193/24"], "44 moderate rows")
    require(m44["extreme"]["time"]==["1771/250","25069/23125","4961/200000"] and
            m44["extreme"]["flips"]==["6077/250","71672/625","2551/500"], "44 extreme rows")
    base44,one44,pair44=map(F44,m44["moderate"]["time"])
    normal44,single44,both44=map(F44,m44["moderate"]["flips"])
    require(base44-one44==F44(79,64) and single44-normal44==F44(45,16) and
            pair44<one44<base44 and both44-normal44==F44(3,8) and normal44<both44<single44, "44 moderate time gain and both adverse counts")
    # Each time counts attempts only. The bond counts include failed resets.
    base44,one44,pair44=map(F44,m44["extreme"]["time"])
    normal44,single44,both44=map(F44,m44["extreme"]["flips"])
    require(pair44<one44<base44 and both44<normal44<single44, "44 conditional improvement and single-ready penalty")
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


def explain22():
    """Read selected Cycle 22 results and check their arithmetic without running the original studies."""
    panels = read("catalog/cycle22.json")["metrics"]
    print("Cycle 22 · recorded comparisons · arithmetic only")
    print("Savings equal reference CPU minus candidate CPU. A negative value means extra cost.")
    for p in panels:
        cpu = p["cpu_ms"]
        print(f'{p["panel"]} · {p["requests"]:,} requests × {len(cpu)} methods × (3 timed + 1 audit + 1 memory)'
              f' = {p["repeated_answer_checks"]:,} repeated answer checks')
        print(f'  Positive templates verified {p["template"]["cross_version_positive"]} cross-version requests.'
              f' The guided solver verified {p["guided"]["cross_version_negative"]} cross-version counterexamples.')
        print("  Shape counts sum within-history distinct counts. Several requests can share a proof.")
        for key,method,ref in (
            ("guided_vs_direct","certificate-guided","direct"),
            ("guided_vs_unguided","certificate-guided","certificate-unguided"),
            ("always_vs_disabled","certificate-always","certificate-disabled"),
            ("template-only_vs_direct","template-only","direct"),
        ):
            c = p["comparisons"][key]
            lo,hi = c["interval95_ms"]
            print(f"  {method} vs {ref} · {cpu[method]:.3f} vs {cpu[ref]:.3f} ms · saving {c['saving_pct']:+g}%")
            print(f'    Mean per pair {c["mean_pair_saving_ms"]:+.4f} ms · recorded 95% interval [{lo:+.4f}, {hi:+.4f}]')
        e = p["recorded_example"]
        print(f'  Local proof · {e["expanded_rows"]} expanded rows + {e["frontier"]} endpoints out of {e["states"]}.'
              f' Direct verification also skipped the other {e["omitted"]} states.')
        g = p["physical"]
        print(f'  Separate simulation · activity changed in {g["changed_activity"]}/{g["pairs"]} comparisons'
              f' sharing {g["worlds"]} worlds. Packed memoization used {g["full_output_cpu_ms"]["packed-memo"]:.3f} ms.')
        for window in ("late","recurrent"):
            for key,c in g[window].items():
                lo,hi = c["interval95"]
                print(f'    {window} · {key} · {c["mean"]:+.3f} pp · recorded 95% interval [{lo:+.3f}, {hi:+.3f}]')
    print("Direct verification used the least CPU. The guided solver missed the registered 5% threshold.")
    print("Repeating the same deterministic drive after 16 blocks follows the original orbit at a later phase.")
    print("The eventual mean equals reset. Matched history failed the registered benefit tests.")
    print("Full reproduction requires unpublished records. No physical energy was measured.")


def explain23():
    """Inspect recorded arithmetic. The original experiment and independent grades remain private."""
    print("Cycle 23 · one recorded change")
    data=read("catalog/cycle23.json")["metrics"]
    e=data[0]["worked_example"]
    print(f'{e["rows"]} × {e["columns"]} = {e["direct_terms"]:,} dense multiplication terms per answer.')
    print(f'{e["rank"]} × ({e["rows"]} + {e["columns"]}) + 4 × {e["columns"]} = '
          f'{e["factor_terms"]+e["correction_terms"]:,} terms. The next version failed at row {e["rejection_row"]}.')
    for n,p in enumerate(data,1):
        c=p["cpu_ms"]
        print(f'Cohort {n} · {p["requests"]:,} requests × 12 methods × (3 timed + 1 audit) = '
              f'{p["repeated_answer_checks"]:,} repeated checks.')
        print(f'Complete CPU in ms · direct {c["direct"]:.3f}, conventional adaptive '
              f'{c["conventional-adaptive"]:.3f}, SOUL adaptive {c["adaptive"]:.3f} '
              f'({p["overhead_pct"]:.2f}% more than direct). All 12 pairs lost.')
        print(f'The two adaptive methods each used earlier factors for {p["overlay_answers"]} answers across versions.')
        print(f'Omitting recorded acquisition and observation within rotations leaves '
              f'{p["without_setup_overhead_pct"]:.2f}% extra CPU. This is a diagnostic calculation.')
    w=data[1]["movement"]["worked_example"]
    print(f'Separate world · {w["matched_moves"]} vs {w["shuffled_moves"]} movements. '
          '70 missing movements remove all positive credit for the apparent 10.889 percentage point gain.')
    print('The catalog verifies selected arithmetic. It cannot reproduce the private grades or their intervals.')


def explain24():
    """Explain checked aggregate arithmetic, separate from the original study."""
    data=read("catalog/cycle24.json")["metrics"]
    print("Cycle 24 · Both fixed routes acquire and verify. Only one uses the factors.")
    print("Two cohorts × 104,872 scheduled vectors × 15 methods × 4 passes = 12,584,640 repeated checks.")
    for i,p in enumerate(data,1):
        print(f'Cohort {i} · 12 independent pairs · three timed runs per method and a separate audit')
        for name,c in p['comparisons'].items():
            measure="cold" if name=="cold" else "ordinary"
            a,b=(p["costs"][c[k]][measure] for k in ("candidate","baseline"))
            delta=100*(a-b)/b
            print(f'  {name} · {a:.3f} versus {b:.3f} ms CPU · {abs(delta):.3f}% '+
                  ('more' if delta>0 else 'less')+f' · {c["wins"]}/12 pairs won')
    print('The primary adaptive comparison failed in both cohorts. The fixed contrast isolates use after acquisition.')
    print('A hint of 6 failed. A freshly checked 60 worked. Next version · 653 direct + 449 cached + 434 lifted = 1,536.')
    print('The separate movement simulation failed all eight conditions in each cohort.')


def explain25():
    """Arithmetic on selected recorded results. Does not simulate any trajectory."""
    from statistics import median
    study = read("catalog/cycle25.json")["metrics"]
    for g in study["rotor"]:
        v = g["example"]
        first,second = v["prefix_hops_inclusive"]
        print(g["cohort"], "· through packet", v["aligned_after"], first, "vs", second,
              "hops · shuffled minus matched", second-first, "· last 48", *v["late_hops"])
        for method, times in g["task_cpu_repeats_ms"].items():
            print(method, "· CPU median", median(times), "ms · mean", round(sum(times)/len(times),3), "ms")
    m = study["disclosed_matrix"]
    print(m["repeated_checks"], "repeated checks · disclosed histories only")
    costs = m["sums_of_version_medians_ms"]
    for k in ("hindsight", "free_acquisition"):
        print(k, "· diagnostic savings from version sums",
              *[f"{100*(1-a/b):.2f}%" for a,b in zip(costs[k],costs["ordinary"])])
    print("Recorded aggregates only. Both diagnostics stayed below 5%. No new solver was timed.")


def explain26():
    """Add measured categories without reconstructing hidden histories."""
    study = read("catalog/cycle26.json")["metrics"]
    ledger = study["example"]["final_96"]
    print("Cycle 26 · final 96 inputs · matched minus opposite")
    a = b = 0
    for name in ("update","exchange","readout"):
        a += ledger["history_a"][name]
        b += ledger["history_b"][name]
        print(f"Through {name} · {a:,} vs {b:,} modeled events · {a-b:+d}")
    print("Separate proof histories · CPU ms for target work then complete work")
    for n,history in enumerate(study["disclosed_proofs"]["histories"],1):
        for method in ("exact-cache","oracle-binding","actual-acquired"):
            print(n,method,*history["cpu_ms_target_then_total"][method])
    print("Recorded aggregates only. No prediction or timing run.")


def explain27():
    """Read the published aggregates without reconstructing hidden assignments."""
    study = read("catalog/cycle27.json")["metrics"]
    x = study["example"]
    print("Cycle 27 · assignment of 96 pairs · lower cost is better")
    print(f"Each old assignment at current prices {x['mapped_cost_each']:,} · new optimum {x['optimal_cost']:,}")
    print(f"Old connections alone can cover {x['retained_capacity']} pairs at most.")
    print(f"The optimum uses {x['matched_inside']} retained pairs and {x['outside_union']} others.")
    print("One target · CPU ms")
    for name,key in (("Conventional","ordinary_ms"),("One history with supplied mapping","supplied_single_ms"),
                     ("Two histories with actual mapping","actual_ms")):
        print(f"{name} · {x[key]:.3f}")
    print("Three targets per history · median CPU ms for targets then whole history including sources")
    for h in study["assignment"]["histories"]:
        costs = h["cpu_ms_target_then_total"]
        best = min(("scipy-JV","native-greedy","native-zero","ordinary-warm-oracle"),key=lambda k: costs[k][1])
        for method in (best,"forest-single-oracle","forest-actual"):
            batch,total = costs[method]
            print(f"{h['size']} · {method} · {batch:.3f} then {total:.3f}")
    print("Oracle rows get a free mapping. At size 192 the old mapped answer still solved the fast target.")
    print("Separate lookup example · final 204 outputs · modeled events")
    for name,events in study["material_example"]["events"].items():
        print(f"{name} · {events:,}")
    print("Recorded aggregates only. No solving or timing run.")


def explain28():
    """Inspect recorded signs and intervals without solving or timing any new polynomial."""
    m = read("catalog/cycle28.json")["metrics"]
    x = m["example"]
    print("Cycle 28 · exact signs after a polynomial edit")
    print("Degree 12 · two batches with 50 readings at 49 distinct positions")
    for s in x["steps"]:
        print(f'{s["id"]} · {s["certified"]} signs by group · {s["refreshed"]} refreshed · {s["roots"]} real roots')
        for points,signs,interval in zip(x["points"],s["signs"],s["returned_intervals"]):
            row = "   ".join(f'{p} ({v:+d})' for p,v in zip(points,signs))
            text = "(" + ", ".join(interval) + ")" if interval else "no sign change"
            print(f"  {row}   →   {text}")
    print("No sign change alone cannot rule out real roots. Exact fallback verified the empty result.")
    print("Median CPU ms for four current requests then complete history including sources")
    for h in m["isolation"]["histories"]:
        costs = h["cpu_ms_targets_then_whole"]
        for name in ("cold","envelope","warm","disabled"):
            current,total = costs[name]
            print(f'Degree {h["degree"]} · {name} · {current:.3f} then {total:.3f}')
    print("Separate signed-digit study · modeled work vs binary · positive means less work")
    for name,groups in m["arithmetic"]["work_saving_percent_vs_binary_mean_95_low_high_by_cohort"].items():
        print(name,"   ".join(f"{avg:+.3f}% [{lo:+.3f}, {hi:+.3f}]" for avg,lo,hi in groups))
    print("No condition met every learning criterion. No new study or timing run.")


def explain29():
    """Read recorded costs and differences. No timing or discovery run."""
    m = read("catalog/cycle29.json")["metrics"]
    print("Cycle 29 · fewer steps and more total CPU time")
    for p in m["arithmetic"]["profiles"]:
        times = p["whole_cpu_ms"]
        fixed = p["strongest_fixed"]
        print(p["profile"], "partial batch steps, ordinary and reuse", p["ordinary_nodes"][1], p["acquired_nodes"][1])
        print(f'Whole history CPU · {fixed} {times[fixed]:.3f} ms · reuse {times["acquired-DAG"]:.3f} ms')
    print("Separate local study · higher panel, world 1, final four requests of future A")
    for name,c in m["composition"]["cohorts"].items():
        w = c["example"]["late_work"]
        print(f'{name} · swapped minus matching {w["crossed"]-w["matched"]:+,} modeled units · direct {w["direct"]:,}')
        for panel,v in c["panels"].items():
            print(f'{panel} · {v["passed_gates"]} of 17 checks passed · qualified {v["qualified"]}')
    print("No new observations or timings. The software and modeled costs use different units.")


def explain30():
    """Compare two saved examples. No new calculations are timed."""
    m = read("catalog/cycle30.json")["metrics"]
    print("Cycle 30 · when is a shortcut worth keeping?")
    print("Two different worlds in the first group · modeled work, including upkeep")
    for label, panel in (("Stable","stable"),("Frequent edits","churn")):
        work = m["examples"][panel]["lifetime"]
        diff = work["direct"] - work["candidate"]
        print(f'{label} · direct {work["direct"]:,} · shortcuts {work["candidate"]:,} · saved {diff:+,}')
        print(f'  Global {work["global"]:,} · tree {work["tree"]:,} · frozen {work["frozen"]:,} · reset {work["reset"]:,}')
        for stage in ("early", "late"):
            values = m["examples"][panel][stage]
            print(" ", stage, "· matching, swapped and shuffled", *values)
    for label, group in m["cohorts"].items():
        print(label, "· complete work saved against direct calculation, mean and 95% interval")
        for panel in ("stable", "churn"):
            terms = group[panel]
            mean, low, high = terms["lifetime"]["direct"]
            print(f'  {panel} · {mean:+.3f}% [{low:.3f}, {high:.3f}] · {terms["passed"]} of 12 conditions met')
        times = group["task_cpu_ms"]
        print(f'  Separate task CPU · shortcuts {times["candidate"]:.3f} ms · tree {times["tree"]:.3f} ms')
    print("An early advantage from matching history disappeared in the late requests.")
    print("These are internal recorded results. The software test did not measure energy.")


def explain31():
    """Explain the historical comparison of two simulated groups."""
    m = read("catalog/cycle31.json")["metrics"]
    print("Cycle 31 · can a changing material predict what comes next?")
    print("Eight grains per port · correct predictions in the last 32 steps of both branches")
    for group, c in m["cohorts"].items():
        counts = c["B8"]["late_hits"]
        print(group, "·", counts["out_of"], "answers")
        for name, value in counts.items():
            if name != "out_of":
                print(" ", name, value, f'{100 * value / counts["out_of"]:.2f}%')
    print("A matching past helped against the other history. Exchange did not reliably beat separate reservoirs.")
    plans = m["intrinsic"]["q6"]["native_ms"]
    print("Separate planning CPU in ms · earlier, revised and current inputs only")
    print(*(f"{plans[k]:.3f}" for k in ("source-bucket-double-build","source-bucket-count-once","native-current-basis")))
    print("These checks reuse recorded counts. No new physical or numerical experiment ran.")


def explain32():
    """Read the recorded comparisons without running or timing any study."""
    m = read("catalog/cycle32.json")["metrics"]
    print("Cycle 32 · can fewer steps take more time?")
    print("Selective reuse versus freezing after the first two requests · report medians")
    for i, group in enumerate(("primary", "replication")):
        g = m["cohorts"][group]
        for steps, fixed, time, baseline in m["report_only"]["smaller_than_fixed_examples"][i]:
            print(f"{group} · {steps:,} vs {fixed:,} steps · CPU {time:.3f} vs {baseline:.3f} ms")
        print(f'{m["report_only"]["also_faster"][i]} of {g["smaller_request_positions"]} shorter requests also used less CPU')
        times = g["complete_cpu_ms"]
        best = g["best"]
        lo, hi = g["paired_saving_interval_pct"]
        print(f'Whole histories · selective {times["source-selective"]:.3f} ms · {best} {times[best]:.3f} ms')
        print(f'Higher cost {g["cost_increase_pct"]:.3f}% · paired 95% savings interval [{lo:.3f}%, {hi:.3f}%] · passed {g["gate"]}')
    print("Equivalent conventional choices in all 32 histories. No new timings or external reproduction.")


def explain33():
    """Read recorded plan-management costs and identify the separate model expectations."""
    m = read("catalog/cycle33.json")["metrics"]
    print("Cycle 33 · how much does it cost to remember a calculation?")
    print("Historical workload · 7,260 plan checks including repeats · no fresh numerical execution")
    for key in ("primary","replication"):
        g = m["cohorts"][key]
        cpu, best, p = g["cpu_ms"], g["best"], g["projection"]
        print(f'{key} · CPU in ms · capped {cpu["full-capped"]:.3f} · compact {cpu["implicit-lazy"]:.3f} · same rules {cpu["conventional-same"]:.3f} · current only {cpu[best]:.3f}')
        print(f'Projected saving · {p["opportunity_ms"]:.3f} − {p["extra_metadata_ms"]:.3f} − {p["source_surcharge_ms"]:.3f} = {p["net_ms"]:.3f} ms out of {p["old_complete_cpu_ms"]:.3f} ms')
        print(f'{p["savings_pct"]:.3f}% · both costs waived {p["free_overhead_pct"]:.2f}% · below the required {m["projected_gate_pct"]}%')
    print("Only elapsed times were reconstructed. CPU times and decisions were unchanged.")
    print("Cycle 32 supplement · calculated 256-step expectations, reactive minus direct")
    for size, panel in m["memory32"]["finite"].items():
        print(f'{size} · fixed {panel["0"]["256"]["difference_pp"]:+.3f} points · switching {panel["1/32"]["256"]["difference_pp"]:+.3f} points')
    print("No fresh random groups ran. The earlier numerical study stands.")


def explain34():
    """Separate measured planning time, modeled arithmetic and a two-input memory model."""
    m = read("catalog/cycle34.json")["metrics"]
    cpu, work = m["cpu_ms"], m["modeled_scalar_work"]
    print("Cycle 34 · can two old plans make a better one?")
    for item in m['targets']:
        if item['history']=='h04' and item['id']=='t1':
            print(f'Two earlier traces · {item["ordinary_portfolio_work"]:,} → {item["candidate_work"]:,} modeled operations. Dense optimum {item["global_optimum"]:,}.')
    print("22 feasible targets · fewer operations once, equal 15 times, more six times. Two required refusals.")
    for key in (m["candidate"],"portfolio","conventional-same","weighted-minfill","exact-dp"):
        print(f'{key} · {cpu[key]:.3f} ms planning CPU · {work[key]:,} modeled operations')
    print("All 11 methods excluded by the original coverage check. Charging refusals separately still missed 5%.")
    b = m["sharing"]
    print("Separate mathematical model · balanced requests, common signal, switch probability 1/32")
    for r in b["examples"]:
        print(f'{r["n"]} steps · accuracy {r["accuracy"]:.3%} vs {r["direct"]:.3%} · relative correct per unit work {r["relative_efficiency"]:.6f}')
    print("No win through 256 steps under those conditions. No prospective cohorts.")


def explain35():
    """Read six historical times on one synthetic input and a separate compatibility record."""
    m = read("catalog/cycle35.json")["metrics"]
    print("Cycle 35 · can two answers share one calculation?")
    print("One synthetic follow-up · split then fused columns in ms")
    for i, row in enumerate(m['timing']['cold_pairs'], 1):
        print(f"Pair {i} · {row['turn_ms'][0]} → {row['turn_ms'][1]} · queries {row['query_ms'][0]} → {row['query_ms'][1]} · order {' then '.join(row['order'])}")
    for key, row in m['timing']['route_medians'].items():
        print(f"{key} · {row['split_ms']} → {row['fused_ms']} · {row['saved_ms']} ms · {row['lower_pct']}%")
    print("Elapsed time only. The initial search and document export were outside the timer.")
    print("Later integration · one earlier document resumed without a new query or write.")


def explain36():
    """Read six recorded pairs. All times refer to specific, authored tests."""
    m=read("catalog/cycle36.json")["metrics"]
    print("Cycle 36 · can one count replace many searches?")
    print("Queries per request · 2 profiles plus 32 or 9 candidate queries · 34 → 11")
    for name,d in m["medians"].items():
        print(name, "· earlier then grouped columns in ms")
        for i,trial in enumerate(d["trials"],1):
            a,b=trial["wallMs"]
            print(f"Pair {i} · {a:.3f} → {b:.3f} · {trial['firstMethod']} ran first")
        a,b=d["wallMs"]
        print(f"Median · {a:.3f} → {b:.3f} ms · {d['wallReductionPct']}% lower")
        print(f"Peak memory · {d['peakIncreasePct']}% higher · first internal result +{d['firstDelayMs']} ms")
    print("12 requests · 1536 repeated positions · two synthetic inputs · no learned state")
    print("Separate assignment model · 13 retained, 25 reset, 2.5 shortest expected handoffs")


def explain37():
    m=read("catalog/cycle37.json")["metrics"]
    print("Cycle 37 · can one query check 128 possible links?")
    print("Two source checks plus nine or one candidate query · 11 → 3. Four input rows in two batches.")
    for name,d in m["medians"].items():
        print(name, "· grouped then streamed in milliseconds")
        for i,trial in enumerate(d["trials"],1):
            a,b=trial["wallMs"]
            print(f"Pair {i} · {a:.3f} → {b:.3f} · {trial['firstMethod']} ran first")
        a,b=d["wallMs"]
        print(f"Median · {a:.3f} → {b:.3f} ms · {d['wallReductionPct']:.3f}% lower")
        print(f"Middle paired reduction · {d['pairedMedianPct']:.3f}% · peak worker memory {d['peakReductionPct']:.3f}% lower")
    print("12 requests · 1536 repeated positions · 864 complete matches · conventional processing")
    print("Separate report · equal totals of 15, absolute differences sum to 10")
    print("Separate composition · conditional",m["composition"]["answer"],"then contradicted")
    print("Separate transport model · supplied change boundary wins all four switched comparisons")


def explain38():
    m = read("catalog/cycle38.json")["metrics"]
    print("Cycle 38 · can a learned rule become a tool for another task?")
    print("Eight laws inferred from four observations each. The host supplied the allowed combinations.")
    for task, steps, degree, observed in zip("PRT", m["steps"], m["degrees"], m["observations"]):
        print(f"{task} · {' → '.join(steps)} · degree {degree} · {observed} observations")
    for task, total in zip("RT", m["held"]):
        print(f"{task} · {len(m['heldResults'][task])}/{total} held query positions match ordinary exact composition")
    print("The first T observation already separated six candidates. Four duplicate positions agreed without a unique selection.")
    c = m["conflict"]
    print(f"At input {c['input']} the copy returns {c['copy']}. The later observation {c['later']} leaves {c['remaining']} candidates.")
    print("The copy still runs. Its applicability needs review.")
    print(f"Native and WebAssembly · {m['records']} records and {m['words']} words each · internal comparison")
    print(f"{m['nativeTests']} native tests · {m['workflowMs']} ms across {m['guardedSteps']} steps including builds. No speed advantage established.")
    a = m["material"]
    print(f"Separate ideal model · uniform {a['uniform']}, matched {a['matched']}, swapped {a['swapped']} in normalized time.")
    print(f"Matching must exceed {a['threshold']} probability before adaptation costs. Ideal gating also reaches {a['gated']}.")
    print(f"Shared stop · loss difference {a['uniformLoss']-a['matchedLoss']}/{a['denominator']} from overshoot. No device measurement.")


def explain39():
    m = read("catalog/cycle39.json")["metrics"]
    print("Cycle 39 · when does it pay to do a shared step only once?")
    print("At 2/3, eight doublings yield 512/3. Five positions agree without identifying a unique program.")
    print(f"Doubling · {m['doubling'][0]} → {m['doubling'][1]} law evaluations. Distinct shifts · {m['shifts'][0]} → {m['shifts'][1]}.")
    print(f"{m['visits']} successful active visits · {m['steps'][0]} direct steps and {m['steps'][1]} shared steps. These counts are separate from timing.")
    print(f"Native and WebAssembly · {m['records']} records and {m['words']} words each · {m['nativeTests']} native tests · internal comparison")
    print(f"Recorded native wall time · {m['groups']} groups of {m['perGroup']} operations · {m['searches']} searches and {m['compiles']} compile-only calls.")
    print("Times in microseconds per search. Compilation alone is per plan. Paired savings are negative when slower.")
    for case in m["cases"]:
        direct, each, ready, build, paid = case["us"]
        print(f"{case['key']} · direct {direct:.4f}, compile each {each:.4f}, plan ready {ready:.4f}, compile alone {build:.4f}, paid across {m['perGroup']} searches {paid:.4f}")
        for label in ("cold", "warm"):
            mid, low, high = case[label]
            print(f"  {label} · {mid:+.3f}% paired median savings ({low:+.3f}% to {high:+.3f}%)")
        decision = "first search" if case["breakEven"] == 1 else "no positive break-even"
        print(f"  Paid plan · {decision} in all {m['repeats']} paired repeats")
    print("Common program acquisition excluded. A ready plan still lost in three workloads. Direct search remains the default.")
    print("Affine composition and repeated-input caching were not timed. No claim of faster learning or deployment.")
def explain40():
    m = read("catalog/cycle40.json")["metrics"]
    proof, saved = m["first"], m["saved"]
    print("Cycle 40 · can two different rules give the same answer every time?")
    print("P uses A → A → A. Q uses U → V → A. A(x) = x² + 1, U(x) = 2x² + 3 and V(x) = (x² − 2x + 5)/4.")
    print("At 0 both give 5. The first five accepted observations contain only two distinct inputs.")
    print(f"First proof · {proof['accepted']} accepted, {proof['lower']} guaranteed distinct, {proof['distinct']} independently counted. The degree bound is {m['baseDegree']}.")
    print(f"A common square first and A last give degree {m['derivedDegree']}. The proof still starts from degree {m['baseDegree']}.")
    print(f"At {m['conflict']['x']} the target contradicted both. Surviving positions · {m['conflict']['survivors']}.")
    print(f"Saved programs at {saved['x']} · P = {saved['left']} and Q = {saved['right']}.")
    print("At the signed integer limits, doubling before halving overflows while returning the input succeeds.")
    print(f"Conservative counting · {m['saturation']['lower']} occupied slots for {m['saturation']['distinct']} distinct inputs.")
    print(f"Native and WebAssembly · {m['records']} records and {m['words']} words each. {m['snapshots']} snapshots, {m['refused']} refusals, {m['nativeTests']} native tests.")
    print(f"The {m['receipts']} certificate records include repeated, reversed and derived cases. The checker was independent within the project.")
    print("The grammar, arithmetic, counter and root theorem were supplied. Ordinary substitution proves V(U(x)) = A(A(x)) directly.")
    print("Separate earlier shift workload · 396 rule evaluations versus at most 76 with ordinary symbolic grouping, by calculation. Grouping costs excluded.")
    print("No timing or deployment advantage established. A separate passive-motion analysis ran no experiment.")
def explain41():
    m = read("catalog/cycle41.json")["metrics"]
    print("Cycle 41 · can yesterday’s setting save energy today?")
    print("Analytical example only. No device or simulation ran.")
    print("Every turn delivers E. The pilot sends E/4. The same setting delivers the balance before any move.")
    for label in ("A", "B"):
        case = m[label]
        print(f"{label} · loads {case['targets']} · settings {case['taps']} · distances {case['distances']} · {case['moves']} moves")
    print("Extra unrecovered energy at distances 0 through 4, in units of (1−χ)E · " + ", ".join(m["rates"]))
    print("Differences are A minus B. Negative means A costs less. Count moves separately.")
    print(f"First four deliveries · {m['history']['delta']} times (1−χ)E · moves {m['history']['moves']:+d}")
    for name in ("stay", "switch"):
        case = m[name]
        print(f"Future load {case['target']} · {len(case['A'])} deliveries · {case['delta']} times (1−χ)E · moves {case['moves']:+d}")
    print("The futures are alternatives. Neither includes the cost of reaching the starting settings.")
    print(f"Full recovery · χ = 1 · reflection energy difference {m['fullRecovery']}. Peak power, movement and delay can still differ.")
    print("An ordinary controller can match the same steps with the same signed measurement. No overall advantage established.")
def explain42():
    m = read("catalog/cycle42.json")["metrics"]
    print("Cycle 42 · can a faster reaction change more bonds?")
    print("Exact model expectations only. No physical experiment or random simulation.")
    print(f"{sum(m['rows'])} analytical rows · {m['rows'][0]} rate pairs, {m['rows'][1]} history and retention, {m['rows'][2]} lifetime, {m['rows'][3]} hypothetical binding cases.")
    fewer, equal, more = m["work"]
    print(f"All {sum(m['work'])} increased-rate pairs shortened the wait. Bond changes · {fewer} fewer, {equal} tied, {more} more. Another {m['unchanged']} pairs kept the rate unchanged.")
    print("No scaffold → ready scaffold. Both required bonds must be present and the product captured.")
    for rate, t0, t1, b0, b1 in m["fixed"]:
        print(f"Capture rate {rate} per second · expected seconds {t0} → {t1} · expected bond changes {b0} → {b1}")
    print("The ready route saves 4/3 modeled seconds at all three rates. At rate 1 it adds 20/3 bond changes. At 6 the counts tie. At 12 it saves 2/3.")
    print(f"Separate hypothetical release before capture at 12 · {m['unbound'][0]} seconds and {m['unbound'][1]} changes. Both exceed 7/3 seconds and 14/3 changes.")
    print(f"{m['matched']} matching tasks · gross time saving {m['retained'][0]} seconds with full retention or {m['fading'][0]} seconds with half survival per interval.")
    print("Bond counts do not measure energy. An ordinary preparation in the same state matches this model. No net advantage established.")
def explain43():
    m = read("catalog/cycle43.json")["metrics"]
    print("Cycle 43 · when does a shortcut change the answer?")
    print("Take the reciprocal twice. At −1/2 the intermediate value is −2. The final value is −1/2.")
    print("At zero the first step is undefined. At −2¹²⁷ the reciprocal would need denominator 2¹²⁷, outside the signed range.")
    print("The same final formula can have different excluded inputs. Check 1/2 and 1/3 in the second identity.")
    print(f"Single rules · {m['primitive'][1]} observation attempts, {m['primitive'][2]} evaluation attempts, {m['evaluation'][0]} values.")
    print(f"Programs · {m['program'][3]} plans for {m['program'][2]} programs. {m['program'][5]} queries in all.")
    shortcut, fallback, invalid, unavailable = m["routes"]
    print(f"{shortcut} certified, {fallback} fallback, {invalid} rejected on input. All {sum(m['available'])} matched the original steps, including errors.")
    print(f"{unavailable} had no plan. The original steps gave 15 values, one pole and 11 overflows.")
    print("Conventional methods given the same information matched. No speed measurement. No change to the public API.")
def explain44():
    m=read("catalog/cycle44.json")["metrics"]
    print("Cycle 44 · can an early advantage survive the next task?")
    print("Conditional model only. Each baseline starts with no ready catalyst. Compare one collected product in every case.")
    print("The interruption rate, capture rate and ready factor are 1/s, 12/s and 4 for moderate, then 10/s, 1000/s and 100 for extreme.")
    print("Time counts attempts only. Bond changes include resets after failed attempts. Reset time is excluded.")
    print(f"Moderate, baseline → one → two ready · {' → '.join(m['moderate']['time'])} modeled seconds.")
    print(f"Moderate, baseline → one → two ready · {' → '.join(m['moderate']['flips'])} bond changes.")
    print("One ready saved 79/64 of a second but added 45/16 changes. Two ready still exceeded the baseline count by 3/8.")
    print(f"Extreme, baseline → one → two ready · {' → '.join(m['extreme']['time'])} modeled seconds.")
    print(f"Extreme, baseline → one → two ready · {' → '.join(m['extreme']['flips'])} bond changes.")
    print("One ready reduced time spent in attempts, yet required many more bond changes including resets.")
    print(f"Both measures fell with two ready in this case. All {m['firstStageOnly']} lifetime gaps came from the first stage.")
    print("An ordinary graph in the same state matched. No physical trial, energy measurement or full preparation cost.")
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
    parser.add_argument("--explain-22", action="store_true", help="show Cycle 22 arithmetic and interpreted checks")
    parser.add_argument("--explain-23", action="store_true", help="show Cycle 23 arithmetic and interpreted checks")
    parser.add_argument("--explain-24", action="store_true", help="compare matched reuse, adaptive selection and cold costs for Cycle 24")
    parser.add_argument("--explain-25", action="store_true", help="compare early and late routing, CPU repeats and disclosed matrix costs for Cycle 25")
    parser.add_argument("--explain-26", action="store_true", help="add update, exchange and readout costs and compare proof timings for Cycle 26")
    parser.add_argument("--explain-27", action="store_true", help="compare assignment costs, retained edges and separate memory outcomes for Cycle 27")
    parser.add_argument("--explain-28", action="store_true", help="inspect bracket changes, complete CPU costs and signed-digit controls for Cycle 28")
    parser.add_argument("--explain-29", action="store_true", help="compare operation counts, measured CPU time and the separate composition study for Cycle 29")
    parser.add_argument("--explain-30", action="store_true", help="compare two recorded change rates with direct and adaptive methods for Cycle 30")
    parser.add_argument("--explain-31", action="store_true", help="inspect physical controls and separate planning times for Cycle 31")
    parser.add_argument("--explain-32", action="store_true", help="compare two recorded plans and their measured execution costs for Cycle 32")
    parser.add_argument("--explain-33", action="store_true", help="compare planning costs and the projected benefit of reuse for Cycle 33")
    parser.add_argument("--explain-34", action="store_true", help="compare three recorded choices and inspect all 22 feasible targets for Cycle 34")
    parser.add_argument("--explain-35", action="store_true", help="inspect three paired follow-ups on one synthetic request for Cycle 35")
    parser.add_argument("--explain-36", action="store_true", help="inspect execution times and peak memory on two synthetic inputs for Cycle 36")
    parser.add_argument("--explain-37", action="store_true", help="inspect recorded grouped and streamed queries for Cycle 37")
    parser.add_argument("--explain-38", action="store_true", help="follow three recorded selections and inspect a contradiction for Cycle 38")
    parser.add_argument("--explain-39", action="store_true", help="compare the cost of doing a repeated step once across four workloads for Cycle 39")
    parser.add_argument("--explain-40", action="store_true", help="follow two programs from repeated inputs to a proof and then a failed prediction for Cycle 40")
    parser.add_argument("--explain-41", action="store_true", help="compare the cost of two settings when the load stays the same or changes for Cycle 41")
    parser.add_argument("--explain-42", action="store_true", help="compare the time to capture a product and the work required in an exact model for Cycle 42")
    parser.add_argument("--explain-43", action="store_true", help="check when two reciprocals can safely be replaced by the original input for Cycle 43")
    parser.add_argument("--explain-44", action="store_true", help="check how much of a modeled advantage survives after both starting states complete the first task for Cycle 44")
    args = parser.parse_args()
    catalog()
    if args.explain_19:
        explain19()
    if args.explain_20:
        explain20()
    if args.explain_21:
        explain21()
    if args.explain_22:
        explain22()
    if args.explain_23:
        explain23()
    if args.explain_24:
        explain24()
    if args.explain_25:
        explain25()
    if args.explain_26:
        explain26()
    if args.explain_27:
        explain27()
    if args.explain_28:
        explain28()
    if args.explain_29:
        explain29()
    if args.explain_30:
        explain30()
    if args.explain_31:
        explain31()
    if args.explain_32:
        explain32()
    if args.explain_33:
        explain33()
    if args.explain_34:
        explain34()
    if args.explain_35:
        explain35()
    if args.explain_36:
        explain36()
    if args.explain_37:
        explain37()
    if args.explain_38:
        explain38()
    if args.explain_39:
        explain39()
    if args.explain_40:
        explain40()
    if args.explain_41:
        explain41()
    if args.explain_42:
        explain42()
    if args.explain_43:
        explain43()
    if args.explain_44:
        explain44()
    if args.regrade:
        regrade()

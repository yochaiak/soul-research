#!/usr/bin/env python3
"""Learn a bounded check-selection rule and verify the new exact replays."""

import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "soul-weak-continuation-index"
RECEIVER = HERE.parent / "soul-fragment-closure-replay"
FROZEN_PANELS = HERE / "held-panels.json"
FROZEN_INPUTS = json.loads((PREVIOUS / "receipt.json").read_text())


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


base = module(RECEIVER / "run.py", "fragment_receiver")
index = module(PREVIOUS / "run.py", "continuation_index")
index.base = base


def changing(path):
    pool = index.xorshift(8287891914304701319)
    walk = index.xorshift(17379786773394572351)
    vocabularies = [[tuple(index.pulse(next(pool)) for _ in range(4))
                     for _ in range(8)] for _ in range(8)]
    with path.open("w") as out:
        for epoch, vocabulary in enumerate(vocabularies):
            following = vocabularies[(epoch + 1) % len(vocabularies)]
            for _ in range(48):
                first = tuple(index.pulse(next(walk)) for _ in range(4))
                second = vocabulary[next(walk) & 7]
                third = tuple(index.pulse(next(walk)) for _ in range(4))
                fourth = following[next(walk) & 7]
                for command in first + second + third + fourth:
                    print(command, file=out)


def make_panels(root, propose):
    base.command(root, propose, 6136163961126548889, 16669327773134120131, 384,
                 "commands", output=root / "fresh-recurring53.txt")
    index.changing(root / "fresh-changing53.txt")
    base.command(root, propose, 12931702740260732717, 5438457341902665219, 384,
                 "commands", output=root / "held-recurring55.txt")
    changing(root / "held-changing55.txt")
    training = tuple(FROZEN_INPUTS["panels"])
    held = ("held-recurring55.txt", "held-changing55.txt")
    manifest = {name: base.digest(root / name) for name in training + held}
    assert {name: manifest[name] for name in training} == {
        name: record["sha256"] for name, record in FROZEN_INPUTS["panels"].items()
    }
    return training + held, {name: manifest[name] for name in held}


def prepare(out, pinned):
    index.prepare(out, pinned)
    module_path = out / "index_pilot.rs"
    old = module_path.read_text()
    start = old.index("fn bounded_dispatch(")
    end = old.index("#[derive(Default)]\nstruct AuditCounts", start)
    frozen = old[start:end]
    if_block = """    if candidates.count_ones() >= 2 {"""
    assert frozen.count(if_block) == 1
    eligibility = "    work.eligible_width = candidates.count_ones() as usize;\n"
    own = frozen.replace("fn bounded_dispatch(", "fn gated_dispatch(", 1)
    own = own.replace("work: &mut IndexWork)", "work: &mut IndexWork, policy: &[bool; 49])", 1)
    assert old.count("    entry_checks: usize,") == 1
    old = old.replace("    entry_checks: usize,", "    entry_checks: usize,\n    eligible_width: usize,")
    measured = frozen.replace(if_block, eligibility + if_block)
    own = own.replace(if_block, eligibility +
                      "    if work.eligible_width >= 2 && policy[work.eligible_width] {")
    module_path.write_text(old.replace(frozen, measured + own) + "\nmod gate_pilot;\n")
    shutil.copyfile(HERE / "gate_pilot.rs", out / "gate_pilot.rs")


def validate_panel_words(root, panels, prior):
    for name in panels:
        words = base.channel_words(root / name, csv=False)
        distinct = set(words)
        assert len(words) == len(distinct) == 384, name
        assert not (distinct & prior), f"channel seen previously: {name}"
        prior.update(distinct)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research_archive", type=Path)
    parser.add_argument("native_archive", type=Path)
    parser.add_argument("--freeze", action="store_true", help="print held input hashes without training or scoring")
    args = parser.parse_args()
    for name, expected in index.RECEIVER_DIGESTS.items():
        assert base.digest(RECEIVER / name) == expected, f"receiver changed: {name}"
    with tempfile.TemporaryDirectory(prefix="soul-weak-gate-55-") as directory:
        root = Path(directory)
        studies, native = base.verified_extract(root, args.research_archive.resolve(), args.native_archive.resolve())
        native_lib = root / "libsoul_runtime.rlib"
        propose = root / "propose"
        external = ("--extern", f"soul_runtime={native_lib}")
        base.compile_rust(root, "--crate-type", "rlib", "--crate-name", "soul_runtime",
                          native / "src/lib.rs", "-o", native_lib)
        base.compile_rust(root, *external, studies / "soul-fragment-closure/propose.rs", "-o", propose)
        panels, held = make_panels(root, propose)
        if args.freeze:
            print(json.dumps(held, indent=2))
            return
        assert held == json.loads(FROZEN_PANELS.read_text()), "held inputs differ from the pre-score freeze"
        trace = root / "trace"
        base.compile_rust(root, *external, studies / "soul-full-weak/trace.rs", "-o", trace)
        staged = [base.freeze_acquisition(root, studies, trace, propose, trial) for trial in base.TRIALS]
        prior = index.read_prior(root, staged, propose)
        prior_count = len(prior)
        validate_panel_words(root, panels, prior)
        acquisitions = []
        for (out, _, pinned), expected in zip(staged, FROZEN_INPUTS["bothAcquisitions"], strict=True):
            assert pinned["programs.rs"] == expected["recipesDigest"]
            prepare(out, pinned)
            for panel in panels:
                shutil.copyfile(root / panel, out / panel)
            executable = out / "receiver"
            base.compile_rust(out, "closure.rs", "-o", executable, "--test", *external)
            raw = base.command(out, executable, "--nocapture", "--exact", "receiver::index_pilot::gate_pilot::study")
            sections = [json.loads(line.removeprefix("GATE ")) for line in raw.splitlines() if line.startswith("GATE ")]
            assert [group["stage"] for group in sections] == ["train", "held", "held"]
            acquisitions.append({"recipeDigest": pinned["programs.rs"], "results": sections})
        print(json.dumps({
            "protocolSha256": base.digest(HERE / "PROTOCOL.md"),
            "nativeSourceSha256": base.NATIVE_SHA,
            "researchSourceSha256": base.RESEARCH_SHA,
            "distinctPriorWords": prior_count,
            "heldPanels": held,
            "certificateWork": FROZEN_INPUTS["countsOrder"],
            "extraExactClassSourceOperations": FROZEN_INPUTS["completedContinuationClassificationSourceOperations"],
            "retainedStaticIndex": FROZEN_INPUTS["indexBuildPerAcquisition"],
            "acquisitions": acquisitions,
        }, indent=2))


if __name__ == "__main__":
    main()

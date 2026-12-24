"""Build frozen #47 recipes and grade one exact continuation index."""

import argparse
from hashlib import file_digest
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RECEIVER_DIGESTS = {
    "run.py": "4e4acc23ed9678e47e42c042ad495d8f8896066fb724bc7b8a200de4a5e775fc",
    "freeze.py": "23b7569ef1808b2499410599524b3b9c797a471e198a63ff53086fe869b9cae9",
    "receiver.rs": "ef5a5f3946a9cd54c28c5cdb0a272acec79f9726ca299c5b12ea97e52b7b3f20",
}
# GitHub's present archive of the #46 files. The receiver names the digest of an earlier one.
RESEARCH_SHA = "c5b323c1d8a3f3bf9ea69e3b78a13ab746679b281e8eaf9e50c0279da527901d"

MASK = (1 << 64) - 1


def xorshift(state):
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pulse(state):
    index = state & 31
    return index - (16 if index < 16 else 15)


def changing(path):
    pool = xorshift(193645251822301489)
    walk = xorshift(94428839833243317)
    vocabularies = tuple(tuple(tuple(pulse(next(pool)) for _ in range(4)) for _ in range(8)) for _ in range(8))
    with path.open("w") as file:
        for j, vocabulary in enumerate(vocabularies):
            following = vocabularies[(j + 1) % len(vocabularies)]
            for _ in range(48):
                first = tuple(pulse(next(walk)) for _ in range(4))
                repeated = vocabulary[next(walk) & 7]
                third = tuple(pulse(next(walk)) for _ in range(4))
                mixed = following[next(walk) & 7]
                for command in (*first, *repeated, *third, *mixed):
                    print(command, file=file)


def read_prior(root, staged, propose):
    prior = set()
    for (out, _, _), (_, _, historic, second, _) in zip(staged, base.TRIALS, strict=True):
        base.command(out, propose, *historic, 512, "commands", output=out / "historic.txt")
        base.command(out, propose, *second, 256, "commands", output=out / "historic-second.txt")
        for name in ("discovery.csv", "exposure.csv", "pilot-commands.txt", "historic.txt", "historic-second.txt"):
            prior.update(base.channel_words(out / name, csv=name.endswith(".csv")))
    base.uniform(root / "prior-uniform.txt")
    base.command(root, propose, 12997099949093629531, 5220630406811126521, 384, "commands", output=root / "prior-recurring.txt")
    for name in ("prior-uniform.txt", "prior-recurring.txt"):
        prior.update(base.channel_words(root / name, csv=False))
    return prior


def prepare(out, frozen):
    assert all(base.digest(out / name) == value for name, value in frozen.items())
    with (out / "receiver.rs").open("a") as file:
        file.write("""
thread_local! {
    static INTERVAL_ATTEMPTS: Cell<usize> = const { Cell::new(0) };
    static INTEGRAL_ATTEMPTS: Cell<usize> = const { Cell::new(0) };
    static INTERVAL_MULTIPLICATIONS: Cell<usize> = const { Cell::new(0) };
    static INTERVAL_ADDITIONS: Cell<usize> = const { Cell::new(0) };
    static REGION_TESTS: Cell<usize> = const { Cell::new(0) };
}

pub(super) fn count_interval(mults: usize, adds: usize) {
    INTERVAL_ATTEMPTS.set(INTERVAL_ATTEMPTS.get() + 1);
    INTERVAL_MULTIPLICATIONS.set(INTERVAL_MULTIPLICATIONS.get() + mults);
    INTERVAL_ADDITIONS.set(INTERVAL_ADDITIONS.get() + adds);
}

pub(super) fn count_integral() {
    INTEGRAL_ATTEMPTS.set(INTEGRAL_ATTEMPTS.get() + 1);
}

pub(super) fn count_region() {
    REGION_TESTS.set(REGION_TESTS.get() + 1);
}

#[path = "index_pilot.rs"]
mod index_pilot;
""")
    shutil.copyfile(HERE / "index_pilot.rs", out / "index_pilot.rs")
    programs = out / "programs.rs"
    lines = []
    for line in programs.read_text().splitlines(keepends=True):
        if line.startswith("    if !("):
            expression = line.split(".contains(&(", 1)[1]
            lines.append("    #[cfg(test)]\n" +
                         f"    receiver::count_interval({expression.count('*')}, {expression.count(' + ')});\n")
        elif line.startswith("    if ") and " & " in line:
            lines.append("    #[cfg(test)]\n    receiver::count_integral();\n")
        lines.append(line)
    programs.write_text("".join(lines))
    closure = out / "closure.rs"
    body = closure.read_text()
    for name in ("x", "y"):
        search = f"|&cut| i128::from(cut) <= {name}"
        assert body.count(search) == 1
        body = body.replace(search,
            f"|&cut| {{ #[cfg(test)] receiver::count_region(); i128::from(cut) <= {name} }}")
    closure.write_text(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research_archive", type=Path)
    parser.add_argument("native_archive", type=Path)
    parser.add_argument("--receiver", type=Path, default=HERE.parent / "soul-fragment-closure-replay")
    args = parser.parse_args()
    research = args.research_archive.resolve()
    native_archive = args.native_archive.resolve()
    receiver = args.receiver.resolve()
    for name, expected in RECEIVER_DIGESTS.items():
        with (receiver / name).open("rb") as source:
            assert file_digest(source, "sha256").hexdigest() == expected, f"receiver changed: {name}"
    spec = importlib.util.spec_from_file_location("fragment_receiver", receiver / "run.py")
    global base
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    base.RESEARCH_SHA = RESEARCH_SHA
    with tempfile.TemporaryDirectory(dir=HERE, prefix="pilot-") as temporary:
        root = Path(temporary)
        studies, native = base.verified_extract(root, research, native_archive)
        native_lib, trace, propose = [root / name for name in ("libsoul_runtime.rlib", "trace", "propose")]
        base.compile_rust(root, "--crate-type", "rlib", "--crate-name", "soul_runtime", native / "src/lib.rs", "-o", native_lib)
        base.compile_rust(root, "--extern", f"soul_runtime={native_lib}", studies / "soul-full-weak/trace.rs", "-o", trace)
        base.compile_rust(root, "--extern", f"soul_runtime={native_lib}", studies / "soul-fragment-closure/propose.rs", "-o", propose)
        staged = [base.freeze_acquisition(root, studies, trace, propose, trial) for trial in base.TRIALS]
        prior = read_prior(root, staged, propose)
        base.command(root, propose, 6136163961126548889, 16669327773134120131, 384, "commands", output=root / "fresh-recurring53.txt")
        changing(root / "fresh-changing53.txt")
        panels = {}
        earlier_panel = set()
        for name in ("fresh-recurring53.txt", "fresh-changing53.txt"):
            words = base.channel_words(root / name, csv=False)
            unique = set(words)
            assert len(words) == len(unique) == 384
            assert not unique & (prior | earlier_panel)
            earlier_panel.update(unique)
            panels[name] = dict(sha256=base.digest(root / name), uniqueWords=len(unique))
        results = []
        for out, acquisition, pinned in staged:
            prepare(out, pinned)
            for name in panels:
                shutil.copyfile(root / name, out / name)
            receiver = out / "receiver"
            base.compile_rust(out, "closure.rs", "-o", receiver, "--test", "--extern", f"soul_runtime={native_lib}")
            output = base.command(out, receiver, "--nocapture", "--exact", "receiver::index_pilot::pilot")
            rows = [json.loads(line.split("PILOT ", 1)[1]) for line in output.splitlines() if "PILOT " in line]
            dispatch = [json.loads(line.split("INDEXWORK ", 1)[1])
                        for line in output.splitlines() if "INDEXWORK " in line]
            assert len(rows) == 3
            assert len(dispatch) == 2
            results.append(dict(acquisition=acquisition, recipesDigest=pinned["programs.rs"], results=rows,
                                selectionArithmetic=dispatch))
        print(json.dumps(dict(
            protocolSha256=base.digest(HERE / "PROTOCOL.md"), nativeSourceSha256=base.NATIVE_SHA,
            researchSourceSha256=base.RESEARCH_SHA, distinctPriorWords=len(prior),
            receiverSourcesSha256=RECEIVER_DIGESTS, rustc=base.command(root, "rustc", "--version").strip(),
            python=base.command(root, sys.executable, "--version").strip(),
            countsOrder=["candidateCertificateCalls", "affineIntervalPredicates", "dyadicIntegralityPredicates",
                         "affineIntervalSourceMultiplications", "affineIntervalSourceAdditions", "regionSearchComparisons"],
            completedContinuationClassificationSourceOperations=dict(
                multiplications=9, additions=9, subtractions=1, shifts=3, bitAnds=4, exactnessComparisons=4,
            ),
            indexBuildPerAcquisition=dict(compileTimeRecipesRead=48, secondClassMaskBitsSet=48,
                                          maskWords=50, extraNativeTrainingPushes=0, perChannelUpdates=0),
            panels=panels, bothAcquisitions=results,
        ), indent=2))


if __name__ == "__main__":
    main()

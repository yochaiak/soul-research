#!/usr/bin/env python3
"""Rebuild both frozen acquisitions and grade exact native outputs in an isolated directory."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RESEARCH_SHA = "ce2d8ef46915848257d9af5200529144a73d1719a7245c603ff23f5cd7946dea"
NATIVE_SHA = "b3e38ffa4b892d51cc01b23f726da7a26e017b842c407c12816afa59fc82048f"
NATIVE_PATH = "souldex/vendor/soul-runtime"
TRIALS = (
    (963943101, (84710549, 252337), (84710549, 79948113), (24941217, 6004351), ""),
    (58188423, (130065, 34925321), (130065, 563109145), (3122777, 54090482), "repeat-"),
)


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def command(cwd, *args, env=None, output=None):
    options = dict(cwd=cwd, env=env, check=True, text=True)
    args = [str(arg) for arg in args]
    if output is not None:
        with output.open("w") as file:
            subprocess.run(args, stdout=file, **options)
        return None
    try:
        return subprocess.run(args, capture_output=True, **options).stdout
    except subprocess.CalledProcessError as error:
        print(error.stdout, error.stderr, file=sys.stderr)
        raise


def verified_extract(root, research_archive, native_archive):
    assert digest(research_archive) == RESEARCH_SHA, "research archive checksum"
    assert digest(native_archive) == NATIVE_SHA, "runtime archive checksum"
    research = root / "research"
    research.mkdir()
    command(research, "tar", "-xzf", research_archive, "--strip-components=1")
    command(root, "tar", "-xzf", native_archive, NATIVE_PATH)
    return research / "reproductions", root / NATIVE_PATH


def instrument(source):
    candidate = "        let recipe = &RECIPES[candidates.trailing_zeros() as usize];"
    assert source.count(candidate) == 1
    return source.replace(
        candidate, "        #[cfg(test)]\n        receiver::count_candidate();\n" + candidate
    ) + "\n#[cfg(test)]\nmod receiver;\n"


def freeze_acquisition(root, studies, trace, propose, trial):
    exposure, pilot, historical, second_historical, label = trial
    study = studies / "soul-fragment-closure"
    out = root / (label + "acquisition")
    out.mkdir()
    command(out, trace, 290218785, 512, output=out / "discovery.csv")
    command(out, trace, exposure, 192, output=out / "exposure.csv")
    command(out, propose, *pilot, 384, "commands", output=out / "pilot-commands.txt")
    imports = [study, *(studies / f"soul-{other}" for other in (
        "full-weak", "composed-contacts", "dynamic-hinges", "fused-programs",
        "parameterized-motion", "lattice-execution",
    ))]
    python_env = {**os.environ, "PYTHONPATH": os.pathsep.join(map(str, imports)), "PYTHONHASHSEED": "0"}
    shutil.copyfile(HERE / "freeze.py", out / "freeze.py")
    acquisition = json.loads(command(out, sys.executable, "-B", "freeze.py", env=python_env))
    recorded = json.loads((study / (label + "acquisition.json")).read_text())
    acquisition = {key: value for key, value in acquisition.items() if not key.endswith("LocalNs")}
    assert all(recorded[key] == value for key, value in acquisition.items()), acquisition
    frozen = {
        name: digest(out / name) for name in
        ("acquisition-work.json", "audit_words.rs", "dispatch_index.rs", "generated.rs", "itineraries.rs",
         "learning.json", "programs.rs", "tables.rs")
    }
    (out / "frozen.json").write_text(json.dumps(frozen, indent=2) + "\n")
    shutil.copyfile(studies / "soul-full-weak/machine.rs", out / "machine.rs")
    shutil.copyfile(studies / "soul-lattice-execution/operator.rs", out / "operator.rs")
    shutil.copyfile(HERE / "receiver.rs", out / "receiver.rs")
    (out / "closure.rs").write_text(instrument((study / "closure.rs").read_text()))
    return out, acquisition, frozen


def grade(root, studies, native_lib, propose, trial, frozen):
    _, pilot, historical, second_historical, label = trial
    out, acquisition, frozen_digests = frozen
    command(out, propose, *pilot, 384, output=out / "pilot-authority.csv")
    command(out, propose, *historical, 512, output=out / "held.csv")
    command(out, propose, *second_historical, 256, output=out / "held-second.csv")
    for name in ("fresh-uniform.txt", "fresh-recurring.txt"):
        shutil.copyfile(root / name, out / name)
    assert all(digest(out / name) == value for name, value in frozen_digests.items())
    for command_name, csv_name in (("pilot-commands.txt", "pilot-authority.csv"),):
        # This authority file exists only after the acquisition was frozen.
        assert channel_words(out / command_name, csv=False) == channel_words(out / csv_name, csv=True)
    receiver = out / "receiver"
    compile_rust(out, "closure.rs", "-o", receiver, "--test", "--extern", f"soul_runtime={native_lib}")
    output = command(out, receiver, "--nocapture", "--test-threads=1")
    sections = [
        json.loads(line.split("RECEIPT ", 1)[1])
        for line in output.splitlines() if "RECEIPT " in line
    ]
    assert len(sections) == 6, output
    original = json.loads((studies / "soul-fragment-closure" / (label + "results.json")).read_text())
    pilot = sections[0]["pilot"]
    assert pilot["eligibleCertificates"] == original["auditExactOutcomes"]
    assert pilot["recipesCovered"] == original["auditPrograms"]
    assert pilot["recipeAndDispatchDataBytes"] == original["recipeAndDispatchDataBytes"]
    for historical, receipt in zip(("held", "secondHeld"), sections[2:4], strict=True):
        reference = original[historical]
        assert receipt["channels"] == reference["channels"]
        assert receipt["fusedCalls"] == reference["templateUses"]
        assert receipt["fusedPushes"] == reference["fusedPushes"]
        assert receipt["fusedCallsWithWordAbsentFromExposure"] == reference["usesWithWordsAbsentFromExposure"]
        assert receipt["committedExactFields"] == reference["verifiedReadoutValues"]
    learning = json.loads((out / "learning.json").read_text())
    acquisition_work = json.loads((out / "acquisition-work.json").read_text())
    assert acquisition_work["commandRecipeFeasibilityChecks"] == 1024 * acquisition["emittedUnobservedSignatures"]
    return dict(
        acquisition=acquisition,
        acquisitionWork=acquisition_work,
        learning=learning,
        learningSourceNativeChannels=512,
        learningSourceNativePushes=8192,
        exposureNativeChannels=192,
        exposureNativePushes=3072,
        exposureLongWindows=192 * ((16 - 4 + 1) + (16 - 6 + 1)),
        pilotPredictedPushes=6144,
        generatedRustSourceBytes=sum((out / name).stat().st_size for name in frozen_digests if name.endswith(".rs")),
        frozen=frozen_digests,
        grades=sections,
    )


def uniform(path):
    state = 2641387933042613157
    with path.open("w") as file:
        for _ in range(384 * 16):
            state = (6364136223846793005 * state + 1442695040888963407) % (1 << 64)
            index = state >> 59
            print(index - (16 if index < 16 else 15), file=file)


def channel_words(path, *, csv):
    commands = [int(line.split(",", 1)[0] if csv else line) for line in path.read_text().splitlines()]
    assert len(commands) % 16 == 0
    return [tuple(commands[i : i + 16]) for i in range(0, len(commands), 16)]


def novelty(root, acquisitions):
    prior = set()
    for out, _, _ in acquisitions:
        for name in ("discovery.csv", "exposure.csv", "pilot-commands.txt", "held.csv", "held-second.csv"):
            prior.update(channel_words(out / name, csv=name.endswith(".csv")))
    panels = {}
    unique = set()
    for panel in ("uniform", "recurring"):
        path = root / f"fresh-{panel}.txt"
        words = channel_words(path, csv=False)
        distinct = set(words)
        panels[panel] = dict(
            channels=len(words),
            uniqueChannels=len(distinct),
            overlappingPriorUniqueChannels=len(distinct & prior),
            overlappingEarlierPanelUniqueChannels=len(distinct & unique),
            sha256=digest(path),
        )
        assert not distinct & (prior | unique)
        unique.update(distinct)
    return dict(priorUniqueChannels=len(prior), panels=panels)


def compile_rust(cwd, *args):
    command(cwd, "rustc", "--edition=2021", "-C", "opt-level=3", *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research_archive", type=Path)
    parser.add_argument("native_archive", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="soul-research-47-") as directory:
        root = Path(directory)
        studies, native = verified_extract(root, args.research_archive.resolve(), args.native_archive.resolve())
        native_lib, trace, propose = [root / name for name in ("libsoul_runtime.rlib", "trace", "propose")]
        compile_rust(root, "--crate-type", "rlib", "--crate-name", "soul_runtime", native / "src/lib.rs", "-o", native_lib)
        compile_rust(root, "--extern", f"soul_runtime={native_lib}", studies / "soul-full-weak/trace.rs", "-o", trace)
        compile_rust(root, "--extern", f"soul_runtime={native_lib}", studies / "soul-fragment-closure/propose.rs", "-o", propose)
        frozen = [freeze_acquisition(root, studies, trace, propose, trial) for trial in TRIALS]
        uniform(root / "fresh-uniform.txt")
        command(root, propose, 12997099949093629531, 5220630406811126521, 384, "commands", output=root / "fresh-recurring.txt")
        audits = [grade(root, studies, native_lib, propose, trial, row) for trial, row in zip(TRIALS, frozen, strict=True)]
        print(json.dumps(dict(
            rustc=command(root, "rustc", "--version").strip(),
            python=command(root, sys.executable, "--version").strip(),
            rustCompilerInvocations=5,
            researchArchiveSha256=RESEARCH_SHA,
            nativeArchiveSha256=NATIVE_SHA,
            protocolSha256=digest(HERE / "PROTOCOL.md"),
            novelty=novelty(root, frozen),
            trials=audits,
        ), indent=2))


if __name__ == "__main__":
    main()

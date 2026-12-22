"""Challenge learned binding renewal using the predeclared #48 held panel."""

import argparse
from collections import Counter
from dataclasses import replace
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
AUTHORITY_SHA = "b3e38ffa4b892d51cc01b23f726da7a26e017b842c407c12816afa59fc82048f"
RESEARCH_SHA = "ce2d8ef46915848257d9af5200529144a73d1719a7245c603ff23f5cd7946dea"
LEASE_START = 4
LEASE_END = 12


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def words():
    state = 13188991524454644877
    for _ in range(24):
        word = []
        for _ in range(16):
            state = (6364136223846793005 * state + 1442695040888963407) % (1 << 64)
            word.append(str(state >> 63))
        yield "".join(word)


def receipt(line):
    depth, energy, first, second = line.split(",")
    return int(depth), int(energy), (None if first == "_" else int(first), int(second))


def evaluate(binary, panel, word, model, original):
    from controller import candidates, condition, fit, predict, record

    basis = ",".join(map(str, (*original.axes, *original.delays, *original.offset, model.polarity)))
    args = [binary, panel, word, basis]
    visible = subprocess.check_output(args, text=True)
    observed = list(map(receipt, visible.splitlines()))
    assert len(observed) == 16
    events = []
    witness = None
    leased_history = []
    work = Counter()
    motion_step = model.step

    def counted_step(*args):
        work["learnedMotionSteps"] += 1
        return motion_step(*args)

    model.step = counted_step
    history = ((0, 0),)
    previous_energy = 0
    pool = ()
    try:
        for index, (depth, energy, frame) in enumerate(observed):
            assert depth == index + 1
            label = model.labels[int(word[index])]
            delta = energy - previous_energy
            (history,), missed = model.observed_advance((history,), label, index, depth, delta)
            assert missed == 0
            old_match = fit(original, history, frame) == original
            work["staleBindingFitChecks"] += 1
            if depth == LEASE_START:
                pool = candidates((history,), frame)
                work["anchorRoleFitChecks"] += len(pool)
                leased_history.append((history, frame))
            elif LEASE_START < depth <= LEASE_END:
                leased_history.append((history, frame))
                if depth == LEASE_START + 1:
                    try:
                        condition(pool, model, label, index, depth, delta + 1, frame)
                    except ValueError as error:
                        assert "cannot bound the exact latent actuation history" in str(error)
                    else:
                        raise AssertionError("a changed supply amount must refuse")
                    work["alteredEnergyRefusals"] += 1
                    alternate = (frame[0], frame[1] + 1)
                    work["alteredSensorFitChecks"] += len(pool)
                    assert condition(pool, model, label, index, depth, delta, alternate) == ()
                    work["alteredSensorRefusals"] += 1
                work["leasedRoleFitChecks"] += len(pool)
                pool = condition(pool, model, label, index, depth, delta, frame)
                assert pool, "truthful stationarity or current role support was falsified"
                if panel == "masked" and depth == LEASE_END:
                    # Two in-family bindings agree throughout this whole lease.
                    role = pool[0].binding
                    assert role.offset[0] is None and role.offset[1] is not None
                    alternatives = [replace(role, offset=(bias, role.offset[1])) for bias in (0, 1)]
                    for history_at_read, observed_frame in leased_history:
                        assert observed_frame[0] is None
                        assert all(predict(binding, history_at_read)[1] == observed_frame[1]
                                   for binding in alternatives)
                        work["ambiguityWitnessScalarChecks"] += len(alternatives)
                    predictions = [predict(binding, history) for binding in alternatives]
                    assert predictions[1][0] - predictions[0][0] == 1
                    witness = dict(bindings=list(map(record, alternatives)), predictedAtLeaseEnd=predictions)
            elif depth > LEASE_END:
                pool = ()

            known = pool[0] if LEASE_START < depth <= LEASE_END and len(pool) == 1 else None
            if known is not None and None in known.binding.offset:
                known = None
            events.append(dict(
                depth=depth, label=label, frame=frame, energy=energy, oldBindingMatches=old_match,
                hypotheses=len(pool), authorized=known is not None, leased=LEASE_START < depth <= LEASE_END,
                binding=None if known is None else record(known.binding),
                predictedPhysical=None if known is None else known.history[-1],
                predictedSensors=None if known is None else predict(known.binding, known.history),
            ))
            previous_energy = energy
    finally:
        model.step = motion_step

    # Freeze each controller decision before obtaining a fresh native truth pass.
    frozen = json.dumps(events, sort_keys=True).encode()
    decision_sha = sha256(frozen).hexdigest()
    independent = subprocess.run([*args, "--audit"], text=True, capture_output=True, check=True)
    assert visible == independent.stdout
    authority = [tuple(map(int, line.split(","))) for line in independent.stderr.splitlines()]
    assert len(authority) == len(observed)
    for event, truth in zip(events, authority, strict=True):
        depth, a, b, first, second, axis0, axis1, lag0, lag1, bias0, bias1, reused = truth
        assert depth == event["depth"]
        raw = first, second
        assert all(value is None or value == expected for value, expected in zip(event["frame"], raw, strict=True))
        if depth == LEASE_START:
            assert event["oldBindingMatches"] and not event["authorized"]
            assert bool(reused) == (panel == "recurring")
        if event["authorized"]:
            assert event["leased"] and panel != "masked"
            assert bool(reused) == (panel == "recurring")
            assert event["binding"] == dict(axes=(axis0, axis1), delays=(lag0, lag1), offset=(bias0, bias1))
            assert event["predictedPhysical"] == (a, b)
            assert event["predictedSensors"] == raw
            work["authorizedFrames"] += 1
            work["authorizedExactNativeFields"] += 4
        else:
            work["withheldFrames"] += 1
            work["withheldMatchingOldBinding"] += event["oldBindingMatches"]
            work["withheldInsideLease"] += event["leased"]
        work["observableSensorValues"] += sum(value is not None for value in event["frame"])
    work["nativeObservationPushes"] = len(observed)
    work["independentNativeAuditPushes"] = len(authority)
    work["learnedContactEvaluations"] = work["learnedMotionSteps"] * 2
    result = dict(
        panel=panel, word=word, work=dict(work), decisionSha256=decision_sha,
        firstAuthorizedDepth=next((event["depth"] for event in events if event["authorized"]), None),
        decisions=events, ambiguityWitness=witness, nativeTruth=authority,
    )
    return result


def execute(research, archive):
    sys.path[:0] = [str(research / name) for name in (
        "soul-live-rebinding", "soul-opaque-scope-rebinding", "soul-active-identification",
        "soul-scope-transport", "soul-lattice-execution", "soul-composed-contacts", "soul-dynamic-hinges",
    )]
    from controller import Binding, ExactMotion
    from replay import binary, portable_source
    from replay_rebinding import run_target
    from verify_chain import DOMAIN, grade_domain, learn, rows

    with tempfile.TemporaryDirectory(prefix="soul-research-48-") as tmp:
        work = Path(tmp)
        native = portable_source(archive, work)
        source_generator = binary(native, research / "soul-composed-contacts/trace.rs", work / "context")
        source_trace = work / "source.csv"
        with source_trace.open("w") as stream:
            subprocess.run([source_generator, "290218785", "512"], stdout=stream, check=True)
        first, second, law, acquisition = learn(rows(source_trace))
        grade_domain(first, second, law)
        source = first, second, law, DOMAIN
        original_service = binary(native, research / "soul-opaque-scope-rebinding/serve.rs", work / "earlier")
        training, role, scale, episode, _, _ = run_target(original_service, source)
        initial = Binding(role.axes, role.delays, training.offsets)
        model = ExactMotion(training.affordance, role.sign, training.gain, source, scale)

        training_word = "".join(str(model.labels.index(e["issuedOpaqueLabel"])) for e in episode)
        archived = json.loads((research / "soul-live-rebinding/results.json").read_text())
        live_word = "".join(str(model.labels.index(label)) for _, label in sorted(
            [(event["depth"], event["command"]) for event in archived["events"]] +
            [(event["depth"], event["opaqueLabel"]) for event in archived["verification"]["nativeUnseenCommands"]]
        ))
        held_words = tuple(words())
        assert len(set(held_words)) == len(held_words) and live_word not in held_words
        authority = binary(native, HERE / "native.rs", work / "authority")
        results = [
            evaluate(authority, panel, word, model, initial)
            for panel in ("recurring", "changed", "masked") for word in held_words
        ]
        panels = {}
        for panel in ("recurring", "changed", "masked"):
            cases = [case for case in results if case["panel"] == panel]
            counts = Counter()
            for case in cases:
                counts.update(case["work"])
            panels[panel] = dict(
                distinctWords=len(cases), everAuthorized=sum(c["firstAuthorizedDepth"] is not None for c in cases),
                firstAuthorizedDepths=Counter(
                    str(c["firstAuthorizedDepth"]) for c in cases
                ), work=dict(counts),
            )
        print(json.dumps(dict(
            researchSourceSha256=RESEARCH_SHA, nativeSourceSha256=AUTHORITY_SHA,
            protocolSha256=digest(HERE / "PROTOCOL.md"), rustCompilerInvocations=4,
            learnSourceNativePushes=8192, motionAcquisition=acquisition, calibrationPushes=len(episode),
            calibrationPrefixOverlap=sum(word.startswith(training_word) for word in held_words),
            historicalCompleteWordOverlap=int(live_word in held_words), distinctWords=len(held_words),
            heldPanelCount=len(panels), panels=panels, cases=results,
        ), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research_archive", type=Path)
    parser.add_argument("native_archive", type=Path)
    args = parser.parse_args()
    research = args.research_archive.resolve(strict=True)
    archive = args.native_archive.resolve(strict=True)
    assert digest(research) == RESEARCH_SHA and digest(archive) == AUTHORITY_SHA
    with tempfile.TemporaryDirectory(prefix="soul-research-48-input-") as tmp:
        subprocess.run(["tar", "-xzf", research, "--strip-components=1", "-C", tmp], check=True)
        execute(Path(tmp) / "reproductions", archive)


if __name__ == "__main__":
    main()

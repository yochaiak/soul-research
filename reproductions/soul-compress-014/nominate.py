"""Matched reversible-layout nomination from development bytes alone."""

from collections import Counter
from functools import cache
import hashlib
import importlib.util
from pathlib import Path
from time import perf_counter_ns


HERE = Path(__file__).resolve().parent
BRIDGE_MODULE = HERE.parent / "soul-compress-013/external_engine.py"
ENGINE_BINARY = BRIDGE_MODULE.parent / "external-engine/target/release/compress013-engine"
ENGINE_REVISION = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
ENGINE_SHA256 = "1e7946c01d9163f3133977f1d8aefcc305872ca3174af4f72d7a33096148a882"
ENGINE_BYTES = 473_568
MAX_ENGINE_BATCH = 80
MAX_LAYOUTS = 64
PILOT_BYTES = 128
PROXY_START = 2 * PILOT_BYTES
PROXY_END = PROXY_START + 4096

_bridge_spec = importlib.util.spec_from_file_location("compress013_nomination_bridge", BRIDGE_MODULE)
_bridge = importlib.util.module_from_spec(_bridge_spec)
_bridge_spec.loader.exec_module(_bridge)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_engine_binary(path):
    binary = Path(path).resolve(strict=True)
    require(binary.stat().st_size == ENGINE_BYTES, "released Engine bridge size differs")
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    require(digest == ENGINE_SHA256 and _bridge.ENGINE_REVISION == ENGINE_REVISION,
            "released Engine bridge identity differs")
    return binary


def pilot(block):
    observed = {}
    for index, (previous, current) in enumerate(zip(block, block[1:]), 1):
        if previous in observed and observed[previous] != current:
            return index, None, "conflicting-repeat"
        observed[previous] = current
        if len(observed) == 4:
            return index, tuple(observed.items()), None
    return len(block) - 1, None, "insufficient-distinct"


def _predict(law, x):
    if law is None:
        return x
    a, b, c, d = law
    return min(255, max(0, ((a * x + b) * x + c) // d))


def _log_q8(count):
    return pow(count, 256).bit_length() - 1


def _entropy(histogram, measurements, log_q8):
    return measurements * log_q8(measurements) - sum(count * log_q8(count) for count in histogram.values())


def _proxy(sample, law, log_q8):
    residual = Counter((current - _predict(law, previous)) & 255
                       for previous, current in zip(sample, sample[1:]))
    return _entropy(residual, len(sample) - 1, log_q8)


def _fit(trials, backend, binary):
    start = perf_counter_ns()
    if backend == "direct":
        values = [_bridge._newton(points) for points in trials]
        return values, [], perf_counter_ns() - start
    values = []
    batches = []
    for offset in range(0, len(trials), MAX_ENGINE_BATCH):
        request = trials[offset:offset + MAX_ENGINE_BATCH]
        answers, paths, wall_ns, peak = _bridge._acquire_engine(binary, request, ())
        require(len(answers) == len(request) and not paths, "unexpected Engine nomination response count")
        values.extend(answers)
        batches.append({"fits": len(answers), "wall_ns": wall_ns, "peak_rss_bytes": peak})
    return values, batches, perf_counter_ns() - start


def _score(samples, pilots, fits):
    log_q8 = cache(_log_q8)
    candidates = []
    next_fit = iter(fits)
    for layout, sample in samples.items():
        scored = sample[PROXY_START:PROXY_END]
        fallback = _proxy(scored, None, log_q8)
        proposals = [{"index": -1, "score_q8": fallback}]
        witnesses = []
        for index, (consumed, points, refusal) in enumerate(pilots[layout]):
            law = None
            if points is not None:
                law, refusal = next(next_fit)
            law_score = None
            if law is not None:
                require(law[3] > 0, "nomination law denominator must be positive")
                law_score = _proxy(scored, law, log_q8)
                proposals.append({"index": index, "score_q8": law_score})
            witnesses.append({"consumed_pairs": consumed, "points": points, "refusal": refusal,
                              "law": law, "score_q8": law_score})
        best = min(proposals, key=lambda item: (item["score_q8"], item["index"]))
        candidates.append({"layout": layout, "fallback_score_q8": fallback,
                           "best_score_q8": best["score_q8"], "predictor": best["index"],
                           "pilots": witnesses})
    require(next(next_fit, None) is None, "unused nomination fit response")
    return candidates, _ordered(candidates)


def _ordered(candidates):
    ranked = sorted(candidates, key=lambda item: (item["best_score_q8"], item["layout"]))
    return [item["layout"] for item in ranked]


def _order0(samples):
    start = perf_counter_ns()
    log_q8 = cache(_log_q8)
    candidates = []
    for layout, sample in samples.items():
        scored = sample[PROXY_START:PROXY_END]
        candidates.append({"layout": layout, "best_score_q8": _entropy(Counter(scored), len(scored), log_q8)})
    return {"ranked": _ordered(candidates), "candidates": candidates, "proxy_ns": perf_counter_ns() - start}


def rank(transformed, *, engine_bin=ENGINE_BINARY):
    """Rank identical candidate-transformed development samples in both arms."""
    require(1 <= len(transformed) <= MAX_LAYOUTS, "layout nomination candidate count exceeds bound")
    require(all(isinstance(key, tuple) and len(key) == 3 and key[0] in (0, 2, 3, 4, 8, 16, 32, 64)
                and key[1] in (0, 1) and key[2] in (0, 1) for key in transformed),
            "layout identifiers must use the registered triplet")
    require(all(type(blob) is bytes and len(blob) >= PROXY_END for blob in transformed.values()),
            "development sample is shorter than the fixed nomination support")
    binary = verify_engine_binary(engine_bin)
    start = perf_counter_ns()
    samples = {key: transformed[key][:PROXY_END] for key in sorted(transformed)}
    pilots = {key: tuple(pilot(blob[offset:offset+PILOT_BYTES])
                         for offset in range(0, PROXY_START, PILOT_BYTES)) for key, blob in samples.items()}
    trials = [points for windows in pilots.values() for _, points, _ in windows if points is not None]
    output = {"candidate_count": len(samples), "pilot_attempts": 2 * len(samples), "eligible_pilots": len(trials),
              "proxy_pairs_per_layout": 4095, "preparation_ns": perf_counter_ns() - start}
    for backend in ("engine", "direct"):
        fits, batches, fit_ns = _fit(trials, backend, binary)
        before_proxy = perf_counter_ns()
        candidates, order = _score(samples, pilots, fits)
        output[backend] = {"ranked": order, "candidates": candidates, "fit_ns": fit_ns,
                           "proxy_ns": perf_counter_ns() - before_proxy, "engine_batches": batches,
                           "engine_revision": ENGINE_REVISION if backend == "engine" else None,
                           "engine_binary_sha256": ENGINE_SHA256 if backend == "engine" else None}
    output["order0"] = _order0(samples)
    return output

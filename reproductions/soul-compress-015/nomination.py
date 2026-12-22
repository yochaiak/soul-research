"""Nominate byte layouts from replicated conditional modes in an opaque prefix."""

from collections import Counter, defaultdict
from functools import cache
import hashlib
import importlib.util
from pathlib import Path
from time import perf_counter_ns


HERE = Path(__file__).resolve().parent
BRIDGE = HERE.parent / "soul-compress-013/external_engine.py"
ENGINE_BINARY = BRIDGE.parent / "external-engine/target/release/compress013-engine"
ENGINE_REVISION = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
ENGINE_SHA256 = "1e7946c01d9163f3133977f1d8aefcc305872ca3174af4f72d7a33096148a882"
ENGINE_BYTES = 473_568
MAX_LAYOUTS = 64
MAX_PREFIX = 16_384

_spec = importlib.util.spec_from_file_location("compress015_released_bridge", BRIDGE)
_bridge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bridge)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_engine_binary(path):
    binary = Path(path).resolve(strict=True)
    require(binary.stat().st_size == ENGINE_BYTES and _bridge.ENGINE_REVISION == ENGINE_REVISION,
            "released Engine bridge extent or source revision differs")
    require(hashlib.sha256(binary.read_bytes()).hexdigest() == ENGINE_SHA256,
            "released Engine bridge digest differs")
    return binary


def _modal_observations(data):
    transitions = defaultdict(Counter)
    for predecessor, successor in zip(data, data[1:]):
        transitions[predecessor][successor] += 1
    modes = []
    for predecessor, counts in transitions.items():
        successor = min(counts, key=lambda symbol: (-counts[symbol], symbol))
        modal_count = counts[successor]
        total = sum(counts.values())
        if modal_count >= 3 and 2 * modal_count >= total:
            modes.append(dict(x=predecessor, y=successor, modal_count=modal_count, observations=total))
    modes.sort(key=lambda mode: (-mode["modal_count"], mode["x"], mode["y"]))
    return len(modes), modes[:4]


def _log_q8(count):
    return pow(count, 256).bit_length() - 1


def _entropy(symbols, log_q8):
    counts = Counter(symbols)
    n = sum(counts.values())
    return n * log_q8(n) - sum(count * log_q8(count) for count in counts.values())


def _prediction(law, predecessor):
    a, b, c, denominator = law
    return min(255, max(0, ((a * predecessor + b) * predecessor + c) // denominator))


def _residual_score(data, law, log_q8):
    if law is None:
        symbols = ((successor - previous) & 255 for previous, successor in zip(data, data[1:]))
    else:
        require(law[3] > 0, "a fitted law needs a positive denominator")
        symbols = ((successor - _prediction(law, previous)) & 255
                   for previous, successor in zip(data, data[1:]))
    return _entropy(symbols, log_q8)


def _ranking(candidates):
    ordered = sorted(candidates, key=lambda item: (item["best_score_q8"], item["layout"]))
    return [item["layout"] for item in ordered]


def _score(prepared, fits, log_q8):
    candidates = []
    fit_iter = iter(fits)
    for layout, scored, eligible_modes, support, fallback in prepared:
        law, refusal = next(fit_iter) if len(support) == 4 else (None, "insufficient-modal-support")
        law_score = None if law is None else _residual_score(scored, law, log_q8)
        use_law = law_score is not None and law_score < fallback
        candidates.append({
            "layout": layout, "eligible_modes": eligible_modes, "support": support,
            "law": law, "refusal": refusal, "law_score_q8": law_score,
            "fallback_score_q8": fallback, "best_score_q8": law_score if use_law else fallback,
            "predictor": "law" if use_law else "repeat_previous",
        })
    require(next(fit_iter, None) is None, "unused layout fit response")
    return {"ranked": _ranking(candidates), "candidates": candidates}


def rank(transformed, *, engine_bin=ENGINE_BINARY):
    """Rank uniformly bounded, candidate-transformed selection bytes in matched arms."""
    require(1 <= len(transformed) <= MAX_LAYOUTS, "invalid layout candidate count")
    require(all(isinstance(layout, tuple) and len(layout) == 3
                and all(type(part) is int and 0 <= part <= 65_535 for part in layout)
                for layout in transformed), "invalid layout triple")
    sizes = {len(data) for data in transformed.values() if type(data) is bytes}
    require(len(sizes) == 1 and all(type(data) is bytes for data in transformed.values()),
            "every nomination candidate needs the same number of selection bytes")
    size, = sizes
    require(4 <= size <= MAX_PREFIX, "nomination selection extent outside bound")
    started = perf_counter_ns()
    binary = verify_engine_binary(engine_bin)
    preflight_ns = perf_counter_ns() - started

    started = perf_counter_ns()
    log_q8 = cache(_log_q8)
    prepared = []
    trials = []
    cut = size // 2
    for layout, data in sorted(transformed.items()):
        eligible_modes, support = _modal_observations(data[:cut])
        if len(support) == 4:
            trials.append(tuple((point["x"], point["y"]) for point in support))
        scored = data[cut:]
        fallback = _residual_score(scored, None, log_q8)
        prepared.append((layout, scored, eligible_modes, support, fallback))
    output = {"candidate_count": len(prepared), "sample_bytes": size, "train_bytes": cut,
              "score_bytes": size - cut, "eligible_pilots": len(trials), "preflight_ns": preflight_ns,
              "preparation_ns": perf_counter_ns() - started}

    for name in ("engine", "direct"):
        started = perf_counter_ns()
        batches = []
        if name == "engine" and trials:
            fits, paths, wall_ns, peak_rss = _bridge._acquire_engine(binary, trials, ())
            require(not paths and len(fits) == len(trials) and peak_rss <= 1 << 30,
                    "invalid released layout fit count or resource use")
            batches.append({"fits": len(fits), "wall_ns": wall_ns, "peak_rss_bytes": peak_rss})
        else:
            fits = [_bridge._newton(points) for points in trials]
        fit_ns = perf_counter_ns() - started
        started = perf_counter_ns()
        records = _score(prepared, fits, cache(_log_q8))
        output[name] = {**records, "fit_ns": fit_ns, "proxy_ns": perf_counter_ns() - started,
                        "engine_batches": batches,
                        "engine_revision": ENGINE_REVISION if name == "engine" else None,
                        "engine_binary_sha256": ENGINE_SHA256 if name == "engine" else None}

    started = perf_counter_ns()
    marginal_log_q8 = cache(_log_q8)
    order0 = [{"layout": layout, "best_score_q8": _entropy(scored, marginal_log_q8)}
              for layout, scored, _, _, _ in prepared]
    output["order0"] = {"ranked": _ranking(order0), "candidates": order0, "proxy_ns": perf_counter_ns() - started}
    return output

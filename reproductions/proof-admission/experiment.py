"""Held-seed proof admission with delayed feedback and exact fallback."""

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import random
from statistics import mean


HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE / "protocol.json").read_text())
BASELINE = HERE.parent / "bounded-overlap-certificates" / "expected-sqlite-3.53.2.json"
PIN = "84a83c301df1ab761b51004badb5052a53104ecfb8d6ee207ca5e33546e6ae63"
REGIMES = tuple(PROTOCOL["regimes"])
MODES = ("direct", "always", "global_beta", "context_beta",
         "discount_02", "discount_08", "discount_25", "discount_50",
         "portfolio", "guarded_portfolio", "oracle")
CONVENTIONAL = MODES[1:8]


@dataclass(frozen=True)
class Costs:
    direct: int
    proof: int
    cold_receipt: int
    counter: int
    denied: int
    loose: int
    stale: int
    crossing: int


def pinned_costs():
    raw = BASELINE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("SQLite cost receipt does not match the pinned study")
    cases = {}
    for case in json.loads(raw)["cases"]:
        vm = case["vm_warm"]
        controls = {item["case"]: item["vm_work"]["conventional_cut"]
                    for item in case["controls"]}
        direct = vm["index"]
        cases[case["target_rows"]] = Costs(
            direct, vm["conventional_cut"], case["vm_acquisition"]["cut_receipt"],
            vm["counter"], controls["target_permission_revoked"],
            controls["loosened_bounds"] - direct,
            controls["stale_revision"] - direct,
            controls["changed_support"] - direct
        )
    return cases


@dataclass(frozen=True)
class Request:
    cohort: int
    size: int
    count: int
    permission: bool
    receipt_available: bool
    canary: bool
    revision: int
    receipt_revision: int
    shape: int
    receipt_shape: int
    row_a: int
    column_x: int
    ay_low: int
    bx_high: int

    def certificate(self):
        if self.receipt_revision != self.revision:
            return None, "stale"
        if self.receipt_shape != self.shape:
            return None, "crossing"
        upper = self.row_a - self.ay_low
        lower = self.column_x - self.bx_high
        if upper != lower or lower < 0:
            return None, "loose"
        return upper, "success"


def probability(regime, cohort, index):
    stable = (0.44, 0.20, 0.055, 0.005)
    if regime == "stable":
        return stable[cohort]
    if regime == "reverse":
        return stable[cohort] if index < 450 else stable[3 - cohort]
    if regime == "pulsed":
        return (stable if index // 150 % 2 == 0 else (0.004, 0.045, 0.18, 0.36))[cohort]
    if regime == "blind_drift":
        return stable[cohort] if index < 360 or index >= 705 else 0.0015
    return (0.002, 0.007, 0.030, 0.065)[cohort]


def stream(seed, regime):
    rng = random.Random(seed)
    for i in range(PROTOCOL["queries_per_stream"]):
        cohort = rng.randrange(4)
        size = 4096 if rng.random() < 0.04 else 64
        count = size + rng.randrange(-2, 3)
        ay, bx = rng.randrange(3, 13), rng.randrange(8, 19)
        permit, receipt = rng.random() < 0.99, rng.random() < 0.96
        stale, crossing, shift, low, high = False, False, 0, ay, bx
        if rng.random() >= probability(regime, cohort, i):
            failure = rng.random()
            if failure < 0.15:
                stale, shift = True, 2
            elif failure < 0.35:
                crossing, shift = True, 1
            else:
                low, high = ay - 1, bx + 1
        yield Request(
            cohort, size, count, permit, receipt, rng.randrange(40) == 0,
            i, i - int(stale), 1, int(not crossing),
            count + ay + shift, count + bx + shift, low, high
        )


class Admission:
    def __init__(self, mode):
        self.mode = mode
        self.total = [[0, 0] for _ in range(4)]
        self.short = [0.12] * 4
        self.long = [0.12] * 4
        self.short_loss = [0.20] * 4
        self.long_loss = [0.20] * 4

    @property
    def portfolio(self):
        return "portfolio" in self.mode

    @property
    def learns(self):
        return self.mode not in ("always", "direct", "oracle")

    @property
    def guarded(self):
        return self.mode == "guarded_portfolio"

    def predict(self, group):
        if self.portfolio:
            # All scores use observed verification outcomes. Two timescales
            # compete on recent paired Brier loss within a supplied cohort.
            fast = self.short[group]
            slow = self.long[group]
            f, s = self.short_loss[group], self.long_loss[group]
            share = max(0.10, min(0.90, 0.50 + 4 * (s - f)))
            forecast = share * fast + (1 - share) * slow
            return forecast, 12, 18
        if "beta" in self.mode:
            hits, tries = self.total[group if self.mode == "context_beta" else 0]
            return (0.5 + hits) / (3 + tries), 4, 2
        return self.long[group], 2, 4

    def observe(self, group, success):
        if self.portfolio:
            fast, slow = self.short[group], self.long[group]
            f, s = self.short_loss[group], self.long_loss[group]
            self.short[group] = 0.75 * fast + 0.25 * success
            self.long[group] = 0.98 * slow + 0.02 * success
            self.short_loss[group] = 0.9 * f + 0.1 * (fast - success) ** 2
            self.long_loss[group] = 0.9 * s + 0.1 * (slow - success) ** 2
        elif "beta" in self.mode:
            row = self.total[group if self.mode == "context_beta" else 0]
            row[0] += success
            row[1] += 1
        else:
            rate = int(self.mode.split("_")[-1]) / 100
            self.long[group] += rate * (success - self.long[group])


@dataclass
class Work:
    common_index: int = 0
    actual_query: int = 0
    setup: int = 0
    retention: int = 0
    forecast_and_guard: int = 0
    learning: int = 0
    migration: int = 0
    attempts: int = 0
    proof_success: int = 0
    loosened_receipts: int = 0
    stale_receipts: int = 0
    crossing_receipts: int = 0
    exploratory_attempts: int = 0
    denied: int = 0
    prefix_extra_peak: int = 0

    def total(self):
        return (self.actual_query + self.setup + self.retention +
                self.forecast_and_guard + self.learning + self.migration)


def service(requests, costs, mode, op_weight, migration):
    policy = Admission(mode)
    setup = PROTOCOL["donor_setup_vm_equivalent"] if mode not in ("direct", "oracle") else 0
    work = Work(setup=setup, prefix_extra_peak=setup)
    for step, request in enumerate(requests, start=1):
        rates = costs[request.size]
        base = rates.direct if request.permission else rates.denied
        result = request.count if request.permission else None
        output = result
        charged_query = base
        work.common_index += base
        work.denied += not request.permission

        if setup and step % 64 == 0:
            work.retention += PROTOCOL["retention_charge_per_64_queries"]
        if request.permission and request.receipt_available and mode != "direct":
            attempt = mode == "always"
            forced = False
            update_ops = 0
            if mode == "oracle":
                hidden, _ = request.certificate()
                attempt = hidden is not None and rates.proof + migration < rates.direct
            elif policy.learns:
                affordable = True
                if policy.guarded:
                    work.forecast_and_guard += op_weight
                    # A failed cut and charged learning are the largest
                    # possible incremental cost on this request.
                    previous_work = work.total() - (work.common_index - base)
                    reserve = (12 + 18) * op_weight + migration + max(
                        rates.loose, rates.crossing, rates.stale
                    )
                    cap = setup + 192 + step * (op_weight + 1)
                    affordable = previous_work + reserve <= cap
                if affordable:
                    forecast, score_ops, update_ops = policy.predict(request.cohort)
                    work.forecast_and_guard += score_ops * op_weight
                    success_saving = rates.direct - rates.proof - migration
                    failure_loss = migration + max(rates.loose, rates.crossing, rates.stale)
                    benefit = forecast * success_saving - (1 - forecast) * failure_loss
                    predicts_gain = benefit > update_ops * op_weight
                    forced = request.canary and not predicts_gain
                    attempt = (predicts_gain or forced) and success_saving > 0
            if attempt:
                work.attempts += 1
                cut, kind = request.certificate()
                success = cut is not None
                work.proof_success += success
                work.exploratory_attempts += forced
                work.migration += migration
                if success:
                    charged_query, output = rates.proof, cut
                else:
                    charged_query = base + getattr(rates, kind)
                    if kind == "loose":
                        work.loosened_receipts += 1
                    elif kind == "stale":
                        work.stale_receipts += 1
                    else:
                        work.crossing_receipts += 1
                if policy.learns:
                    policy.observe(request.cohort, success)
                    work.learning += update_ops * op_weight

        if output != result:
            raise ValueError((request.revision, mode, output, result))
        work.actual_query += charged_query
        extra = work.total() - work.common_index
        work.prefix_extra_peak = max(work.prefix_extra_peak, extra)
        if policy.guarded and extra > setup + 192 + step * (op_weight + 1):
            raise ValueError(("prefix loss", step, extra))
    return work


def interval(values, rounds=400):
    rng = random.Random(94019)
    estimates = sorted(mean(rng.choices(values, k=len(values))) for _ in range(rounds))
    return estimates[rounds * 5 // 100], estimates[rounds * 95 // 100]


def evaluation(costs, host, migration):
    def traffic(which):
        start, end = PROTOCOL[f"{which}_seeds"]
        return {regime: [list(stream(seed, regime)) for seed in range(start, end + 1)]
                for regime in REGIMES}

    calibration = traffic("calibration")
    totals = {mode: sum(service(rows, costs, mode, host, migration).total()
                        for streams in calibration.values() for rows in streams)
              for mode in CONVENTIONAL}
    best = min(totals, key=totals.get)

    report = {"host_operation_weight": host, "migration_charge": migration,
              "selected_conventional": best, "calibration_total": totals, "held": {}}
    for regime, streams in traffic("held").items():
        arm_names = tuple(dict.fromkeys(("direct", "always", best, "portfolio", "guarded_portfolio", "oracle")))
        arms = {mode: [service(rows, costs, mode, host, migration) for rows in streams]
                for mode in arm_names}
        metrics = {}
        for mode, values in arms.items():
            delta = [100 * (reference.total() - work.total()) / reference.total()
                     for reference, work in zip(arms[best], values, strict=True)]
            metrics[mode] = {
                "mean_work_per_request": round(sum(work.total() for work in values)
                                               / (len(values) * len(streams[0])), 3),
                "percent_saving_vs_selected_mean": round(mean(delta), 3),
                "paired_90pct_interval": [round(value, 3) for value in interval(delta)],
                "total_attempts": sum(work.attempts for work in values),
                "successful_attempts": sum(work.proof_success for work in values),
                "refused_receipts": {key: sum(getattr(work, key + "_receipts") for work in values)
                                     for key in ("loosened", "stale", "crossing")},
                "exploratory_attempts": sum(work.exploratory_attempts for work in values),
                "max_prefix_extra_work_vs_index": max(work.prefix_extra_peak for work in values),
                "cost_components": {key: sum(asdict(work)[key] for work in values) for key in
                                    ("setup", "retention", "forecast_and_guard", "learning",
                                     "migration", "actual_query")}
            }
        report["held"][regime] = metrics
    return report


def controls(costs):
    results = {}
    for size, rate in costs.items():
        if rate.cold_receipt + rate.proof <= rate.direct:
            raise ValueError("cold proof unexpectedly pays for its first answer")
        results[size] = {
            "single_cold_receipt_then_proof": rate.cold_receipt + rate.proof,
            "single_direct": rate.direct,
            "current_maintained_counter": rate.counter,
            "oracle_repeat_exact_index_cache": {
                n: rate.direct + (n - 1) * rate.counter for n in (1, 2, 5, 8)
            },
            "cold_proof_repeating_without_answer_cache": {
                n: rate.cold_receipt + n * rate.proof for n in (1, 2, 5, 8)
            }
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=int, default=PROTOCOL["nominal_host_operation_weight"])
    parser.add_argument("--migration", type=int, default=PROTOCOL["nominal_migration_charge"])
    args = parser.parse_args()
    costs = pinned_costs()
    report = evaluation(costs, args.host, args.migration)
    print(json.dumps({"protocol_sha256": hashlib.sha256((HERE / "protocol.json").read_bytes()).hexdigest(),
                      "benchmark_sha256": PIN, "controls": controls(costs), **report}, indent=2))


if __name__ == "__main__":
    main()

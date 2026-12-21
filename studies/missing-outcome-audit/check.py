"""Charged, bounded audit decisions for the Cycle 74 observational twins."""

from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from itertools import combinations, product
from math import comb
import json


AUDITS = 8
RESERVE = F(33, 2)
MAX_ISSUE_LOSS = F(33, 4)
PAYOFFS = (F(-33, 8), F(11, 8))
RANDOM = (F(3, 8), F(7, 8))
VISIBLE_MATCH = F(21, 64)
ABSENT = F(38, 64)
TARGETED = tuple((p - VISIBLE_MATCH) / ABSENT for p in RANDOM)
SILENT_TWIN = (F(1, 2), F(1, 2))


@dataclass(frozen=True)
class Outcome:
    net: F
    reads: F
    issues: F


def ledger(chance, reads, cost, payoff):
    return Outcome(chance * payoff - reads * cost, reads, chance)


def weights(n, k, rates, prior):
    return tuple(w * p**k * (1 - p)**(n - k) for w, p in zip((1-prior, prior), rates))


def adaptive(cost, rates, prior, reserve=RESERVE, horizon=AUDITS):
    """Conventional DP on sufficient counts. Return unnormalized Bayes values."""
    decisions = {}

    @cache
    def value(n, k):
        remaining = reserve - n * cost
        choices = [(F(0), "abstain")]
        if remaining >= MAX_ISSUE_LOSS:
            a, b = weights(n, k, rates, prior)
            choices.append((a * PAYOFFS[0] + b * PAYOFFS[1], "issue"))
            if n < horizon and remaining >= cost + MAX_ISSUE_LOSS:
                follow = value(n+1, k) + value(n+1, k+1)
                choices.append((follow - (a+b) * cost, "read"))
        score, action = max(choices, key=lambda choice: choice[0])
        decisions[n, k] = action
        return score

    score = value(0, 0)
    return score, decisions


def batch(cost, rates, prior, reserve=RESERVE, horizon=AUDITS):
    """Best fixed sample size. Each count gets its Bayes-optimal terminal choice."""
    options = []
    for n in range(horizon+1):
        if reserve - n*cost < MAX_ISSUE_LOSS:
            break
        issues = []
        score = -n * cost
        for k in range(n+1):
            a, b = weights(n, k, rates, prior)
            issue_score = a * PAYOFFS[0] + b * PAYOFFS[1]
            if issue_score > 0:
                issues.append(k)
                score += comb(n, k) * issue_score
        options.append((score, n, issues))
    return max(options, key=lambda item: item[0]) if options else (F(0), 0, [])


def independent_tree(cost, rates, prior, reserve=RESERVE, horizon=AUDITS):
    """Full ordered histories using conditional Bayes updates, without count states."""
    def answer(prob_b, funds, remaining):
        if funds < MAX_ISSUE_LOSS:
            return F(0)
        best = max(0, PAYOFFS[0] * (1-prob_b) + PAYOFFS[1] * prob_b)
        if not remaining or funds < cost + MAX_ISSUE_LOSS:
            return best
        follow = -cost
        for likelihood_a, likelihood_b in (rates, tuple(1-p for p in rates)):
            mass = likelihood_a * (1-prob_b) + likelihood_b * prob_b
            if mass:
                follow += mass * answer(prob_b * likelihood_b / mass, funds-cost, remaining-1)
        return max(best, follow)

    return answer(prior, reserve, horizon)


def replay(decisions, rate, cost, payoff, reserve=RESERVE):
    """Evaluate all ordered paths independently under the specified actual world."""
    issues = reads = terminal_mass = F(0)
    worst_paid = F(0)
    stack = [((), F(1))]
    while stack:
        prefix, mass = stack.pop()
        n, k = len(prefix), sum(prefix)
        action = decisions[n, k]
        if action == "read":
            assert (n+1)*cost <= reserve
            for match, p in enumerate((1-rate, rate)):
                stack.append((prefix+(match,), mass*p))
        else:
            paid = n*cost + (MAX_ISSUE_LOSS if action == "issue" else 0)
            assert paid <= reserve
            worst_paid = max(worst_paid, paid)
            terminal_mass += mass
            reads += mass*n
            issues += mass*(action == "issue")
    assert terminal_mass == 1
    return ledger(issues, reads, cost, payoff), worst_paid


def replay_batch(n, issue_counts, rate, cost, payoff):
    # Enumerate ordered words rather than using the planner's binomial expansion.
    issues = F(0)
    for word in product((0, 1), repeat=n):
        k = sum(word)
        if k in issue_counts:
            issues += rate**k * (1-rate)**(n-k)
    return ledger(issues, F(n), cost, payoff)


def uplift(outcomes, prior):
    return (1-prior)*outcomes[0].net + prior*outcomes[1].net


def run_panel(channel, rates, cost, prior, reserve):
    score, decisions = adaptive(cost, rates, prior, reserve)
    assert score == independent_tree(cost, rates, prior, reserve)
    best_batch, n, issue_counts = batch(cost, rates, prior, reserve)
    assert max(0, best_batch) == best_batch <= score
    reads = [replay(decisions, p, cost, y, reserve) for p, y in zip(rates, PAYOFFS)]
    outcomes = [outcome for outcome, _ in reads]
    batch_outcomes = [replay_batch(n, issue_counts, p, cost, y) for p, y in zip(rates, PAYOFFS)]
    assert uplift(outcomes, prior) == score and uplift(batch_outcomes, prior) == best_batch
    # In world A every issued pair and every audit has strictly negative expected marginal value.
    assert (outcomes[0].net == 0) == (outcomes[0].reads == outcomes[0].issues == 0)
    return {
        "channel": channel, "charge": str(cost), "prior_B": str(prior), "reserve": str(reserve),
        "adaptive": {
            "score": str(score), "first_action": decisions[0, 0],
            "worst_path_debit": str(max(paid for _, paid in reads)),
            "worlds": [{field: str(v) for field, v in o.__dict__.items()} for o in outcomes],
        },
        "batch": {
            "score": str(best_batch), "reads": n,
            "worlds": [{field: str(v) for field, v in o.__dict__.items()} for o in batch_outcomes],
        },
    }


def risk_budget_control():
    # Pure ask-once at this shadow price ties the all-abstain policy and attains the
    # appropriate support inequality. Mix them for an exact expected loss target.
    charge, budget = F(1, 8), F(1, 8)
    low = ledger(TARGETED[0], F(1), charge, PAYOFFS[0]).net
    high = ledger(TARGETED[1], F(1), charge, PAYOFFS[1]).net
    price = high / -low
    prior = 1 / (1+price)
    optimum, _ = adaptive(charge, TARGETED, prior, horizon=1)
    assert optimum == 0 == independent_tree(charge, TARGETED, prior, horizon=1)
    mixture = budget / -low
    assert 0 < mixture < 1
    assert high*mixture == price*budget
    return {key: str(value) for key, value in {
        "audits_max": 1, "charge": charge, "low_loss_cap": budget,
        "audit_then_conditionally_issue_probability": mixture,
        "optimal_net_high_given_cap": high * mixture, "support_price": price,
    }.items()}


def minimax_regret_control():
    """Enumerate mixtures of all deterministic policies using at most one audit."""
    def minimax(points):
        candidates = [max(point) for point in points]
        for left, right in combinations(points, 2):
            a, b = left[0]-left[1], right[0]-right[1]
            if a == b:
                continue
            mix = -b / (a-b)
            if 0 <= mix <= 1:
                candidates.append(mix*left[0] + (1-mix)*right[0])
        return min(candidates)

    free = [(F(0), PAYOFFS[1]), (-PAYOFFS[0], F(0))]
    assert minimax(free) == F(33, 32)
    rows = []
    for c in (F(1, 8), F(3, 4), F(4, 5), F(33, 38), F(1)):
        audit = []
        for on_change, on_match in product((0, 1), repeat=2):
            net_a, net_b = (ledger(on_change*(1-p) + on_match*p, F(1), c, y).net
                            for p, y in zip(TARGETED, PAYOFFS))
            audit.append((-net_a, PAYOFFS[1]-net_b))
        mandatory = minimax(audit)
        optional = minimax(free+audit)
        assert mandatory == F(9, 32) + c
        assert optional == min(F(33, 32), F(9, 32) + F(19, 22)*c)
        rows.append({"charge": str(c), "mandatory_audit": str(mandatory), "optional_audit": str(optional)})
    return {"audits_max": 1, "no_audit": "33/32", "rows": rows}


def main():
    assert TARGETED == (F(3, 38), F(35, 38))
    assert RANDOM == tuple(VISIBLE_MATCH + ABSENT*p for p in TARGETED)
    panels = [run_panel(channel, rates, cost, prior, RESERVE)
              for channel, rates in (("absent_stratum", TARGETED), ("unstratified", RANDOM),
                                     ("uninformative", SILENT_TWIN))
              for cost in (F(1, 32), F(1, 8), F(1, 4), F(1, 2), F(2))
              for prior in (F(1, 4), F(1, 2), F(7, 8))]
    no_headroom = run_panel("absent_stratum", TARGETED, F(1, 8), F(1, 2), MAX_ISSUE_LOSS)
    assert no_headroom["adaptive"]["first_action"] == "abstain"
    _, policy = adaptive(F(1, 8), TARGETED, F(1, 2))
    swapped = [replay(policy, p, F(1, 8), y)[0] for p, y in zip(TARGETED[::-1], PAYOFFS)]
    print(json.dumps({"panels": panels, "no_audit_headroom": no_headroom,
                      "swapped_channels_net": [str(outcome.net) for outcome in swapped],
                      "one_read_risk_budget_control": risk_budget_control(),
                      "one_read_minimax_regret": minimax_regret_control()}, indent=2))


if __name__ == "__main__":
    main()

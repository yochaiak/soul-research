"""Censored, cost-sensitive policies for bounded exact-template portfolios."""
from dataclasses import dataclass, field
from math import exp


class Ordinary:
    def choose(self, _):
        return ()

    def record(self, *_):
        pass


class Fixed(Ordinary):
    def choose(self, _):
        return (0,1,2)


def probabilities(stats, age):
    counts = []
    for passed,failed,last in stats:
        fade = exp(-0.071*(age-last))
        counts.append((0.35+passed*fade)/(1.0+passed*fade+failed*fade))
    total = sum(counts)
    if total > 0.97:
        counts = [p*0.97/total for p in counts]
    return counts


def optimal_order(chances, fail, success, direct):
    """Solve a small exclusive-winner decision tree, including direct stop."""
    none = 1.0 - sum(chances)
    size = 1 << len(chances)
    masses, values, order = [none]*size, [direct]*size, [()]*size
    for mask in range(1,size):
        lowest = mask & -mask
        masses[mask] = masses[mask^lowest]+chances[lowest.bit_length()-1]
        remaining = mask
        while remaining:
            bit = remaining & -remaining
            tried = bit.bit_length()-1
            p = chances[tried]/masses[mask]
            without = mask^bit
            estimate = p*success[tried]+(1-p)*(fail[tried]+values[without])
            if estimate < values[mask]:
                values[mask],order[mask] = estimate,(tried,*order[without])
            remaining ^= bit
    return values[-1],order[-1]


def index_order(chances, fail, success, direct):
    """Conventional cost-aware myopic policy with rejection conditioning."""
    remaining = list(range(len(chances)))
    result, probability = [], 1.0
    while remaining:
        incumbent = None
        best = direct
        for i in remaining:
            p = chances[i]/probability
            price = p*success[i]+(1-p)*(fail[i]+direct)
            if price < best:
                best, incumbent = price, i
        if incumbent is None:
            break
        result.append(incumbent)
        remaining.remove(incumbent)
        probability -= chances[incumbent]
    return tuple(result)


@dataclass(slots=True)
class Context:
    age: int = 0
    statistics: list = field(default_factory=lambda:[(0,0,0) for _ in range(3)])
    route: tuple = ()
    next_probe: int = 0
    probe_index: int = 0
    pending_probe: int | None = None
    interval: int = 7
    misses: int = 0


class Adaptive:
    """Compile short routes and learn only from measured template attempts."""

    def __init__(self, rule, costs, backoff=False):
        self.rule, self.costs, self.backoff = rule, costs, backoff
        self.contexts = {}
        self.routes = {}

    def state(self, key):
        state = self.contexts.get(key)
        if state is None:
            self.contexts[key] = state = Context()
        return state

    def choose(self, key):
        state = self.state(key)
        age = state.age
        if age % 5 == 0:
            posteriors = probabilities(state.statistics,age)
            fail, success, direct = self.costs
            if self.rule == 'portfolio':
                # Compile a finite table lazily. Downward quantization leaves
                # an explicit none outcome and bounds the number of entries.
                ticks = tuple(int(p*16) for p in posteriors)
                route = self.routes.get(ticks)
                if route is None:
                    _, route = optimal_order(tuple(q/16 for q in ticks),fail,success,direct)
                    self.routes[ticks] = route
                state.route = route
            elif self.rule == 'myopic':
                state.route = index_order(posteriors,fail,success,direct)
            else:
                best = max(range(3),key=posteriors.__getitem__)
                state.route = (best,) if posteriors[best] > 0.35 else ()
        state.age += 1
        if self.backoff:
            if age >= state.next_probe:
                choice = state.probe_index%3
                state.probe_index += 1
                state.pending_probe = choice
                return (choice,*(i for i in state.route if i != choice))
            return state.route
        # The comparison shares the same deterministic exploration schedule
        # within every context. No untried template receives counterfactual credit.
        if age % 7 == 0:
            choice = (age//7)%3
            return (choice,*(i for i in state.route if i != choice))
        return state.route

    def record(self, key, outcomes):
        state = self.state(key)
        age, per_gate = state.age, state.statistics
        for gate, hit in outcomes:
            num, den, last = per_gate[gate]
            fade = exp(-0.071*(age-last))
            per_gate[gate] = (num*fade+hit,den*fade+(not hit),age)
        if self.backoff:
            if state.pending_probe is not None:
                probe_matched = outcomes[0][0] == state.pending_probe and outcomes[0][1]
                state.interval = 7 if probe_matched else min(28,state.interval*2)
                state.next_probe = age + state.interval-1
                state.pending_probe = None
            else:
                if outcomes and not any(hit for _,hit in outcomes):
                    state.misses += 1
                    if state.misses >= 2:
                        state.next_probe = min(state.next_probe,age+2)
                        state.misses = 0
                elif outcomes:
                    state.misses = 0

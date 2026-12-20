"""Independent column-space reference and conventional comparisons."""
from itertools import combinations, permutations, product
from random import Random
import time


def check(ok, message):
    if not ok:
        raise ValueError(message)


def make_panel(rng, degree):
    # Nonempty random sets, independent of target observation settings.
    terms = [0] if rng.randrange(2) else []
    for k in (1, degree):
        possible = [s for s in range(128) if s.bit_count() == k]
        bits = rng.randrange(1, 1 << len(possible))
        terms.extend(s for i, s in enumerate(possible) if (bits >> i) & 1)
    table = ''.join(str(sum((r & t) == t for t in terms) % 2) for r in range(128))
    return table


def coefficients(table):
    # Independent direct parity over subsets, no in-place transform.
    check(len(table) == 128 and set(table) <= set("01"), "table")
    return tuple(j for j in range(128)
                 if sum(table[k] == '1' for k in range(128) if k & j == k) % 2)


def signature(t):
    return tuple(sorted(tuple(sum(x.bit_count() == k and bool(x & 1 << i) for x in t)
                              for k in range(5)) for i in range(7))), 0 in t


def equivalent(u, v):
    if u == v:
        return True
    target = set(v)
    for perm in permutations(range(7)):
        if all(sum(1 << perm[i] for i in range(7) if x & 1 << i) in target for x in u):
            return True
    return False


def draw(rng, d, used, rejects):
    while True:
        table = make_panel(rng, d)
        terms = coefficients(table)
        group = used.setdefault(signature(terms), [])
        if any(equivalent(terms, other) for other in group):
            rejects.append(table)
            continue
        group.append(terms)
        return table


def prepare(seed, direction, index):
    rng = Random(seed)
    d = 2 + index % 2  # both families in both directions
    used, rejects = {}, []
    groups = [[draw(rng, k, used, rejects) for _ in range(9)] for k in (d, 5-d, 4)]
    return groups, used, rejects, d


def challenge(seed, d, kind, used):
    rng = Random(seed)
    rejects = []
    target = draw(rng, {"reversed": 5-d, "unrelated": 4}.get(kind, d), used, rejects)
    xs = rng.sample(range(128), 64)
    if kind == "ambiguous":
        # x6=0 masks both a pair and a triple on x6; templates agree on this half.
        # Force two nontrivial compatible families and visible disagreement off it.
        xs = rng.sample(range(64), 64)
        while True:
            base = rng.randrange(1, 128)
            intercept = rng.randrange(2)
            interaction = (1 << 6) | sum(1 << i for i in rng.sample(range(6), d-1))
            target = ''.join(str(intercept ^ ((x & base).bit_count() % 2)
                                 ^ int((x & interaction) == interaction)) for x in range(128))
            t = coefficients(target)
            if not any(equivalent(t, old) for old in used.get(signature(t), [])):
                break
            rejects.append(target)
    if kind == "invisible":
        j = rng.choice(sorted(set(range(128)) - set(xs)))
        target = target[:j] + str(1-int(target[j])) + target[j+1:]
    return target, xs, rejects


def history_masks(groups):
    masks = []
    for history in groups:
        seq, mask = [], 0
        for table in history:
            for t in coefficients(table):
                if t:
                    mask |= 1 << t.bit_count()
            seq.append(mask)
        masks.append(seq)
    return masks


def export(mask):
    return bytes((1, 7, 9, mask)).hex()


def reference(obs, masks, n=7):
    # Each monomial column has one bit per possible x. Project onto observations
    # and retain a corresponding full-vector lift. Kernel columns span variation.
    size = 1 << n
    observed = sum(1 << x for x, _ in obs)
    measured = sum(y << x for x, y in obs)
    fixed0 = fixed1 = (1 << size) - 1
    ranks = []
    for mask in masks:
        pivots = {}
        variation = 0
        for term in range(size):
            if term and not (mask >> term.bit_count()) & 1:
                continue
            vector = sum(1 << x for x in range(size) if x & term == term)
            while (projected := vector & observed):
                p = projected.bit_length() - 1
                if p not in pivots:
                    pivots[p] = vector
                    break
                vector ^= pivots[p]
            else:
                variation |= vector
        fit = 0
        while (residual := (fit ^ measured) & observed):
            p = residual.bit_length() - 1
            if p not in pivots:
                break
            fit ^= pivots[p]
        else:
            ranks.append(len(pivots))
            fixed1 &= fit & ~variation
            fixed0 &= ~fit & ~variation
    status = ''.join('1' if fixed1 >> i & 1 else '0' if fixed0 >> i & 1 else '?'
                     for i in range(size)) if ranks else '?' * size
    return ranks, status


def measured(fn, *args):
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    answer = fn(*args)
    return answer, [time.perf_counter_ns()-start, time.process_time_ns()-cpu]


def ordinary(obs, masks):
    """Ordinary direct interpolation by full row reduction, no Engine dependency."""
    allowed = []
    ranks = []
    for mask in masks:
        terms = [t for t in range(128) if not t or (1 << t.bit_count()) & mask]
        rows = [sum(1 << i for i,t in enumerate(terms) if x&t==t) for x in range(128)]
        a = [(rows[x] << 1) | y for x,y in obs]
        pivots = []
        for col in range(1, len(terms)+1):
            j = len(pivots)
            k = next((i for i in range(j,len(a)) if a[i] >> col & 1), None)
            if k is None:
                continue
            a[k],a[j] = a[j],a[k]
            for i in range(len(a)):
                if i!=j and a[i] >> col & 1:
                    a[i] ^= a[j]
            pivots.append(col)
        if 1 in a:
            continue
        ranks.append(len(pivots))
        def resolve(row):
            v = row << 1
            for col, reducer in zip(pivots,a):
                if v >> col & 1:
                    v ^= reducer
            return '?' if v > 1 else str(v)
        allowed.append(''.join(map(resolve,rows)))
    status = ''.join(c[0] if len(set(c))==1 else '?' for c in zip(*allowed))
    return ranks, status or '?'*128


def conventional(obs, history, mask):
    def minimum_degree():
        for degree in range(8):
            result = ordinary(obs, [(2 << degree)-2])
            if result[0]:
                return result
        raise ValueError("inconsistent observations")
    def fit_history():
        mask = 0
        for bits in history:
            # Fit a profile from raw tables independently of the packet.
            ones = [i for i, v in enumerate(bits) if v == '1']
            for term in range(1, 128):
                if sum(x & term == x for x in ones) % 2:
                    mask |= 1 << term.bit_count()
        return ordinary(obs, [mask])
    def learned_bound():
        degree = max(t.bit_count() for h in history for t in coefficients(h))
        return ordinary(obs, [(2 << degree)-2])
    return {name: measured(fn) for name, fn in [
        ("public_families", lambda: ordinary(obs, [6, 10])),
        ("same_profile", lambda: ordinary(obs, [mask])),
        ("minimum_degree", minimum_degree), ("learned_bound", learned_bound),
        ("learned_profile", fit_history)]}


def score(status, target, xs):
    labels = [('withheld' if v == '?' else 'correct' if v == target[i] else 'wrong')
              for i, v in enumerate(status) if i not in xs]
    return [int(labels.count('correct') == len(labels)), labels.count('correct'),
            labels.count('wrong'), labels.count('withheld')]


def exhaustive():
    """Small finite oracle. Enumerate every truth compatible with observations."""
    n, checked = 3, 0
    for mask in [0, 2, 4, 6, 10, 14]:
        terms = [t for t in range(8) if not t or mask >> t.bit_count() & 1]
        worlds = [tuple(sum(c for c,t in zip(row,terms) if x&t==t) % 2 for x in range(8))
                  for row in product((0, 1), repeat=len(terms))]
        for xs in combinations(range(8), 3):
            for values in product((0, 1), repeat=3):
                obs = list(zip(xs, values))
                fits = [w for w in worlds if all(w[x] == y for x,y in obs)]
                expected = ''.join(str(col[0]) if len(set(col)) == 1 else '?'
                                   for col in zip(*fits)) if fits else '?' * 8
                ranks, actual = reference(obs, [mask], n)
                check(actual == expected and bool(fits) == bool(ranks), "small enumeration")
                checked += 1
    check(score("010?", "0110", [0]) == [0,1,1,1], "wrong and refused")
    check(score("0110", "0110", [0]) == [1,3,0,0], "solved")
    return checked

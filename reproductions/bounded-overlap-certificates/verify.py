"""Exact cut certificates for cell counts with eligible interval evidence."""

from itertools import product


def signed_margins(edges, values, size):
    margins = [0] * size
    for (tail, head), value in zip(edges, values, strict=True):
        margins[tail] += value
        margins[head] -= value
    return tuple(margins)


def make_cut(edges, target, side):
    """A target-normalized signed sum on a complete, verified support."""
    tail, head = edges[target]
    multiplier = (tail in side) - (head in side)
    if multiplier == 0:
        raise ValueError("target endpoints must be separated")
    boundary = []
    for index, (tail, head) in enumerate(edges):
        if index == target:
            continue
        coefficient = multiplier * ((tail in side) - (head in side))
        if coefficient:
            boundary.append((index, coefficient))
    return tuple(sorted(side)), multiplier, tuple(boundary)


def cut_interval(certificate, margins, bounds):
    vertices, multiplier, boundary = certificate
    lower = upper = multiplier * sum(margins[vertex] for vertex in vertices)
    for index, coefficient in boundary:
        start, stop = bounds[index]
        if coefficient == 1:
            lower -= stop
            upper -= start
        else:
            lower += start
            upper += stop
    return lower, upper


def interval(target, certificates, margins, bounds):
    lower, upper = bounds[target]
    for certificate in certificates:
        smallest, largest = cut_interval(certificate, margins, bounds)
        lower = max(lower, smallest)
        upper = min(upper, largest)
    if lower > upper:
        raise ValueError("current evidence is inconsistent")
    return lower, upper


def small_cut_basis(edges, target, size):
    """Enumerate all separating cuts on the small reference workloads."""
    tail, head = edges[target]
    optional = [vertex for vertex in range(size) if vertex not in (tail, head)]
    return tuple(
        make_cut(edges, target, {tail} | {
            vertex for vertex, included in zip(optional, mask, strict=True) if included
        })
        for mask in product((False, True), repeat=len(optional))
    )


def acquire_proof(edges, target, margins, bounds):
    """Select the smallest checked boundaries from one feasible discovery case."""
    vertices = set(range(len(margins)))
    sides = (set(cut[0]) for cut in small_cut_basis(edges, target, len(margins)))
    cuts = tuple(
        make_cut(edges, target, min((side, vertices - side), key=len)) for side in sides
    )
    limits = sorted(
        ((cut_interval(cut, margins, bounds), cut) for cut in cuts),
        key=lambda item: len(item[1][0]) + len(item[1][2]),
    )
    lower, upper = interval(target, cuts, margins, bounds)
    if lower != upper:
        return None
    # Either endpoint can come from the already-permitted target range.
    proof = []
    for endpoint, bound in enumerate((lower, upper)):
        if bounds[target][endpoint] != bound:
            _, cut = next(item for item in limits if item[0][endpoint] == bound)
            if cut not in proof:
                proof.append(cut)
    return tuple(proof)


def translate_proof(old_edges, new_edges, target, proof, correspondence):
    """Recheck retained boundaries against a new complete authorized support."""
    new_target = new_edges.index(tuple(correspondence[v] for v in old_edges[target]))
    translated = []
    for vertices, _, boundary in proof:
        moved = make_cut(new_edges, new_target, {correspondence[v] for v in vertices})
        previous = {
            (tuple(correspondence[v] for v in old_edges[i]), sign) for i, sign in boundary
        }
        current = {(new_edges[i], sign) for i, sign in moved[2]}
        if previous != current:
            raise ValueError("retained proof crosses a changed boundary")
        translated.append(moved)
    return new_target, tuple(translated)


def literal_panel(edges, target, size):
    cuts = small_cut_basis(edges, target, size)
    choices = ((0, 1), (0, 2), (1, 2), (1, 1))
    compared = unique = 0
    for bounds in product(choices, repeat=len(edges)):
        # Independent enumeration of all bounded ledgers, grouped by what the
        # observer actually sees. Opposite sides are accumulated independently.
        worlds = {}
        for candidate in product(*(range(lo, hi + 1) for lo, hi in bounds)):
            margins = tuple(
                sum(candidate[i] for i, e in enumerate(edges) if e[0] == v) -
                sum(candidate[i] for i, e in enumerate(edges) if e[1] == v)
                for v in range(size)
            )
            worlds.setdefault(margins, set()).add(candidate[target])
        for margins, feasible in worlds.items():
            lo, hi = interval(target, cuts, margins, bounds)
            if set(range(lo, hi + 1)) != feasible:
                raise ValueError((edges, bounds, margins, lo, hi, sorted(feasible)))
            compared += 1
            unique += lo == hi
    return compared, unique


def check_transfer():
    # A–X is the target. The edges form a cycle. For this public synthetic
    # family, the A–Y lower bound and B–X upper bound can both be saturated.
    edges = ((0, 2), (0, 3), (1, 2), (1, 3))
    donor = (9, 4, 5, 7)
    donor_bounds = ((0, 99), (4, 17), (1, 5), (0, 15))
    cuts = acquire_proof(edges, 0, signed_margins(edges, donor, 4), donor_bounds)
    if cuts is None or len(cuts) != 2:
        raise ValueError("discovery should retain two structural boundaries")
    for target, ay, bx, by in ((64, 7, 12, 5), (4096, 50, 60, 20), (16384, 51, 43, 7)):
        margins = signed_margins(edges, (target, ay, bx, by), 4)
        bounds = ((0, target + 99), (ay, ay + 8), (bx - 8, bx), (0, by + 12))
        if interval(0, cuts, margins, bounds) != (target, target):
            raise ValueError("structural replay lost an exact target")
        relaxed = (bounds[0], (ay - 3, ay + 8), (bx - 8, bx + 2), bounds[3])
        if interval(0, cuts, margins, relaxed) != (target - 2, target + 3):
            raise ValueError("structural replay ignored relaxed bounds")
        # Realize both endpoints while preserving the observable margins.
        for delta in (-2, 3):
            world = (target + delta, ay - delta, bx - delta, by + delta)
            if signed_margins(edges, world, 4) != margins or not all(
                lo <= value <= hi for value, (lo, hi) in zip(world, relaxed, strict=True)
            ):
                raise ValueError("boundary witness does not fit the current evidence")
    print("Three held magnitudes identified on a cycle; six relaxed endpoints realized exactly")

    # New category names, ordering and interior support. The receiver supplies
    # the correspondence and an independently verified complete support.
    correspondence = {0: 4, 1: 0, 2: 2, 3: 5}
    receiver = ((1, 3), (0, 3), (0, 5), (4, 5), (1, 5), (0, 2), (4, 2))
    counts = (11, 15, 27, 19, 35, 31, 701)
    bounds = ((0, 100),) * 3 + ((19, 25), (0, 100), (25, 31), (0, 1000))
    new_target, moved = translate_proof(edges, receiver, 0, cuts, correspondence)
    if interval(new_target, moved, signed_margins(receiver, counts, 6), bounds) != (701, 701):
        raise ValueError("boundary-preserving transfer should recover the current count")
    try:
        translate_proof(edges, (*receiver, (4, 3), (1, 2)), 0, cuts, correspondence)
    except ValueError as error:
        if str(error) != "retained proof crosses a changed boundary":
            raise
    else:
        raise ValueError("boundary-changing support should invalidate the retained proof")
    print("Recoded seven-edge receiver identified; crossing support change refused")


def check_nonlocal_cuts():
    edges = ((0, 3), (0, 4), (1, 4), (1, 5), (2, 5), (2, 3))
    margins = (14, 14, 14, -14, -14, -14)
    endpoint_cuts = (make_cut(edges, 0, {0}), make_cut(edges, 0, {3}))
    remote_cuts = (make_cut(edges, 0, {3, 2, 5}), make_cut(edges, 0, {0, 4}))
    for a, b, expected in ((7, 7, (7, 7)), (6, 7, (6, 7)), (7, 6, (7, 8)), (6, 6, (6, 8))):
        bounds = ((0, 20), (0, 20), (a, 20), (b, 20), (0, 20), (0, 20))
        if interval(0, endpoint_cuts, margins, bounds) != (0, 14):
            raise ValueError("endpoint-only control should remain ambiguous")
        feasible = [k for k in range(15) if a <= k and b <= 14 - k]
        if (interval(0, remote_cuts, margins, bounds) != expected or
                (min(feasible), max(feasible)) != expected):
            raise ValueError("nonlocal cut or literal witness disagrees")
    print("Nonlocal six-cycle cuts identify 7; endpoint-only evidence leaves [0, 14]")


def check_premises():
    edges = ((0, 2), (0, 3), (1, 2), (1, 3))
    margins = (1, 1, -1, -1)
    bounds = ((0, 1),) * len(edges)
    full = interval(0, small_cut_basis(edges, 0, 4), margins, bounds)
    incomplete = interval(0, small_cut_basis(edges[:-1], 0, 4), margins, bounds[:-1])
    if (full, incomplete) != ((0, 1), (0, 0)):
        raise ValueError("missing-support negative control changed")

    disjoint = (*edges, (4, 5))
    impossible = (5, 5, -5, -5, 1, -1)
    # The final edge is fixed at zero but its endpoints require one unit.
    # Target cuts alone can still report a nonempty interval.
    impossible_bounds = ((0, 5),) * 4 + ((0, 0),)
    projected = interval(0, small_cut_basis(disjoint, 0, 6), impossible, impossible_bounds)
    if projected != (1, 4):
        raise ValueError("global-feasibility negative control changed")
    print("Incomplete support yields a false singleton; impossible margins can leave a nonempty target interval")


if __name__ == "__main__":
    check_transfer()
    check_nonlocal_cuts()
    check_premises()
    for label, graph in (
        ("four-edge cycle", ((0, 2), (0, 3), (1, 2), (1, 3))),
        ("six-edge overlap", ((0, 2), (0, 3), (0, 4), (1, 2), (1, 3), (1, 4))),
    ):
        size = max(max(edge) for edge in graph) + 1
        compared, unique = literal_panel(graph, 0, size)
        print(f"{label}: {compared} complete intervals, {unique} exact cell results")

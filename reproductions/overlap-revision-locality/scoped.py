"""Exact sparse recertification after a trusted revision of one bounded support."""

from collections import defaultdict, deque
from heapq import heappop, heappush

from batch import Residual, checked_residual, internal_bridges, strong_components


def status(lower, upper, value):
    return value < upper, value > lower


def classify(graph):
    components = strong_components(graph)
    bridges = internal_bridges(graph, components)
    mask = [
        not any(directions) or components[tail] != components[head]
        or (all(directions) and index in bridges)
        for index, ((tail, head), directions) in enumerate(zip(graph.edges, graph.activity, strict=True))
    ]
    return components, mask, bridges


class ScopedMask:
    """Keep the last feasible witness and its residual SCC certificates."""

    def __init__(self, revision, edges, bounds, margins, anchor, *, locality=True, proof=None):
        graph = checked_residual(len(margins), edges, bounds, margins, anchor)
        self.edges = graph.edges
        self.bounds = list(bounds)
        self.anchor = list(anchor)
        self.margins = list(margins)
        self.revision = revision
        self.activity = graph.activity
        self.component, self.mask, bridges = classify(graph)
        self.locality = locality
        if proof not in (None, 'first', 'reserve', 'churn') or (proof and not locality):
            raise ValueError("unknown proof strategy")
        self.proof = proof
        self.churn = defaultdict(int)
        self.trees = {}
        self.bridges = set(bridges) if proof else set()
        self.groups = defaultdict(list)
        self.incidence = [[] for _ in margins]
        self.examined_vertices = len(margins)
        self.examined_cells = len(edges)
        self.proof_hits = 0
        if locality:
            for vertex, label in enumerate(self.component):
                self.groups[label].append(vertex)
            for index, (tail, head) in enumerate(edges):
                self.incidence[tail].append(index)
                self.incidence[head].append(index)
        if proof:
            vertices = range(len(margins))
            self.trees = self.certificates(graph, self.component, vertices, range(len(edges)), {})

    def answer(self, revision, index):
        if type(revision) is not int or revision != self.revision:
            raise ValueError("incorrect revision")
        if type(index) is not int or not 0 <= index < len(self.edges):
            raise ValueError("incorrect cell index")
        return self.anchor[index] if self.mask[index] else None

    def certificates(self, graph, components, vertices, indices, pending):
        """Build rooted inward and outward arc trees for each induced SCC."""
        trees = defaultdict(set)
        if self.proof in ('reserve', 'churn'):
            scores = []
            for index in indices:
                lo, hi, value = pending[index] if index in pending else (*self.bounds[index], self.anchor[index])
                reserve = hi - value, value - lo
                scores.append(tuple((self.churn[index * 2 + flip] if self.proof == 'churn' else 0,
                                     -reserve[flip]) for flip in (0, 1)))
        for reverse, adjacency in enumerate((graph.arcs, graph.reverse_arcs)):
            seen = set()
            for root in range(len(vertices)):
                if root in seen:
                    continue
                component = components[root]
                # The root must be inside this component and may differ from its label.
                tree = trees[vertices[component]]
                seen.add(root)
                frontier = []
                queue = deque((root,))
                while queue or frontier:
                    if queue:
                        vertex = queue.popleft()
                        for neighbor, local_edge in adjacency[vertex]:
                            if neighbor in seen or components[neighbor] != component:
                                continue
                            source = neighbor if reverse else vertex
                            flip = int(graph.edges[local_edge][0] != source)
                            encoded = 2 * indices[local_edge] + flip
                            if self.proof == 'first':
                                seen.add(neighbor)
                                tree.add(encoded)
                                queue.append(neighbor)
                            else:
                                heappush(frontier, (*scores[local_edge][flip], encoded, neighbor))
                    else:
                        _, _, encoded, neighbor = heappop(frontier)
                        if neighbor not in seen:
                            seen.add(neighbor)
                            tree.add(encoded)
                            queue.append(neighbor)
        return trees

    def recertify(self, vertices, indices, changed, pending):
        local_id = {vertex: index for index, vertex in enumerate(vertices)}
        edges = []
        active_indices = []
        directions = []
        arcs = [[] for _ in vertices]
        reverse = [[] for _ in vertices]
        for index in indices:
            tail, head = self.edges[index]
            if tail not in local_id or head not in local_id:
                continue
            tail, head = local_id[tail], local_id[head]
            slot = len(edges)
            edges.append((tail, head))
            active = changed.get(index, self.activity[index])
            active_indices.append(index)
            directions.append(active)
            if active[0]:
                arcs[tail].append((head, slot))
                reverse[head].append((tail, slot))
            if active[1]:
                arcs[head].append((tail, slot))
                reverse[tail].append((head, slot))
        graph = Residual(tuple(edges), arcs, reverse, directions)
        components, mask, bridges = classify(graph)
        return ([(vertex, vertices[c]) for vertex, c in zip(vertices, components, strict=True)],
                list(zip(active_indices, mask, strict=True)),
                self.certificates(graph, components, vertices, active_indices, pending) if self.proof else {},
                {active_indices[index] for index in bridges} if self.proof else set())

    def advance(self, revision, changes, margin_changes):
        if type(revision) is not int or revision != self.revision + 1:
            raise ValueError("nonconsecutive writer revision")
        pending = {}
        switched = {}
        implied = defaultdict(int)
        for index, lo, hi, value in changes:
            if type(index) is not int or not 0 <= index < len(self.edges) or index in pending:
                raise ValueError("invalid or repeated changed cell")
            if not all(type(item) is int for item in (lo, hi, value)) or not 0 <= lo <= value <= hi:
                raise ValueError("invalid new bounded witness")
            pending[index] = (lo, hi, value)
            if (current := status(lo, hi, value)) != self.activity[index]:
                switched[index] = current
            tail, head = self.edges[index]
            implied[tail] += value - self.anchor[index]
            implied[head] -= value - self.anchor[index]
        if any(type(vertex) is not int or type(change) is not int for vertex, change in margin_changes.items()):
            raise ValueError("invalid signed margin changes")
        if {vertex: change for vertex, change in implied.items() if change} != margin_changes:
            raise ValueError("signed margin mismatch")

        staged_components, staged_mask, obsolete = [], [], set()
        staged_trees, staged_bridges = {}, set()
        examined_vertices = examined_cells = 0
        proof_hits = 0
        if switched:
            within = all(self.component[self.edges[index][0]] == self.component[self.edges[index][1]]
                         for index in switched)
            if self.locality and within:
                by_component = defaultdict(list)
                for index in switched:
                    by_component[self.component[self.edges[index][0]]].append(index)
                for label, altered in by_component.items():
                    if self.proof and all(any(self.activity[index]) == any(switched[index])
                                          and not any(old and not new and 2 * index + flip in self.trees[label]
                                                      for flip, (old, new) in enumerate(zip(self.activity[index], switched[index], strict=True)))
                                          for index in altered):
                        proof_hits += 1
                        staged_mask.extend((index, not any(switched[index])
                                            or (all(switched[index]) and index in self.bridges))
                                           for index in altered)
                    else:
                        obsolete.add(label)
                regions = [self.groups[label] for label in obsolete]
            else:
                regions = [range(len(self.margins))]
                obsolete = set(self.groups)
            for vertices in regions:
                full = len(vertices) == len(self.margins)
                indices = range(len(self.edges)) if full else {
                    index for vertex in vertices for index in self.incidence[vertex]
                }
                examined_vertices += len(vertices)
                examined_cells += len(indices)
                components, mask, trees, bridges = self.recertify(vertices, indices, switched, pending)
                staged_components.extend(components)
                staged_mask.extend(mask)
                staged_trees.update(trees)
                staged_bridges.update(bridges)

        # No receipt state changes before full validation and recomputation.
        self.examined_vertices += examined_vertices
        self.examined_cells += examined_cells
        if self.locality:
            for old in obsolete:
                del self.groups[old]
                if self.proof:
                    del self.trees[old]
            for vertex, component in staged_components:
                self.groups[component].append(vertex)
        for vertex, component in staged_components:
            self.component[vertex] = component
        for index, fixed in staged_mask:
            self.mask[index] = fixed
        if self.proof:
            self.trees.update(staged_trees)
            for index, _ in staged_mask:
                if index not in switched or self.component[self.edges[index][0]] in staged_trees:
                    self.bridges.discard(index)
            self.bridges.update(staged_bridges)
        for index, (lo, hi, value) in pending.items():
            self.bounds[index] = lo, hi
            self.anchor[index] = value
        for index, activity in switched.items():
            if self.proof == 'churn':
                for flip, (old, new) in enumerate(zip(self.activity[index], activity, strict=True)):
                    if old and not new:
                        self.churn[2 * index + flip] += 1
            self.activity[index] = activity
        for vertex, delta in margin_changes.items():
            self.margins[vertex] += delta
        self.revision = revision
        self.proof_hits += proof_hits
        return len(switched), examined_vertices, examined_cells


class UnrestrictedRepair:
    """Reuse one feasible witness through ordinary integral residual augmentation."""

    def __init__(self, vertex_count, edges):
        self.adjacency = [[] for _ in range(vertex_count)]
        self.cell_count = len(edges)
        for index, (tail, head) in enumerate(edges):
            self.adjacency[tail].append((head, index, 1))
            self.adjacency[head].append((tail, index, -1))

    def plan(self, bounds, anchor, margin_changes):
        if not len(bounds) == len(anchor) == self.cell_count:
            raise ValueError("inconsistent witness lengths")
        supply, demand = {}, {}
        for vertex, delta in margin_changes.items():
            if type(vertex) is not int or not 0 <= vertex < len(self.adjacency) or type(delta) is not int:
                raise ValueError("invalid signed margin change")
            if delta > 0:
                supply[vertex] = delta
            elif delta < 0:
                demand[vertex] = -delta
        if sum(supply.values()) != sum(demand.values()):
            raise ValueError("unbalanced margin change")

        corrections = defaultdict(int)
        while supply:
            previous = dict.fromkeys(supply)
            frontier = deque(supply)
            sink = None
            while frontier and sink is None:
                vertex = frontier.popleft()
                for neighbor, index, direction in self.adjacency[vertex]:
                    if neighbor in previous:
                        continue
                    lo, hi = bounds[index]
                    value = anchor[index] + corrections.get(index, 0)
                    capacity = hi - value if direction > 0 else value - lo
                    if capacity <= 0:
                        continue
                    previous[neighbor] = vertex, index, direction, capacity
                    if neighbor in demand:
                        sink = neighbor
                        break
                    frontier.append(neighbor)
            if sink is None:
                raise ValueError("no feasible residual repair for the current receipts")
            amount = demand[sink]
            path = []
            vertex = sink
            while previous[vertex] is not None:
                vertex, index, direction, capacity = previous[vertex]
                amount = min(amount, capacity)
                path.append((index, direction))
            amount = min(amount, supply[vertex])
            for index, direction in path:
                corrections[index] += direction * amount
            supply[vertex] -= amount
            demand[sink] -= amount
            if not supply[vertex]:
                del supply[vertex]
            if not demand[sink]:
                del demand[sink]
        return tuple((index, *bounds[index], anchor[index] + delta)
                     for index, delta in sorted(corrections.items()) if delta)


class Overlay:
    def __init__(self, original, changed):
        self.original = original
        self.changed = changed

    def __len__(self):
        return len(self.original)

    def __getitem__(self, index):
        return self.changed.get(index, self.original[index])


def repair_receipt(planner, state, margin_changes, interval_changes):
    """Clip only newly out-of-bounds witness cells, then repair signed margins."""
    if not interval_changes:
        return planner.plan(state.bounds, state.anchor, margin_changes)
    bounds, anchor = {}, {}
    residual_margin = defaultdict(int, margin_changes)
    for index, lo, hi in interval_changes:
        if (type(index) is not int or not 0 <= index < len(state.edges) or index in bounds
                or type(lo) is not int or type(hi) is not int or not 0 <= lo <= hi):
            raise ValueError("invalid or repeated interval change")
        bounds[index] = lo, hi
        old = state.anchor[index]
        clipped = min(hi, max(lo, old))
        anchor[index] = clipped
        tail, head = state.edges[index]
        residual_margin[tail] -= clipped - old
        residual_margin[head] += clipped - old
    patch = {index: (index, *bounds[index], value) for index, value in anchor.items()}
    corrections = planner.plan(Overlay(state.bounds, bounds), Overlay(state.anchor, anchor),
                               {vertex: delta for vertex, delta in residual_margin.items() if delta})
    patch.update((row[0], row) for row in corrections)
    return tuple(patch.values())

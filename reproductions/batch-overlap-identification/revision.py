"""Retain exactness, while current cell values follow checked sparse changes."""

from collections import defaultdict

from batch import checked_residual, fixed_mask


class RetainedMask:
    """Consume a complete, ordered writer feed for one fixed allowed support."""

    def __init__(self, revision, edges, bounds, margins, anchor, classifier=fixed_mask):
        self.edges = tuple(edges)
        self.bounds = list(bounds)
        self.margins = list(margins)
        self.anchor = list(anchor)
        self.revision = revision
        self.classifier = classifier
        graph = checked_residual(len(margins), self.edges, bounds, margins, anchor)
        self.mask = classifier(graph)

    def answer(self, revision, target):
        if revision != self.revision:
            raise ValueError("stale or unknown revision")
        if type(target) is not int or not 0 <= target < len(self.edges):
            raise ValueError("unknown target cell")
        return self.anchor[target] if self.mask[target] else None

    def advance(self, revision, changes, margin_changes):
        """Check all named changes before changing the live receiver state."""
        if type(revision) is not int or revision != self.revision + 1:
            raise ValueError("nonconsecutive writer revision")
        pending = {}
        implied_margins = defaultdict(int)
        active_changed = False
        for index, lo, hi, value in changes:
            if type(index) is not int or not 0 <= index < len(self.edges) or index in pending:
                raise ValueError("invalid or repeated changed cell")
            if any(type(number) is not int for number in (lo, hi, value)) or not 0 <= lo <= value <= hi:
                raise ValueError("changed cell has no valid bounded witness")
            old_lo, old_hi = self.bounds[index]
            old_value = self.anchor[index]
            old_moves = old_value < old_hi, old_value > old_lo
            new_moves = value < hi, value > lo
            active_changed |= old_moves != new_moves
            tail, head = self.edges[index]
            implied_margins[tail] += value - old_value
            implied_margins[head] -= value - old_value
            pending[index] = (lo, hi, value)
        if any(type(key) is not int or type(value) is not int for key, value in margin_changes.items()):
            raise ValueError("invalid margin change")
        if {key: value for key, value in implied_margins.items() if value} != margin_changes:
            raise ValueError("changed witness disagrees with current margin changes")

        if active_changed:
            bounds, anchor, margins = self.bounds.copy(), self.anchor.copy(), self.margins.copy()
            apply_changes(bounds, anchor, margins, pending, margin_changes)
            graph = checked_residual(len(margins), self.edges, bounds, margins, anchor)
            mask = self.classifier(graph)
            self.bounds, self.anchor, self.margins, self.mask = bounds, anchor, margins, mask
        else:
            apply_changes(self.bounds, self.anchor, self.margins, pending, margin_changes)
        self.revision = revision
        return active_changed


def apply_changes(bounds, anchor, margins, pending, margin_changes):
    for index, (lo, hi, value) in pending.items():
        bounds[index] = lo, hi
        anchor[index] = value
    for vertex, delta in margin_changes.items():
        margins[vertex] += delta

"""Replay exact controls without timing or local source data."""

from partition_transfer import ENGINES, Snapshot, exhaustive, verify_rebind


def witness_order_drift():
    query = ("x", "y")
    a = Snapshot((5,9), {"x": (9,5), "y": (5,9)})
    b = Snapshot((5,9), {"x": (5,9), "y": (5,9)})
    for method in ENGINES:
        old = method(a)
        fresh = method(b)
        expected = old.query(a.token, query)
        current = fresh.query(b.token, query)
        assert expected[:3] == current[:3] and expected[3] == [9,9] and current[3] == [5,5]
        try:
            fresh.query(a.token, query)
        except PermissionError:
            pass
        else:
            raise AssertionError("prior witness scope accepted")
    return "equal counts with changed ordered witness"


if __name__ == "__main__":
    print(f"{exhaustive()} exhaustive exact queries; {verify_rebind()}; {witness_order_drift()}.")

"""Record the original acquisition's scope without changing its compiler."""

from collections import Counter
from functools import wraps
import json
from pathlib import Path

import build_closure
import dispatch
import fragments

learn_all = build_closure.learn_all
emit = build_closure.emit
possible = dispatch.possible
work = Counter()


def learn_with_receipt():
    law, receipt = learn_all()
    Path("learning.json").write_text(json.dumps(receipt))
    return law, receipt


def emit_with_itineraries(path, recipes, exposure_words, law):
    emit(path, recipes, exposure_words, law)
    order = sorted(recipes, key=lambda recipe: (recipe.shape[0], -recipe.length))
    lines = ["const ITINERARIES: &[&[(usize, usize)]] = &["]
    lines.extend(f"    &{list(recipe.shape)}," for recipe in order)
    lines.append("];")
    (path / "itineraries.rs").write_text("\n".join(lines) + "\n")


def count_calls(module, names):
    for name in names:
        original = getattr(module, name)

        @wraps(original)
        def counted(*args, original=original, name=name, **kwargs):
            work[name] += 1
            return original(*args, **kwargs)

        setattr(module, name, counted)


def count_feasibility(inequalities, *args):
    work["commandRecipeFeasibilityChecks"] += 1

    def counted():
        for inequality in inequalities:
            work["inequalityEvaluations"] += 1
            yield inequality

    return possible(counted(), *args)


build_closure.learn_all = learn_with_receipt
build_closure.emit = emit_with_itineraries
count_calls(fragments, ("atomic", "compose", "lower", "validate_example", "verify_energy"))
count_calls(build_closure, ("grade_domain_and_ledger", "compile_motion", "emit_ledger", "emit_dispatch"))
dispatch.possible = count_feasibility
build_closure.main()
Path("acquisition-work.json").write_text(json.dumps(dict(sorted(work.items()))))

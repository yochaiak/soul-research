"""Build SOUL programs for unobserved itineraries from certified short fragments."""

import json
from pathlib import Path
from time import perf_counter_ns

from build import LIMITS, compile_motion, emit_ledger
from build_parameterized import emit
from fragments import discover, exposed_fragments
from dispatch import emit_dispatch
from verify import grade_domain_and_ledger, learn_all
from verify_chain import SCALE, rows


def main():
    law,observations = learn_all()
    grade_domain_and_ledger(law)
    path = Path.cwd()
    compile_motion(law,observations,path)
    emit_ledger(path,axes=(law.first,law.second),cuts=law.cuts,polynomials=law.polynomials,
                flags=law.event_flags,invariant=law.energy_invariant,limits=LIMITS,
                scope=1,command_limit=16,resident_bound=2*SCALE,feature_gain=1)
    start = perf_counter_ns()
    atoms,pairs,observed,words = exposed_fragments(law,rows('exposure.csv'))
    exposure_ns = perf_counter_ns()-start
    start = perf_counter_ns()
    with Path('pilot-commands.txt').open() as pilot:
        recipes,receipt = discover(law,pairs,map(int,pilot),observed)
    discovery_ns = perf_counter_ns()-start
    assert recipes and all(program.shape not in observed for program in recipes)
    start = perf_counter_ns()
    emit(path,recipes,words,law)
    emitted_ns = perf_counter_ns()-start
    start=perf_counter_ns()
    dispatch=emit_dispatch(path,recipes)
    indexed_ns=perf_counter_ns()-start
    print(json.dumps(dict(learnedAtoms=len(atoms),certifiedPairFragments=len(pairs),
                          observedLongSignaturesExcluded=len(observed),nativeReadoutsInCompositionPilot=0,
                          emittedUnobservedSignatures=len(recipes),
                          emittedLengths={n:sum(r.length==n for r in recipes) for n in (4,6)},
                          discovery=receipt,fragmentExposureLocalNs=exposure_ns,dispatch=dispatch,
                          algebraicDiscoveryLocalNs=discovery_ns,
                          rustSerializationLocalNs=emitted_ns,dispatchConstructionLocalNs=indexed_ns),indent=2))


if __name__=='__main__':
    main()

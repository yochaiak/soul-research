"""Transfer the full acquired Context law to a calibrated Boolean Scope."""

import argparse
from fractions import Fraction
import json
from math import ceil
from pathlib import Path
import shutil
import subprocess
import tempfile

from build import emit_ledger
from ledger import Polynomial
from replay import binary, calibration_receipts, compile_chain, portable_source, SCOPE_IDENTIFIER
from transport import calibrate
from scope_inquiry import resolve_flags
from verify import grade_domain_and_ledger, learn_all
from verify_chain import DOMAIN

HERE = Path(__file__).resolve().parent


def physical_ledger(law):
    # Each p factor contributes one already acquired command gain. Substitution
    # leaves the homogeneous energy laws in raw physical coordinates.
    output = []
    for i,poly in enumerate(law.polynomials):
        terms = []
        for powers,value in poly.terms:
            assert len(powers)==(2 if i<4 else 0)
            coefficient = Fraction(value,law.first[0]**powers.count(0))
            assert coefficient.denominator==1
            terms.append((powers,int(coefficient)))
        output.append(Polynomial(tuple(terms)))
    return tuple(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--research',type=Path,required=True)
    parser.add_argument('--archive',type=Path,required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='scope-full-') as loc:
        work = Path(loc)
        runtime = portable_source(args.archive,work)
        observer = binary(runtime,HERE/'trace.rs',work/'observe-context')
        trace = work/'source.csv'
        with trace.open('w') as stream:
            subprocess.run([observer,'290218785','512'],stdout=stream,check=True)
        source,acquisition = learn_all(trace)
        grade_domain_and_ledger(source)
        model = (source.first,source.second,source.contact,DOMAIN)
        target_source = args.research/'soul-scope-transport/target_trace.rs'
        target = binary(runtime,target_source,work/'observe-scope')
        receipts = calibration_receipts(target)
        calibration = calibrate(receipts,*model)
        axes,bound = compile_chain(work,model,calibration,receipts,args.research)
        fields = physical_ledger(source)
        event_reader = binary(runtime,HERE/'scope_events.rs',work/'observe-boundary')
        flags,inquiries,planned = resolve_flags(event_reader,source,calibration,axes)
        with (work/'inquiry_prefixes.rs').open('w') as target:
            prefixes = ', '.join(json.dumps(row['selectedPrefix']) for row in inquiries)
            print(f'const INQUIRY_PREFIXES: &[&str] = &[{prefixes}];',file=target)
        gain = calibration.orientation*calibration.drive
        endpoints = (-DOMAIN,*source.cuts,DOMAIN)
        target_transfer_bound = ceil(calibration.scale*max(abs(source.contact(x)) for x in endpoints))
        record = emit_ledger(work,axes=axes,cuts=tuple(calibration.scale*k for k in source.cuts),
                             polynomials=fields,flags=source.event_flags,invariant=source.energy_invariant,
                             limits=(abs(gain),int(bound),int(bound),target_transfer_bound,target_transfer_bound),
                             scope=SCOPE_IDENTIFIER,command_limit=1,resident_bound=abs(gain),
                             feature_gain=gain,boundary_labels=flags)
        for name in ('scope_verify.rs','machine.rs'):
            shutil.copy2(HERE/name,work/name)
        runner = binary(runtime,work/'scope_verify.rs',work/'verify')
        verified = json.loads(subprocess.check_output([runner],text=True))
        print(json.dumps(dict(sourceAcquisition=acquisition,targetRatio=str(calibration.scale),
                              targetMotionCalibrationPushes=len(calibration.prefix),targetEnergyLawCoefficientsFitted=0,
                              eventBoundaryInquiries=inquiries,modelPushesToFindInquiries=planned,
                              scopeArithmetic=record,verified=verified),indent=2))


if __name__ == '__main__':
    main()

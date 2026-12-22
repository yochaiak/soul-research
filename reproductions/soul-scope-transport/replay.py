"""Reacquire a Context operator, migrate its units to Scope, and close the binary domain."""

import argparse
import csv
from fractions import Fraction as Q
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
from time import perf_counter_ns
from types import SimpleNamespace


HERE = Path(__file__).resolve().parent
CALIBRATION_COMMANDS = '+-++-'
SCOPE_IDENTIFIER = 2


def portable_source(archive, work):
    root = 'souldex/vendor/soul-runtime/src/'
    with tarfile.open(archive) as source:
        for entry in source.getmembers():
            if entry.name.startswith(root) and entry.isfile():
                relative = Path(entry.name).relative_to(root)
                assert '..' not in relative.parts
                output = work / 'native-source' / relative
                output.parent.mkdir(parents=True,exist_ok=True)
                with source.extractfile(entry) as payload:
                    output.write_bytes(payload.read())
    native = work/'libsoul_runtime.rlib'
    subprocess.run(['rustc','--edition=2021','--crate-type=rlib','--crate-name=soul_runtime',
                    '-O',work/'native-source/lib.rs','-o',native],check=True)
    return native


def binary(native, path, target):
    subprocess.run(['rustc','--edition=2021','-O','--extern',f'soul_runtime={native}',
                    path,'-o',target],check=True)
    return target


def calibration_receipts(observer):
    output = subprocess.check_output([observer,CALIBRATION_COMMANDS],text=True)
    return [tuple(map(int,row)) for row in csv.reader(output.splitlines())]


def refusal_certificate(calibrate, receipts, model):
    def refused(rows, kind):
        try:
            calibrate(rows,*model)
        except ValueError as error:
            assert kind in str(error)
            return True
        raise AssertionError('the calibration must withhold an unsupported scale')
    first = receipts[0]
    impossible = first[:4]+(10*first[4],)+first[5:]
    return dict(
        incompletePrefixRefused=refused(receipts[:-1],'ambiguous'),
        nonSquareSupplyRefused=refused([first[:-1]+(first[-1]+1,)],'amplitude'),
        inconsistentContactRefused=refused([impossible],'no scale'),
        discontinuousReceiptsRefused=refused([first, (receipts[1][0],0,*receipts[1][2:])],'invalid target'),
    )


def compile_chain(work, source, calibration, receipts, research):
    from lattice import compile_operator
    from projected import project
    from run import rust_table
    from transport import transported_procedure

    first,second,procedure,domain = source
    ratio = calibration.scale
    gain = calibration.orientation*calibration.drive
    axes = (gain,*first[1:]),(gain,*second[1:])
    samples = {}
    quarter_grid = transported_procedure(procedure, ratio)
    for command,a,b,index,delta_a,delta_b,_ in receipts[:len(calibration.prefix)]:
        state = command,a,b,index
        for x,y in ((project(axes[0],state),delta_a),(project(axes[1],(*state,delta_a)),delta_b)):
            assert x%4==0 and quarter_grid(x//4)==y
            samples[x//4] = y
    regions = len(procedure.hinges)+1
    bound = domain*ratio
    assert 2*calibration.drive<=bound and bound.denominator==1 and int(bound)%4==0
    learned = SimpleNamespace(operator=quarter_grid,low=-int(bound)//4,high=int(bound)//4,
                              pieces_required=regions,samples=samples)
    program = compile_operator(learned,piece_limit=regions,input_shift=2,scope=SCOPE_IDENTIFIER)
    rust_table(work,[program])
    with (work/'coordinates.rs').open('w') as target:
        print(f'const SCOPE_IDENTIFIER: u64 = {SCOPE_IDENTIFIER};',file=target)
        print(f'const DRIVE: i64 = {calibration.drive};',file=target)
        for i,(axis,name) in enumerate(zip(axes,('FIRST_AXIS','SECOND_AXIS'),strict=True)):
            print(f'const {name}: [i64; {len(axis)}] = {list(axis)};',file=target)
        prefix = calibration.prefix
        print(f'const CALIBRATION_PREFIX: [i64; {len(prefix)}] = {list(prefix)};',file=target)
    shutil.copyfile(research/'soul-lattice-execution/operator.rs',work/'operator.rs')
    shutil.copyfile(HERE/'verify_native.rs',work/'verify_native.rs')
    return axes,bound


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--research',type=Path,required=True,help='published reproductions directory')
    parser.add_argument('--archive',type=Path,required=True,help='published Desktop 0.73.0 source package')
    args = parser.parse_args()
    research = args.research.resolve(strict=True)
    # Each component comes from the previous published SOUL record.
    sys.path[:0] = [str(research / name) for name in
                   ('soul-lattice-execution','soul-composed-contacts','soul-dynamic-hinges')]
    from verify_chain import DOMAIN, grade_domain, learn, rows
    from transport import calibrate

    with tempfile.TemporaryDirectory(dir=HERE,prefix='replay-') as temporary:
        work = Path(temporary)
        native = portable_source(args.archive,work)
        observer = binary(native,research/'soul-composed-contacts/trace.rs',work/'context-observer')
        source_trace = work/'source.csv'
        with source_trace.open('w') as trace:
            subprocess.run([observer,'290218785','512'],stdout=trace,check=True)
        first,second,procedure,acquisition = learn(rows(source_trace))
        grade_domain(first,second,procedure)
        model = first,second,procedure,DOMAIN
        target = binary(native,HERE/'target_trace.rs',work/'scope-observer')
        received = calibration_receipts(target)
        start = perf_counter_ns()
        calibrated = calibrate(iter(received),*model)
        calibration_ns = perf_counter_ns() - start
        refusals = refusal_certificate(calibrate,received,model)
        relabeled = [(-r[0],*r[1:]) for r in received]
        rebinding = calibrate(relabeled,*model)
        assert rebinding.orientation == -calibrated.orientation
        assert rebinding.scale == calibrated.scale and rebinding.drive == calibrated.drive

        start = perf_counter_ns()
        axes, bound = compile_chain(work, model, calibrated, received, research)
        compiler_ns = perf_counter_ns()-start
        verifier = binary(native,work/'verify_native.rs',work/'verify')
        start = perf_counter_ns()
        evidence = json.loads(subprocess.check_output([verifier],text=True))
        verification_ns = perf_counter_ns()-start
        with args.archive.open('rb') as archive:
            digest = file_digest(archive,'sha256').hexdigest()
        print(json.dumps(dict(nativeSourceSha256=digest, acquiredContext=acquisition,
            acquiredTarget=dict(calibrationCommands=CALIBRATION_COMMANDS,
                observations=len(calibrated.prefix),contactReceipts=2*len(calibrated.prefix),
                commandPolarity=calibrated.orientation, driveMagnitude=calibrated.drive,
                scaleRatiosAfterEachObservation=calibrated.history, selectedScale=str(calibrated.scale),
                targetAxis=axes,targetAbsoluteSlipBound=int(bound), disambiguationLocalNs=calibration_ns,
                compiledLoweringLocalNs=compiler_ns, negatedCommandLabelsResolved=True, **refusals),
            verified=evidence, exhaustiveVerificationProcessNs=verification_ns),indent=2))


if __name__ == '__main__':
    main()

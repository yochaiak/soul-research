"""Ask an opaque Scope service, freeze its acquired binding, and verify held motion."""

import argparse
from fractions import Fraction as Q
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter_ns
from types import SimpleNamespace


HERE = Path(__file__).resolve().parent
SEED = 95011232
SCOPE_IDENTIFIER = 3


def read(line, count):
    row = tuple(map(int,line.split(',')))
    if len(row) != count:
        raise ValueError('invalid ordinary target receipt')
    return row


def run_target(serve, source):
    from rebind import Navigator

    episode = []
    planner_ns = observer_ns = 0
    with subprocess.Popen([serve,str(SEED)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as service:
        offered = read(service.stdout.readline(),4)
        nav = Navigator(offered[:2],offered[2:],source,2,sensor_polarity_calibrated=True)
        while (binding := nav.binding()) is None:
            started = perf_counter_ns()
            route,plan = nav.route()
            planner_ns += perf_counter_ns()-started
            if route is None:
                raise ValueError('opaque target is still ambiguous')
            label = route[0]
            begin = perf_counter_ns()
            service.stdin.write(f'{label}\n')
            service.stdin.flush()
            row = read(service.stdout.readline(),4)
            observer_ns += perf_counter_ns()-begin
            assert row[0]==label
            nav.observe(*row)
            episode.append(dict(issuedOpaqueLabel=label,plannedWord=route,publicSensors=row[1:3],
                                publicSupply=row[3],remainingSupport=nav.status(),scaleAndRoleSupport=nav.domains(),**plan))
        service.stdin.close()
        assert service.wait(timeout=5)==0
    role,scale = binding
    return nav,role,scale,episode,planner_ns,observer_ns


def gauge_certificate(nav, source):
    from rebind import Navigator
    from transport import source_cells

    first,second,law,bound = source
    cells = tuple(source_cells(law,bound))
    for (lo,hi,left),(other_lo,other_hi,right) in zip(cells,reversed(cells),strict=True):
        assert lo==-other_hi and hi==-other_lo
        assert left.slope==right.slope and left.offset==-right.offset
    assert law(0)==0
    assert first==(first[0],-1,0,0) and second==(first[0],0,-1,0,-1)
    try:
        Navigator(nav.affordance,nav.offsets,source,2,sensor_polarity_calibrated=False)
    except ValueError as refusal:
        assert 'orientation gauge' in str(refusal)
    else:
        raise AssertionError('an unsigned sensor basis cannot bind physical orientation')
    return dict(oddLearnedSourceCells=len(cells),unboundSensorSignsRefused=True,
                equalEnergyUnderSimultaneousSignInversion=True)


def freeze(work, source_rows, source, acquisition, nav, role, scale, episode, research):
    from lattice import compile_operator
    from projected import project
    from run import rust_table
    from transport import transported_procedure

    first,second,law,bound = source
    learned = transported_procedure(law,scale)
    evidence = {}
    for i,row in enumerate(source_rows):
        if i>=acquisition['firstObservedPushes']:
            break
        # These are transformed SOURCE receipts. No hidden target state has
        # entered the proof or any learned contact coefficient.
        coordinate = scale*project(first,row[:4])
        if coordinate.denominator==1 and int(coordinate)%4==0:
            evidence[int(coordinate)//4] = scale*row[4]
    assert len(evidence)>=3 and all(learned(x)==y for x,y in evidence.items())
    coverage = scale*bound
    assert coverage.denominator==1 and int(coverage)%4==0 and 2*nav.gain <= coverage
    count = len(learned.hinges)+1
    chart = SimpleNamespace(operator=learned,low=-int(coverage)//4,high=int(coverage)//4,
                            pieces_required=count,samples=evidence)
    program = compile_operator(chart,piece_limit=count,input_shift=2,scope=SCOPE_IDENTIFIER)
    rust_table(work,[program])
    axes = (role.sign*nav.gain,*first[1:]),(role.sign*nav.gain,*second[1:])
    with (work/'frozen.rs').open('w') as target:
        print(f'const SCOPE_IDENTIFIER: u64 = {SCOPE_IDENTIFIER};',file=target)
        print(f'const DRIVE: i64 = {nav.gain};',file=target)
        vectors = (('LEARNED_LABELS','i64',nav.affordance),('LEARNED_AXES','usize',role.axes),
                   ('LEARNED_LAGS','usize',role.delays),('LEARNED_OFFSETS','i64',nav.offsets),
                   ('FIRST_AXIS','i64',axes[0]),('SECOND_AXIS','i64',axes[1]),
                   ('CALIBRATION_PREFIX','i64',[step['issuedOpaqueLabel'] for step in episode]))
        for name,kind,values in vectors:
            print(f'const {name}: [{kind}; {len(values)}] = {list(values)};',file=target)
    for file in ('verify.rs','adapter.rs'):
        shutil.copyfile(HERE/file,work/file)
    shutil.copyfile(research/'soul-lattice-execution/operator.rs',work/'operator.rs')
    return axes,len(evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--research',type=Path,required=True)
    parser.add_argument('--archive',type=Path,required=True)
    args = parser.parse_args()
    research = args.research.resolve(strict=True)
    sys.path[:0] = [str(research/name) for name in ('soul-active-identification','soul-scope-transport',
                   'soul-lattice-execution','soul-composed-contacts','soul-dynamic-hinges')]
    from replay import binary,portable_source
    from verify_chain import DOMAIN,grade_domain,learn,rows

    with tempfile.TemporaryDirectory(dir=HERE,prefix='rebinding-') as directory:
        work = Path(directory)
        native = portable_source(args.archive,work)
        trace = binary(native,research/'soul-composed-contacts/trace.rs',work/'context')
        csv_path=work/'observed-source.csv'
        with csv_path.open('w') as record:
            subprocess.run([trace,'290218785','512'],check=True,stdout=record)
        first,second,law,acquisition = learn(rows(csv_path))
        grade_domain(first,second,law)
        source = first,second,law,DOMAIN
        serve=binary(native,HERE/'serve.rs',work/'serve')
        nav,role,scale,episode,planner_ns,observer_ns=run_target(serve,source)
        assert any(step['remainingSupport'][0]>1 for step in episode)
        assert any(step['remainingSupport'][1]>0 for step in episode)
        gauge=gauge_certificate(nav,source)
        axes,transported_sources=freeze(work,rows(csv_path),source,acquisition,nav,role,scale,episode,research)
        verify = work/'verify'
        subprocess.run(['rustc','--edition=2021','-O','--cfg','verify_hidden_state',
                        '--extern',f'soul_runtime={native}',work/'verify.rs','-o',verify],
                       check=True)
        held=json.loads(subprocess.check_output([verify,str(SEED)],text=True))
        with args.archive.open('rb') as archive:
            digest=file_digest(archive,'sha256').hexdigest()
        print(json.dumps(dict(nativeSourceSha256=digest, source=acquisition,
            target=dict(adapterFixtureSeed=SEED,advertisedOpaqueLabels=nav.affordance,
                        sensorOffsetsFromIdle=nav.offsets,receiverAxes=role.axes,receiverLags=role.delays,
                        firstAdvertisedLabelIsPositive=role.sign<0,bindingSign=role.sign,
                        driveMagnitude=nav.gain,scaleRatio=str(scale),compiledAxes=axes,
                        acquisitionPushes=len(episode),preCalibrationPrefixesWithheld=len(episode)-1,
                        sourceEvidenceAnchorsTransported=transported_sources,
                        probePlanningLocalNs=planner_ns,nativeReceiptLocalNs=observer_ns,episode=episode),
            refused=gauge,verified=held),indent=2))


if __name__=='__main__':
    main()

"""Acquire certified signed laws and verify their native integer programs."""

import argparse
import csv
from fractions import Fraction as F
import importlib.util
from hashlib import file_digest
import json
import platform
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from time import perf_counter_ns

from lattice import MAX, MIN, compile_operator

HERE = Path(__file__).resolve().parent


def load_soul(study):
    source = importlib.util.spec_from_file_location('acquired_soul', study / 'soul.py')
    module = importlib.util.module_from_spec(source)
    sys.modules[source.name] = module
    source.loader.exec_module(module)
    return module.SoulLaw


def observe(soul, authority, cap):
    observations = 0
    while (x := soul.inquire()) is not None:
        soul.observe(x, authority(x))
        observations += 1
        if soul.operator is not None and soul.pieces_required == cap:
            return observations
    raise RuntimeError('the authored demonstration did not supply a complete law')


def authored(m, b, hinges):
    def output(x):
        return F(m) * x + F(b) + sum(d * max(0, x-k) for k,d in hinges)
    return output


def expected(value):
    if not MIN <= value <= MAX:
        return 'overflow'
    if value.denominator != 1:
        return 'nonintegral'
    return str(int(value))


def shape(module, name, low, high, scope, slope, offset, hinges=(), probes=()):
    start = perf_counter_ns()
    authority = authored(slope, offset, hinges)
    soul = module(low, high)
    observations = observe(soul, authority, len(hinges)+1)
    acquired_ns = perf_counter_ns() - start
    assert tuple(soul.operator.hinges) == hinges
    start = perf_counter_ns()
    result = compile_operator(soul, piece_limit=len(hinges)+1, input_shift=0, scope=scope)
    compile_ns = perf_counter_ns() - start
    if high-low <= 1024:
        probes = (*probes, *range(low,high+1))
    else:
        # Sample the entire signed domain, plus authored edge and exact lattice coordinates.
        rng = random.Random(3001+scope)
        probes = (*probes, *(rng.randrange(low,high+1) for _ in range(1536)))
    cases = [(scope, x, expected(authority(x))) for x in probes]
    if low > MIN:
        cases.append((scope, low-1, 'domain'))
    if high < MAX:
        cases.append((scope, high+1, 'domain'))
    cases.append((scope+500, low, 'scope'))
    record = dict(name=name, observations=observations, acquiredPieces=len(soul.operator.hinges)+1,
                  acquireNs=acquired_ns, lowerNs=compile_ns, emittedCells=len(result.cells))
    return record,result,cases


def native(study, archive, work, module):
    assert archive.is_file()
    with tarfile.open(archive) as source:
        member = 'souldex/vendor/soul-runtime/src/'
        paths = [entry for entry in source.getmembers() if entry.name.startswith(member)]
        assert any(entry.name == member+'lib.rs' for entry in paths)
        for entry in paths:
            if entry.isfile():
                path = work / entry.name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(source.extractfile(entry).read())
    rust = work / member / 'lib.rs'
    compiled = work / 'libsoul_runtime.rlib'
    runner = work / 'native-trace'
    subprocess.run(['rustc','--edition=2021','--crate-type=rlib','--crate-name=soul_runtime',
                    '-O',str(rust),'-o',str(compiled)], check=True)
    subprocess.run(['rustc','--edition=2021','-O','--extern',f'soul_runtime={compiled}',
                    str(study/'native_trace.rs'),'-o',str(runner)], check=True)
    start = perf_counter_ns()
    raw = subprocess.check_output([runner, '674417935', '7'], text=True)
    trace_ns = perf_counter_ns() - start
    start = perf_counter_ns()
    soul = module(-(1<<37),1<<37)
    for observations,(x,y) in enumerate(csv.reader(raw.splitlines()),1):
        soul.observe(int(x),int(y))
        if soul.operator is not None and soul.pieces_required == 7:
            break
    else:
        raise RuntimeError('missing native WEAK shape certificate')
    acquired_ns = perf_counter_ns() - start
    start = perf_counter_ns()
    program = compile_operator(soul, piece_limit=7, input_shift=2, scope=1)
    compile_ns = perf_counter_ns() - start
    held = subprocess.check_output([runner, '10507221947', '1024'], text=True)
    native_probes = [(int(x), int(y)) for x,y in csv.reader(held.splitlines())]
    novel = len({x for x,_ in native_probes if x not in soul.samples})
    cases = [(1,4*x,str(y)) for x,y in native_probes]
    # All lattice knots and adjacent representable coordinates exercise integer cell selection.
    for coordinate in (soul.low, soul.high, 0, *(cell.start for cell in program.cells)):
        for x in (coordinate-1, coordinate, coordinate+1):
            if soul.low <= x <= soul.high:
                value = soul.answer(x,piece_limit=7)
                cases.append((1,4*x,expected(value)))
    cases.extend(((1,1,'grid'), (1,-3,'grid'), (1,4*(soul.high+1),'domain'),
                  (1,4*(soul.low-1),'domain'), (51,0,'scope')))
    return dict(name='published-weak', observations=observations, distinctObserved=len(soul.samples),
                acquireNs=acquired_ns, lowerNs=compile_ns, acquisitionSourceNs=trace_ns,
                emittedAcquisitionSourceContacts=len(raw.splitlines()),
                acquiredPieces=7, emittedCells=len(program.cells),
                heldNativeContacts=len(native_probes), distinctNovelNativeCoordinates=novel),program,cases


def rust_table(work, programs):
    integer = lambda value: 'i64::MIN' if value == MIN else str(value)
    destination = work / 'tables.rs'
    with destination.open('w') as out:
        print('pub static PROGRAMS: &[Program] = &[',file=out)
        for p in programs:
            print(f'    Program {{ low: {integer(p.low)}, high: {integer(p.high)}, scope: {p.scope}, '
                  f'input_shift: {p.input_shift}, cells: &[',file=out)
            for c in p.cells:
                record = ', '.join(
                    f'{name}: {integer(value) if name in ("start", "first", "value", "step") else value}'
                    for name,value in vars(c).items())
                print('        Cell { '+record+' },',file=out)
            print('    ] },',file=out)
        print('];',file=out)


def execute(work, sets):
    rust_table(work,[program for _,program,_ in sets])
    fixtures = work / 'cases.tsv'
    fixtures.write_text(''.join(f'{i} {scope} {x} {value}\n'
                                for i,(_,_,cases) in enumerate(sets) for scope,x,value in cases))
    runner = work / 'runner'
    for file in ('operator.rs','runner.rs'):
        shutil.copyfile(HERE/file,work/file)
    subprocess.run(['rustc','--edition=2021','-O','-C','codegen-units=1',
                    work/'runner.rs','-o',runner],check=True)
    command = ['/usr/bin/time','-l'] if sys.platform == 'darwin' else []
    process = subprocess.run([*command,runner,fixtures], check=True,text=True,capture_output=True)
    receipt = json.loads(process.stdout)
    match = re.search(r'^\s*(\d+)\s+maximum resident set size',process.stderr,re.M)
    if match:
        receipt['processPeakResidentBytes'] = int(match[1])
    if sys.platform == 'darwin':
        listing = subprocess.check_output(['/usr/bin/otool','-tvV',runner],text=True)
        labels = list(re.finditer(r'^__\w+(?:Program|Cell)8evaluate\w*:$',listing,re.M))
        assert any('Program8evaluate' in label[0] for label in labels)
        code = '\n'.join(listing[label.end():].strip().split('\n_')[0] for label in labels)
        division = re.findall(r'^\w+\s+((?:u|s|i)?div\w*)\b',code,re.M)
        assert not division and not re.search(r'___(?:u|s)?div\w*',code)
        receipt['instructionAudit'] = dict(target='macOS '+platform.machine(),
                                           routine='Program::evaluate', instructions=len(code.splitlines()),
                                           divisionInstructions=len(division))
    receipt['programs'] = [dict(record, **stats) for (record,_,_),stats in zip(
        sets,receipt['programs'],strict=True)]
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,required=True)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--keep',type=Path)
    args = parser.parse_args()
    module = load_soul(args.study)
    with tempfile.TemporaryDirectory(dir=HERE,prefix='run-') as scratch:
        work = Path(scratch)
        sets = [native(args.study,args.archive,work,module)]
        histories = (
            ('four-regions',0,128,2,2,13,((19,2),(38,-3),(70,5))),
            ('six-regions',0,128,3,2,18,((10,2),(32,1),(51,-4),(77,3),(111,-1))),
            ('eight-regions',0,128,4,-1,35,((8,-1),(21,3),(39,-4),(60,2),(83,1),(101,3),(119,-5))),
            ('fractional-hinges',0,128,5,F(3,8),F(5,8),
             ((F(58,3),F(9,8)),(F(233,4),F(-9,7)),(F(666,7),F(1,3)))),
            ('binary-lattice',-63,63,6,F(3,8),F(5,8),()),
            ('empty-residue',-63,63,7,F(2,3),F(1,6),()),
            ('overflow-edges',-40,40,8,3,MAX-4,()),
            ('extreme-word-stride',-3,3,9,MAX-MIN,MIN,()),
            ('descending-overflow',-20,20,13,F(-7,6),F(6*MIN+5,6),()),
        )
        sets.extend(shape(module,*case) for case in histories)
        huge = (
            ('odd-lattice',10,3,F(1,3),(MIN, MIN+1, -8, -5, -2, 1, 4, 7, MAX)),
            ('largest-period',11,(1<<64)-1,F(-MIN,(1<<64)-1),(MIN,MIN+1,-1,0,MAX-1,MAX)),
            ('singleton-period',12,1<<66,F(1,1<<66),(MIN,-2,-1,0,MAX)),
        )
        sets.extend(shape(module,name,MIN,MAX,key,F(2 if key==10 else 1,period),b,(),probes)
                    for name,key,period,b,probes in huge)
        result=execute(work,sets)
        with args.archive.open('rb') as archive:
            result['nativeSourceSha256'] = file_digest(archive,'sha256').hexdigest()
        if args.keep:
            assert args.keep.resolve().is_relative_to(HERE)
            args.keep.mkdir(parents=True,exist_ok=True)
            for output in ('tables.rs','cases.tsv'):
                shutil.copyfile(work/output,args.keep/output)
        print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()

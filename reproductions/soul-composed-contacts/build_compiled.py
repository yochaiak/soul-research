"""Generate the Rust procedure and learned coordinates from native observations."""

from pathlib import Path
from types import SimpleNamespace

from lattice import compile_operator
from projected import project
from run import rust_table
from soul import Line, Procedure
from verify_chain import DOMAIN, grade_domain, learn, rows


def main():
    first, second, procedure, acquisition = learn(rows('discovery.csv'))
    grade_domain(first,second,procedure)
    quarter_grid = Procedure(
        Line(4*procedure.base.slope, procedure.base.offset),
        tuple((k/4,4*d) for k,d in procedure.hinges),
    )
    evidence = {}
    for i,row in enumerate(rows('discovery.csv')):
        if i>=acquisition['firstObservedPushes']:
            break
        raw = project(first,row[:4])
        assert raw%4==0
        evidence[raw//4] = row[4]
    region_count = 1 + len(procedure.hinges)
    certified = SimpleNamespace(operator=quarter_grid, low=-DOMAIN//4, high=DOMAIN//4,
                                pieces_required=region_count, samples=evidence)
    program = compile_operator(certified,piece_limit=region_count,input_shift=2,scope=1)
    rust_table(Path.cwd(),[program])
    with Path('axes.rs').open('w') as out:
        for name,axis in zip(('FIRST_AXIS','SECOND_AXIS'),(first,second),strict=True):
            vector = ', '.join(str(a) for a in axis)
            print(f'const {name}: [i64; {len(axis)}] = [{vector}];',file=out)


if __name__ == '__main__':
    main()

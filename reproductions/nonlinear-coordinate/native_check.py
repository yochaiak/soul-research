"""Check the discovered coordinate against the linked stock WEAK Context."""
from collections import defaultdict
from pathlib import Path
import json
import sys

from discover import fit_output, induct, recover_coordinates, reduced_runner


def check(path):
    panels = defaultdict(list)
    for line in Path(path).read_text().splitlines():
        label, drive, resident, output = line.split()
        panels[label].append(((int(drive),int(resident)),int(output)))
    source = panels.pop('source')
    model = induct(source)
    assert model is not None
    coordinate, output = model
    assert coordinate[1] == (1,-1)
    assert fit_output(source,coordinate) == output
    source_pairs = {p for p,_ in source}
    inferred = reduced_runner(model)
    rows = {}
    for key, observed in panels.items():
        held = [(p,value) for p,value in observed if p not in source_pairs]
        conventional = lambda p: 3*(p[0]-p[1])//4
        assert [inferred(p) for p,_ in held] == [conventional(p) for p,_ in held]
        wrong = sum(inferred(p) != value for p,value in held)
        rows[key] = {
            'observations':len(observed),
            'sourceUnseen':len(held),
            'wrongFrozen':wrong,
            'refitAbstains':induct(held) is None,
            'candidateLatentCoordinates':len(tuple(recover_coordinates(held))),
        }
    assert rows['narrow']['wrongFrozen'] == 0
    assert rows['wide']['wrongFrozen'] > 0 and rows['wide']['refitAbstains']
    return {'sourceObservations':len(source),'sourceDistinctPairs':len(source_pairs),
            'coordinate':coordinate[1],'panels':rows}


if __name__ == '__main__':
    print(json.dumps(check(sys.argv[1]),indent=2))

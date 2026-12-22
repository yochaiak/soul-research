"""Stock WEAK contact comparison on generated native Context observations."""
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
import json
import sys

from evaluate import induct


def direct(drive, resident, scale):
    slip = drive-resident
    magnitude = abs(slip)
    if 7*magnitude <= 12*scale:
        assert magnitude % 4 == 0
        amount = 3*(magnitude//4)
        if 3*magnitude > 4*scale:
            amount = 2*scale-amount
    else:
        amount = min(magnitude-scale,scale)
    return -amount if slip < 0 else amount


def check(path):
    panels = defaultdict(list)
    for line in Path(path).read_text().splitlines():
        label,drive,resident,output = line.split()
        panels[label].append(((int(drive),int(resident)),int(output)))
    trained = induct(panels.pop('source'))
    assert trained is not None
    (_,coefficients), output = trained
    assert coefficients == (1,-1) and output==(0,Fraction(3,4))
    scale = 1 << 37
    rows = {}
    for name,panel in panels.items():
        eligible = frozen_wrong = 0
        for (drive,resident),value in panel:
            conventional = direct(drive,resident,scale)
            assert conventional == value
            slip = drive-resident
            learned = 3*(slip//4)
            if 3*abs(slip) <= 4*scale:
                eligible += 1
                assert learned == value
            frozen_wrong += learned != value
        rows[name] = {'contacts':len(panel), 'exactLinearEligible':eligible,
                      'directFallbacks':len(panel)-eligible,
                      'wrongWithoutGuard':frozen_wrong}
    return rows


if __name__ == '__main__':
    print(json.dumps(check(sys.argv[1]),indent=2))

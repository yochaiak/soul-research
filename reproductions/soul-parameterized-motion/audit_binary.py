"""Record arm64 Mach-O text spans attributable to the generated recipe symbols."""

from bisect import bisect_right
import json
from pathlib import Path
import re
import subprocess
import sys


def main():
    binary = Path(sys.argv[1]).resolve(strict=True)
    report = subprocess.check_output(['/usr/bin/nm','-n',binary],text=True)
    text = [(int(a,16),sym) for a,sym in re.findall(r'^([\da-f]+) [tT] (\S+)$',report,re.M)]
    addresses = sorted({a for a,_ in text})
    recipes = [(a,sym) for a,sym in text if re.search(r'fused_[0-9]+$',sym)]
    seen = {a for a,_ in recipes}
    assert len(recipes)==len(seen)==48
    spans = [addresses[bisect_right(addresses,a)]-a for a in seen]
    print(json.dumps(dict(recipeSymbols=len(recipes),estimatedTextSpanBytes=sum(spans),
                          largestEstimatedRecipeSpanBytes=max(spans),completeBinaryBytes=binary.stat().st_size),indent=2))


if __name__=='__main__':
    main()

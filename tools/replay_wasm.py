"""Compare the path-remapped WebAssembly module to every archived native prediction."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from panel_math import prepare, check
from verify_browser import CANDIDATE_WASM

ROOT = Path(__file__).resolve().parents[1]


def main():
    wasm = ROOT/'artifacts/soul_wasm.wasm'
    check(sha256(wasm.read_bytes()).hexdigest()==CANDIDATE_WASM,'unknown Wasm')
    examples, expected = [], []
    for folder, count in [('transfer/formal-01',296),('budget/formal',256)]:
        records = (ROOT/'studies'/folder/'trials.jsonl').read_text().splitlines()
        check(len(records)==count,'missing trial')
        for row in records:
            case=json.loads(row)
            primary='history_seed' in case
            _,direction,index=case['id'][:3]
            hist=prepare(case.get('history_seed',case.get('h')),direction,index)[0]
            obs=case.get('observations',case.get('obs'))
            # Only source examples and visible measurements go to the adapter.
            examples.append([hist if primary else hist[:2],obs])
            expected.append((case['id'],case.get('exports',case.get('packets')),case['predictions']))
    output=subprocess.check_output(['node','tools/replay_wasm.mjs'],input=json.dumps(examples),
                                   cwd=ROOT,text=True)
    actual=json.loads(output)
    check(len(actual)==len(examples),'missing output')
    statuses=0
    for (ident,profiles,arms),(received,result) in zip(expected,actual):
        check(received==profiles,('packet',ident))
        names={'donor','imported','cold','original'}
        if len(profiles)==3:
            names.update(['unrelated','clean_copy','restored','replaced','reimported','conflict'])
        check(set(result)==names,('missing arm',ident))
        for k in names:
            check(arms[k]==result[k],(ident,k))
            statuses+=128
    print('Matched',len(actual),'native trials and',statuses,'row statuses, all profiles and ranks.')

if __name__=='__main__':
    main()

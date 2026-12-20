"""Post-hoc reanalysis of the fixed 64- and 32-observation receipts. No fresh draws.

Run python3.11 -B audit.py. With --check, verify the saved JSON.
No learner, target generator or native study source is modified.
"""
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[2]
sys.dont_write_bytecode = True

# Bind the replay to precisely the stored inputs before importing the generator.
INPUTS = {
    "studies/transfer/freeze-01/freeze.json": "147beb4d155d117ce8004e6d5af5a98579ed75f1dce48792a63aa62641a91382",
    "studies/transfer/formal-01/receipt.json": "73c12e24e9f8f8b0aeb951fda366d5f5fc289be2818e6333e9551746a8fecb8e",
    "studies/budget/registration.json": "4770de7f2413b3c4f10e443c25dac4b9119eba263a097cb377ed51cffedf2b8b",
    "studies/budget/formal/trials.jsonl": "6b744ba099d181d1ceece191b5d3a745cf318fa40648eae308e2323442d13af4",
    "studies/budget/formal/summary.json": "4273ad8e19b535d0c9a7e45ba86ff28d810e8cdb18dec206a7f519a5900a66d5",
    "tools/panel_math.py": "7aa6c43717262772c0d013b7deaf5bc3bd8a0fc92c9df825fc3246a68d3662d6",
}


def require(test, why):
    if not test:
        raise ValueError(why)


for path, expected in INPUTS.items():
    require(sha256((RESEARCH/path).read_bytes()).hexdigest() == expected, path)
sys.path.insert(0, str(RESEARCH/"tools"))
from panel_math import prepare, challenge, ordinary  # noqa: E402


PAIR, TRIPLE = 6, 10
SINGLETONS = [1 << i for i in range(7)]
PAIRS = list(combinations(SINGLETONS, 2))
PROBES = [0] + SINGLETONS + [a | b for a,b in PAIRS]
require(len(set(PROBES)) == 29, "probe set")


def detector(samples):
    """Second finite differences at zero. This functions only under the family promise."""
    require(list(samples) == PROBES, "unexpected learner input")
    effects = [samples[0] ^ samples[i] ^ samples[j] ^ samples[i|j] for i,j in PAIRS]
    return PAIR if any(effects) else TRIPLE


def profile(table):
    # Recover the unique multilinear expansion by forward substitution. Each
    # proper-subset coefficient has already been solved. Check every input.
    active = []
    mask = 0
    for x,y in enumerate(table):
        if (sum(x & t == t for t in active) % 2) != int(y):
            active.append(x)
            if x:
                mask |= 1 << x.bit_count()
    require(all(int(y) == sum(x & t == t for t in active) % 2 for x,y in enumerate(table)),
            "history reconstruction")
    return mask


def learn(group):
    masks = [profile(table) for table in group]
    short = [detector({x:int(table[x]) for x in PROBES}) for table in group]
    aggregate = 0
    for mask in masks:
        aggregate |= mask
    require(len(group) == 9 and masks == [aggregate]*9 and masks == short, "history equivalence")
    return aggregate, masks[0], short[0]


def grade(prediction, hidden, target):
    status = prediction[1]
    correct = sum(status[x] == target[x] for x in hidden)
    unknown = sum(status[x] == '?' for x in hidden)
    return [int(correct == len(hidden)), correct, len(hidden)-correct-unknown, unknown]


def audit(c, budget):
    larger = budget == 64
    direction, idx = c['id'][1:3]
    kind = c['id'][3] if larger else 'primary'
    groups, used, rejects, d = prepare(c['history_seed' if larger else 'h'], direction, idx)
    donor, first, short = learn(groups[0])
    own, _, own_short = learn(groups[1])
    # This policy consumes only the recipient. The experimental design promises
    # the other class, so the complementary family follows without donor access.
    complementary = {PAIR:TRIPLE, TRIPLE:PAIR}[own_short]
    packets = c['exports' if larger else 'packets']
    require(packets[:2] == [bytes([1,7,9,m]).hex() for m in (donor,own)], "source packets")
    require(donor == complementary and own != donor, "complement")
    target, rows, redraws = challenge(c['target_seed' if larger else 't'], d, kind, used)
    rows = rows[:budget]
    obs = [[x,int(target[x])] for x in rows]
    require(obs == c['observations' if larger else 'obs'], "measured values and order")
    if larger:
        require((c['history_rejects'],c['target_rejects']) == (rejects,redraws), "rejections")
    else:
        require(c['rejected'] == rejects+redraws, "rejections")
    hidden = sorted(set(range(128))-set(rows))
    require(len(hidden) == 128-budget, "observation count")

    # Compute both scopes without the imported packet, index, direction or task label.
    # Cache by scope only. The point of the audit is equality of abstractions.
    def fit(*masks):
        return list(ordinary(obs,masks))
    fits = {m:fit(m) for m in (PAIR,TRIPLE)}
    pair_first = fits[PAIR] if fits[PAIR][0] else fits[TRIPLE]
    public = fit(PAIR, TRIPLE)
    predictions = {
        'imported':c['predictions']['imported'],
        'donor_one_panel':fits[first],
        'donor_29_labels':fits[short],
        'own_29_labels_complement':fits[complementary],
        'ordinary_same_profile':fits[int(packets[0][-2:],16)],
        'ordinary_public':public,
        'ordinary_pair_first':pair_first,
        'original':fits[own],
        'cold':fit(254)
    }
    # Verify every stored rank and status, including observed settings and any
    # no-survivor branch. The score below uses only the unobserved settings.
    imported = predictions['imported']
    for name in ('donor_one_panel','donor_29_labels','own_29_labels_complement','ordinary_same_profile'):
        require(predictions[name] == imported, 'status/rank mismatch '+name)
    saved = dict(imported=imported, donor=imported, original=fits[own], cold=predictions['cold'],
                 same_profile=predictions['ordinary_same_profile'])
    saved['public_families' if larger else 'public'] = public
    if larger:
        require(profile(groups[2][0]) == 18 and packets[2] == '01070912', "unrelated source")
        other = fit(18)
        saved.update(clean_copy=imported, reimported=imported, restored=fits[own],
                     learned_profile=imported, unrelated=other, replaced=other, conflict=fit(donor,own))
    for name,value in saved.items():
        require(c['predictions'][name] == value and
                c['scores'][name] == grade(value,hidden,target), 'stored control '+name)
    return dict(id=c['id'], scope='pairs' if donor==PAIR else 'triples',
                both=len(public[0])==2, alternative_rank=fits[own][0],
                equal={k:v==imported for k,v in predictions.items()},
                scores={k:grade(v,hidden,target) for k,v in predictions.items()})


def summarize(cases):
    methods=cases[0]['scores']
    totals={k:[sum(col) for col in zip(*(c['scores'][k] for c in cases))] for k in methods}
    def cross(k):
        differences=[c['scores']['imported'][0]-c['scores'][k][0] for c in cases]
        return dict(import_wins=differences.count(1),ties=differences.count(0),
                    import_losses=differences.count(-1),
                    same_status_and_rank=sum(c['equal'][k] for c in cases),
                    panels_with_wrong_labels=sum(c['scores'][k][2]>0 for c in cases))
    gains=[c for c in cases if c['scores']['imported'][0]>c['scores']['ordinary_public'][0]]
    return dict(cases=len(cases), donor_and_recipient_panels_rechecked=18*len(cases),
                both_survive=sum(c['both'] for c in cases),
                additional_solves_with_both_surviving=sum(c['both'] for c in gains),
                other_family_rank_in_additional_solves=dict(Counter(str(c['alternative_rank']) for c in gains)),
                totals=totals,comparisons={k:cross(k) for k in methods})


def main():
    def read(path):
        return (RESEARCH/'studies'/path).read_text(encoding='utf-8')
    primary=json.loads(read('transfer/formal-01/receipt.json'))
    registration=json.loads(read('budget/registration.json'))
    secondary=json.loads(read('budget/formal/summary.json'))
    require(primary['revision']==registration['primary']['revision']==
            json.loads(read('transfer/freeze-01/freeze.json'))['revision'], "shared frozen inventory")
    require(primary['revision']['soul-research/tools/panel_math.py']==INPUTS['tools/panel_math.py'],
            "generator provenance")
    require(primary['freeze']==INPUTS['studies/transfer/freeze-01/freeze.json'] and
            secondary['manifest']==INPUTS['studies/budget/registration.json'], "study binding")
    groups={64:primary['cases'],32:[json.loads(s) for s in read('budget/formal/trials.jsonl').splitlines()]}
    out=dict(scope='retrospective only, no new trials', inputs_sha256=INPUTS,
             columns=['whole_panels','correct','wrong','withheld'], probe_settings=PROBES,
             shortcut_assumption='Each source panel contains nonempty singles and exactly one nonempty higher order, either 2 or 3.',
             complement_assumption='Donor and recipient are always opposite classes.',
             pair_first='Choose the pair family if consistent, otherwise the triple family. Never use source data.',
             matched={}, controls_64={})
    for budget,data in groups.items():
        ids=[[b,d,i] for b in (1,2) for d in ('A>B','B>A') for i in range(64)]
        require([c['id'][:3] for c in data[:256]]==ids, 'matched schedule')
        if budget==64:
            require(all(c['id'][3]=='primary' for c in data[:256]),'wrong group')
            require([c['id'] for c in data[256:]]==[
                [0,d,i,k] for k in ('reliable','reversed','unrelated','ambiguous','invisible')
                for d in ('A>B','B>A') for i in range(4)],'challenge schedule')
        else:
            require(len(data)==256,'secondary count')
        matched=[audit(c,budget) for c in data[:256]]
        report=summarize(matched)
        registered=primary['summary']['primary'] if budget==64 else secondary['summary']['all']
        require(report['totals']['imported']==registered['imported'] and
                report['totals']['ordinary_public']==registered['public_families' if budget==64 else 'public'],
                "registered results mismatch")
        report['by_family']={k:summarize([c for c in matched if c['scope']==k]) for k in ('pairs','triples')}
        report['pair_first_error_ids']=[c['id'] for c in matched if c['scores']['ordinary_pair_first'][2]]
        out['matched'][str(budget)]=report
        if budget==64:
            for i in range(256,len(data),8):
                out['controls_64'][data[i]['id'][3]]=summarize([audit(c,budget) for c in data[i:i+8]])
        print(budget,report['cases'],report['totals'],flush=True)
    result=HERE/'results.json'
    payload=json.dumps(out,indent=2,sort_keys=True)+'\n'
    if sys.argv[1:]==['--check']:
        require(result.read_text(encoding='utf-8')==payload,'saved results differ')
    else:
        require(len(sys.argv)==1,'use audit.py [--check]')
        result.write_text(payload,encoding='utf-8')
    print('Verified all 512 matched trials and 40 separate controls.')


if __name__=='__main__':
    main()

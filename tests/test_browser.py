"""Acceptance and independently re-sealed negative cases for tests/live.mjs output."""
from copy import deepcopy
import hashlib
from itertools import product
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from verify_browser import verify, load, binding, CANDIDATE_WASM, KINDS, unique


def reseal(d):
    d['commit']=binding([d[k] for k in ('wasm','histories','profiles','packets','from','kind',
                                         'budget','selectedAt')])
    d['digest']=binding([d[k] for k in ('commit','obs','arms','controls')])


class BrowserVerifier(unittest.TestCase):
    def setUp(self):
        self.good=deepcopy(self.examples[(0,'match',64)])

    def rejects(self,d,why):
        reseal(d)
        with self.assertRaisesRegex(ValueError,why):
            verify(d,self.wasm)

    def test_real_matrix(self):
        self.assertEqual(set(self.examples),set(product((0,1),KINDS,(32,64))))
        for key,d in self.examples.items():
            with self.subTest(key=key):
                self.assertEqual(verify(d,self.wasm)['kind'],d['kind'])

    def test_broken_bindings(self):
        for key in ('commit','digest','wasm'):
            d=deepcopy(self.good)
            d[key]='0'*64
            with self.assertRaises(ValueError):
                verify(d,self.wasm)
        with self.assertRaises(ValueError):
            unique([('a',1),('a',2)])

    def test_optional_source_identity(self):
        files=dict(verifier='demo/verifier.js',protocol='studies/transfer/protocol.md',
                   session='demo/session.js',generator='demo/environment.js')
        for field,name in files.items():
            self.good['revision'][field]=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
        verify(self.good,self.wasm)
        for field in files:
            d=deepcopy(self.good)
            d['revision'][field]='0'*64
            self.rejects(d,'source hash mismatch for '+field)

    def test_resealed_forged_sources(self):
        for field in ('profiles','packets'):
            d=deepcopy(self.good)
            d[field][0]^=4
            self.rejects(d,'profile|packets')
        d=deepcopy(self.good)
        table=d['histories'][0][0]
        d['histories'][0][1]=''.join(table[(x>>1)|((x&1)<<6)] for x in range(128))
        self.rejects(d,'relabeled')
        d=deepcopy(self.good)
        d['answer']['rejected'].append(d['answer']['terms'])
        self.rejects(d,'unexplained')
        d=deepcopy(self.good)
        d['histories'][0].pop()
        self.rejects(d,'nine histories')

    def test_resealed_observations(self):
        d=deepcopy(self.good)
        d['obs'][1]=d['obs'][0]
        self.rejects(d,'repeated row')
        d=deepcopy(self.good)
        d['obs'][0][1]^=1
        self.rejects(d,'measured light')
        d=deepcopy(self.good)
        d['budget']=32
        self.rejects(d,'budget')
        d=deepcopy(self.good)
        d['obs'][0][1]=True
        self.rejects(d,'budget')

    def test_resealed_rank_and_label(self):
        for group in ('controls','arms'):
            for name in self.good[group]:
                for change in ('rank','label'):
                    with self.subTest(method=name,change=change):
                        d=deepcopy(self.good)
                        item=d[group][name]
                        if change=='rank':
                            item['ranks'].append(0)
                        else:
                            labels=item['labels']
                            item['labels']=('0' if labels[0]!='0' else '1')+labels[1:]
                        self.rejects(d,'labels or rank')

    def test_reveal_and_challenge_conditions(self):
        d=deepcopy(self.examples[(1,'ambiguous',32)])
        d['obs'][0][0]+=64
        self.rejects(d,'ambiguous')
        d=deepcopy(self.examples[(0,'invisible',64)])
        d['answer']['flip']=d['obs'][0][0]
        self.rejects(d,'shift')
        d=deepcopy(self.good)
        d['kind']='reverse'
        self.rejects(d,'family')
        d=deepcopy(self.good)
        truth=d['answer']['truth']
        d['answer']['truth']=str(1-int(truth[0]))+truth[1:]
        self.rejects(d,'reconstructed truth')
        d=deepcopy(self.good)
        d['answer']['terms'].append(d['answer']['terms'][0])
        self.rejects(d,'repeated monomial')
        d=deepcopy(self.good)
        d['hidden'].pop()
        self.rejects(d,'complement')
        d=deepcopy(self.good)
        d['scores']['cold']['solved']=True
        self.rejects(d,'incorrect score')
        d=deepcopy(self.good)
        d['postChecks'][0]['observations']=1
        self.rejects(d,'post-reveal')

    @classmethod
    def setUpClass(cls):
        if not hasattr(cls,'examples'):
            raise unittest.SkipTest('run tests/test_browser.py with a tests/live.mjs receipt list')


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Usage: python3 -B tests/test_browser.py <tests/live.mjs receipt list>')
    records=load(Path(sys.argv.pop()))
    if len(records)!=20:
        raise SystemExit('Expected the full 20-record live.mjs matrix')
    BrowserVerifier.examples={(r['from'],r['kind'],r['budget']):r for r in records}
    BrowserVerifier.wasm=CANDIDATE_WASM
    unittest.main()

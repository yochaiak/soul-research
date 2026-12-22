"""Independent exact phrase and scope controls on generated SQLite snapshots."""
from ctypes import CDLL, POINTER, c_char_p, c_int, c_size_t, c_uint8, c_uint32
from itertools import accumulate
import os
from pathlib import Path
from random import Random
import sqlite3
from tempfile import TemporaryDirectory

def native_kernel(path):
    native = CDLL(str(path))
    native.so_sqlite_version.restype = c_char_p
    assert native.so_sqlite_version().decode() == sqlite3.sqlite_version
    collect = native.so_collect
    collect.argtypes = [c_char_p, c_char_p, POINTER(c_char_p), c_char_p, c_size_t,
                        POINTER(c_uint32), POINTER(c_uint32), c_size_t, c_int,
                        POINTER(c_uint8), POINTER(c_uint8), POINTER(c_uint32)]
    collect.restype = c_int
    return collect



def fixture(path):
    ids = (2, 42, 88, 111, 400)
    examples = (
        ('alpha alpha beta', 'gene expression α'),
        ('beta', 'אלפא בֵּית אלפא', '', 'café café', 'alpha βeta'),
        (),
        ('cafe', 'café alpha beta alpha', 'gene expression beta', 'alpha alpha alpha'),
        ('דוגמה אלפא',),
    )
    with sqlite3.connect(path) as db:
        db.executescript('CREATE TABLE snapshot(stamp TEXT PRIMARY KEY);'
                         "INSERT INTO snapshot VALUES('current');"
                         "CREATE VIRTUAL TABLE terms USING fts5(text, content='', tokenize='unicode61 remove_diacritics 2');")
        for document, paragraphs in zip(ids,examples,strict=True):
            db.executemany('INSERT INTO terms(rowid,text) VALUES (?,?)',
                           ((document*(1<<32)+i,text) for i,text in enumerate(paragraphs,1)))
    return ids,tuple(accumulate(map(len,examples),initial=0))


def native(path, ids, offsets, expression, mode, stamp=b'current'):
    collect = native_kernel(Path(__file__).with_name('native-postings.dylib'))
    count, width = len(ids),len(expression)
    document_stride, passage_stride = (count+7)//8,(offsets[-1]+7)//8
    doc_vectors = (c_uint8 * (width*document_stride))()
    passage_vectors = (c_uint8 * (width*passage_stride))()
    n_rows = (c_uint32 * width)()
    rc = collect(os.fsencode(path),stamp,(c_char_p * width)(*(phrase.encode() for phrase in expression)),
                 ' OR '.join(expression).encode(),width,(c_uint32 * count)(*ids),
                 (c_uint32 * (count+1))(*offsets),count,mode,doc_vectors,passage_vectors,n_rows)
    if rc:
        return rc,None
    docs, paragraphs = bytes(doc_vectors),bytes(passage_vectors)
    result = []
    for i in range(width):
        result.append((int.from_bytes(docs[i*document_stride:(i+1)*document_stride],'little'),
                       int.from_bytes(paragraphs[i*passage_stride:(i+1)*passage_stride],'little'),n_rows[i]))
    return rc,result


def expected(path,ids,offsets,expression):
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
        result=[]
        for phrase in expression:
            rows = db.execute('SELECT rowid FROM terms WHERE terms MATCH ?', (phrase,)).fetchall()
            coords = {((row>>32),row & ((1<<32)-1)) for (row,) in rows}
            seen_docs = {ids.index(d) for d,_ in coords}
            seen_passages = {offsets[ids.index(d)]+j-1 for d,j in coords}
            result.append((sum(1<<i for i in seen_docs),sum(1<<j for j in seen_passages),len(rows)))
    return result


def main():
    rng = Random(15404)
    terms = ('"alpha"','"beta"','"gene expression"','"alpha beta"','"café"','"cafe"',
             '"אלפא"','"βeta"','"unseen token"')
    with TemporaryDirectory(prefix='posting-controls-') as scratch:
        path = Path(scratch)/'examples.sqlite'
        ids, offsets = fixture(path)
        for _ in range(128):
            expression = rng.sample(terms,rng.randrange(1,len(terms)+1))
            target = expected(path,ids,offsets,expression)
            for mode in range(3):
                assert native(path,ids,offsets,expression,mode)==(0,target)
        for mode in range(3):
            assert native(path,ids,offsets,terms,mode,stamp=b'wrong')[0]==sqlite3.SQLITE_MISMATCH
            assert native(path,(2,41,88,111,400),offsets,terms,mode)[0]==sqlite3.SQLITE_CORRUPT
            assert native(path,ids,(0,1,7,7,11,12),terms,mode)[0]==sqlite3.SQLITE_CORRUPT
    print('384 exact incidence matrices and nine stale scope or layout refusals')


if __name__=='__main__':
    main()

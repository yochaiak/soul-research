"""Exercise the stock, ignored Rust QA grant driver on disposable text."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import tempfile
from threading import Thread
from uuid import uuid4


NATIVE_TEST = 'studio::data::tests::local_collection_session'
VOLATILE = {'cached', 'elapsedMs', 'peakBytes', 'executionBudget',
            'manifestRead', 'ingestMs', 'indexedFiles'}


class NativeSession:
    def __init__(self, executable, corpus, work, trace, persistent=None, mode=None):
        env = {key: val for key, val in os.environ.items()
               if not key.startswith('SOULDEX_TEST_')}
        env['SOULDEX_TEST_DOCUMENT_WORK'] = str(work)
        if mode != 'revoke':
            env['SOULDEX_TEST_DOCUMENT_DIR'] = str(corpus)
        if persistent:
            env['SOULDEX_TEST_DOCUMENT_SESSION'] = str(persistent)
            env['SOULDEX_TEST_DOCUMENT_SESSION_MODE'] = mode
        self.log = trace.open('w', encoding='utf-8')
        self.proc = subprocess.Popen(
            [str(executable), '--ignored', '--exact', NATIVE_TEST, '--nocapture', '--test-threads=1'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log,
            encoding='utf-8', env=env,
        )
        self.frames = Queue()

        def collect():
            for line in self.proc.stdout:
                marker, _, value = line.partition('SD_RESULT=')
                if marker != line:
                    self.frames.put(value)
                else:
                    self.log.write(line)
                    self.log.flush()
            self.frames.put(None)

        self.reader = Thread(target=collect, daemon=True)
        self.reader.start()

    def receive(self):
        try:
            value = self.frames.get(timeout=90)
        except Empty as error:
            raise AssertionError('native session stalled') from error
        if value is None:
            raise AssertionError('native session exited before the expected receipt')
        return json.loads(value)

    def query(self, ready, phrases):
        payload = {
            'op': 'query', 'owner': ready['owner'], 'sources': [ready['grant']['id']],
            'versions': [ready['grant']['version']], 'threads': 1,
            'plan': {'kind': 'search', 'comparison': 'frequency', 'table': '*', 'join': '',
                     'left': '', 'right': '', 'filters': [], 'group': [], 'metrics': [],
                     'sort': '', 'descending': False, 'limit': 0, 'format': 'none',
                     'explain': False, 'terms': ' OR '.join(f'"{p}"' for p in phrases)},
        }
        self.proc.stdin.write(json.dumps(payload) + '\n')
        self.proc.stdin.flush()
        return self.receive()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, _, _traceback):
        try:
            self.proc.stdin.close()
            outcome = self.proc.wait(timeout=30)
        except (BrokenPipeError, subprocess.TimeoutExpired):
            if self.proc.poll() is None:
                self.proc.kill()
            outcome = self.proc.wait(timeout=10)
        finally:
            self.reader.join(timeout=5)
            self.proc.stdout.close()
            self.log.close()
        if exc_type is None and outcome != 0:
            raise AssertionError('native session did not close cleanly')


def expected_receipt(frame, ready, memberships, phrases, cached):
    assert 'answer' in frame, frame.get('error')
    answer = frame['answer']
    assert answer['version'] == ready['grant']['version']
    assert answer['complete'] and not answer['approximate']
    assert answer['cached'] == cached and answer['manifestRead'] != cached
    assert ('executionBudget' in answer) != cached
    table = [[0] * len(phrases) for _ in phrases]
    histogram = [0] * (len(phrases) + 1)
    chosen = [None] * len(phrases)
    order = dict.fromkeys(i for word in phrases for i, members in enumerate(memberships)
                         if word in members)
    for index, members in enumerate(memberships):
        cells = [i for i, word in enumerate(phrases) if word in members]
        histogram[len(cells)] += 1
        for i in cells:
            table[i][len(cells) - 1] += 1
    for i, word in enumerate(phrases):
        choice = max((doc for doc in order if word in memberships[doc]),
                     key=lambda doc: sum(p in memberships[doc] for p in phrases), default=None)
        if choice is not None:
            chosen[i] = f'report-{choice:04d}.txt'
    assert answer['frequency']['counts'] == list(map(sum, table))
    assert answer['frequency']['byMatches'] == table
    assert answer['frequency']['readable'] == len(memberships)
    assert answer['rows'] == [[str(i), str(n)] for i, n in enumerate(histogram)]
    assert answer['coverage']['documents'] == len(memberships)
    assert answer['coverage']['matchedDocuments'] == len(memberships) - histogram[0]
    witnesses = [None if i is None else answer['citations'][i - 1]['name']
                 for i in answer['frequency']['refs']]
    assert all((actual is None and want is None) or
               (type(actual) is str and want is not None and actual.endswith(want))
               for actual, want in zip(witnesses, chosen, strict=True)), (witnesses, chosen)
    return answer, {'cached': cached, 'manifest_read': answer['manifestRead'],
                    'native_ms': frame['nativeMs'], 'counts': answer['frequency']['counts'],
                    'histogram': histogram, 'ordered_witnesses': chosen,
                    'indexed_files': answer['indexedFiles']}


def run(binary, area, ties):
    test = Path(tempfile.mkdtemp(prefix='qa-native-', dir=area))
    source, work = test / 'corpus', test / 'work'
    source.mkdir(mode=0o700)
    work.mkdir(mode=0o700)
    state = work / f'.souldex-qa-collection-{uuid4().hex}'
    state.mkdir(mode=0o700)
    with os.fdopen(os.open(state / 'QA_COLLECTION_SESSION', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as marker:
        marker.write('souldex-qa-collection-session-v1\n')
    terms = ('amber', 'cobalt', 'violet') if ties else ('amber', 'cobalt')
    pattern = ([('amber', 'cobalt'), ('amber', 'violet'), ('cobalt', 'violet'), ('amber',), ()]
               if ties else [('amber', 'cobalt'), ('amber',), ('cobalt',), ('violet',)])
    members = [pattern[i % len(pattern)] for i in range(260)]
    for i, words in enumerate(members):
        (source / f'report-{i:04d}.txt').write_text(' '.join(words) + ' bulletin\n', encoding='utf-8')
    records = {}
    with NativeSession(binary, source, work, test / 'create.log', state, 'create') as broker:
        original = broker.receive()
        assert original['grant']['files'] == len(members)
        assert original['checkpoint']['mode'] == 'create'
        first, records['fresh'] = expected_receipt(broker.query(original, terms), original, members, terms, False)
        cached, records['cache_hit'] = expected_receipt(broker.query(original, terms), original, members, terms, True)
        assert first['indexedFiles'] == len(members) and cached['indexedFiles'] == 0
        assert {k: v for k, v in first.items() if k not in VOLATILE} == {
            k: v for k, v in cached.items() if k not in VOLATILE}
        reversed_terms = tuple(reversed(terms))
        _, records['reordered'] = expected_receipt(broker.query(original, reversed_terms), original, members, reversed_terms, False)
        assert records['reordered']['indexed_files'] == 0
        if ties:
            assert records['reordered']['ordered_witnesses'][-1] != records['fresh']['ordered_witnesses'][0]
        new = source / 'replacement.tmp'
        new.write_text('amber bulletin after replacement\n', encoding='utf-8')
        new.replace(source / 'report-0000.txt')
        members[0] = ('amber',)
        rejected = broker.query(original, terms)
        assert rejected.get('error') == 'data_changed' and 'answer' not in rejected, rejected.get('error')
        records['stale_version'] = {'error': rejected['error'], 'native_ms': rejected['nativeMs']}
    with NativeSession(binary, source, work, test / 'revoke.log', state, 'revoke') as broker:
        revoked = broker.receive()
        assert revoked['revoked'] is True and revoked['checkpoint']['mode'] == 'revoke'
        assert revoked['sources'] == [original['grant']['id']]
        records['revocation'] = 'native revoke completed, post-revoke list verified expired inside Rust'
    with NativeSession(binary, source, work, test / 'replacement.log') as broker:
        replacement = broker.receive()
        assert replacement['grant']['version'] != original['grant']['version']
        _, records['fresh_replacement'] = expected_receipt(
            broker.query(replacement, terms), replacement, members, terms, False)
        assert records['fresh_replacement']['indexed_files'] == len(members)
    with binary.open('rb') as compiled:
        return {'binary_sha256': hashlib.file_digest(compiled, 'sha256').hexdigest(),
                'input_documents': len(members), 'checks': records}


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('executable', type=Path)
    cli.add_argument('--work', type=Path, default=Path(__file__).resolve().parent)
    cli.add_argument('--ties', action='store_true', help='include witnesses whose identities change with phrase order')
    args = cli.parse_args()
    print(json.dumps(run(args.executable.resolve(strict=True), args.work.resolve(strict=True), args.ties), indent=2))

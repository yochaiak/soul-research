"""Pair the unmodified framed desktop worker and a local candidate."""
import argparse
from contextlib import closing
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import statistics
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
MIB = 1 << 20
BENCH = Path.home() / 'SOULDEX-Bench'
ARMS = ('baseline', 'candidate')
PYTHON = Path('/opt/homebrew/opt/python@3.11/Frameworks/Python.framework/Versions/3.11/Resources/Python.app/Contents/MacOS/Python')
IGNORE = ('elapsedMs', 'peakBytes', 'ingestMs')


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def open_read(path):
    return sqlite3.connect(path.resolve(strict=True).as_uri() + '?mode=ro&immutable=1', uri=True)


def identity(path):
    st = path.lstat()
    if not path.is_file() or path.is_symlink() or st.st_nlink != 1:
        raise ValueError('expected regular benchmark file')
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def fixtures():
    origin = BENCH / 'worker-50d/collection-2.sqlite'
    state = identity(origin)
    with closing(open_read(origin)) as worker:
        keys = {stamp for stamp, in worker.execute('SELECT stamp FROM docs')}
    corpus = BENCH / 'corpus'
    grant = digest(str(corpus))[:32]
    files = []
    with closing(open_read(BENCH / 'manifest.sqlite3')) as archive:
        for key, content_sha, size in archive.execute('SELECT stem,sha,bytes FROM articles ORDER BY stem'):
            path = corpus / (key + '.pdf')
            info = identity(path)
            if size != info[2]:
                raise ValueError('changed corpus byte count')
            ident = digest(grant + ':' + path.name)[:32]
            version = digest(json.dumps([ident, info, content_sha]))
            if digest(version + '\0' + path.name) in keys:
                files.append(dict(id=ident, name=path.name, path=str(path), bytes=size, version=version))
    if not files or identity(origin) != state:
        raise ValueError('index changed or no retained source identities')
    return files, origin, state


def script(arm):
    return HERE / arm / 'apps/desktop/scripts'


def env_arguments(repo, arm, directory, runtime, profile_imports, extra=()):
    source = (repo / 'apps/desktop/src-tauri/src/studio/data_worker.rs').read_text()
    raw, parent = (re.search(r'const ' + name + r':\s*&str\s*=\s*r#"(.*?)"#;', source, re.S)[1]
                   for name in ('PROFILE', 'WATCH_PARENT'))
    bootstrap = re.search(r'const STREAM_BOOT:\s*&str\s*=\s*"(.*?)";', source, re.S)[1]
    exe = PYTHON.resolve(strict=True)
    roots = (script(arm), runtime, BENCH / 'corpus', *extra)
    policy = raw + f'(allow process-exec (literal {json.dumps(str(exe))}))\n'
    for path in roots:
        policy += f'(allow file-read* (subpath {json.dumps(str(path))}))\n'
    policy += f'(allow file-read* file-write* (subpath {json.dumps(str(directory))}))\n'
    for path in sorted({parent for p in (*roots, directory) for parent in p.parents}):
        policy += f'(allow file-read-metadata (literal {json.dumps(str(path))}))\n'
    profile = directory / 'worker.sb'
    profile.write_text(policy, encoding='utf-8')
    args = ['/usr/bin/sandbox-exec', '-f', str(profile), str(exe), '-IBSu']
    if profile_imports:
        args += ['-X', 'importtime']
    args += ['-c', parent + bootstrap, str(runtime), str(script(arm))]
    environ = {'HOME':'/nonexistent', 'LANG':'en_US.UTF-8', 'TMPDIR':str(directory),
               'OMP_NUM_THREADS':'1', 'OPENBLAS_NUM_THREADS':'1', 'VECLIB_MAXIMUM_THREADS':'1'}
    return args, environ


def frames(files):
    return tuple((json.dumps(files[offset:offset+256], separators=(',', ':'), ensure_ascii=False)+'\n').encode()
                 for offset in range(0, len(files), 256))


def request(files, phases, args, env, cache, log=None,
            words=('placebo', 'genome', 'biomarker', 'cohort')):
    terms = ' OR '.join('"' + term + '"' for term in words)
    formats = sorted({Path(f['name']).suffix[1:].lower() for f in files})
    payload = dict(op='query', manifest=dict(pdf='pdf' in formats, count=len(files), formats=formats),
                   version=digest(''.join(file['version'] for file in files)),
                   plan=dict(kind='search', table='*', comparison='frequency', terms=terms),
                   cache=str(cache), scratch=str(cache), memory=256*MIB, threads=4, batch=32768)
    start = time.perf_counter_ns()
    asked = False
    events = {}
    result = None
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=log if log else subprocess.DEVNULL, cwd='/', env=env) as worker:
        try:
            worker.stdin.write((json.dumps(payload)+'\n').encode())
            worker.stdin.flush()
            for line in worker.stdout:
                reply = json.loads(line)
                if reply.get('requestManifest'):
                    assert not asked and reply == {'requestManifest': True, 'namesOnly': False}
                    asked = True
                    events['request_ms'] = (time.perf_counter_ns() - start)/1e6
                    for frame in phases:
                        worker.stdin.write(frame)
                    worker.stdin.close()
                    events['manifest_ms'] = (time.perf_counter_ns() - start)/1e6
                elif 'error' in reply:
                    raise ValueError(reply['error'])
                elif 'result' in reply:
                    assert result is None
                    result = reply['result']
                    if not asked:
                        worker.stdin.close()
                else:
                    events.setdefault(reply['phase'] + '_ms', (time.perf_counter_ns()-start)/1e6)
            if worker.wait(timeout=30) != 0 or result is None:
                raise ValueError('worker did not complete')
        except BaseException:
            worker.kill()
            raise
    assert asked != result['cached']
    return result, dict(events, elapsed_ms=(time.perf_counter_ns()-start)/1e6,
                        worker_ms=result['elapsedMs'], peak_bytes=result['peakBytes'],
                        manifest_received=asked)


def stable(result):
    return {k: v for k,v in result.items() if k not in IGNORE}


def clone(source, destination):
    if destination.exists():
        raise ValueError('already existing index')
    subprocess.run(['/bin/cp', '-c', str(source), str(destination)], check=True)


def prepare(files, origin, args, env):
    pool = HERE / 'prepared'
    reference = pool / 'collection-2.sqlite'
    if not reference.exists():
        pool.mkdir(mode=0o700, exist_ok=True)
        clone(origin, reference)
        reference.chmod(0o600)
        result, _ = request(files, frames(files), args, env, pool)
        assert result['coverage']['documents']==len(files)
    return reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--rounds', type=int, default=9)
    opts = parser.parse_args()
    repo, runtime = opts.repo.resolve(strict=True), opts.runtime.resolve(strict=True)
    with closing((BENCH/'acquisition.lock').open('rb')) as lock:
        fcntl.flock(lock,fcntl.LOCK_SH|fcntl.LOCK_NB)
        files, origin, evidence = fixtures()
        manifest = frames(files)
        prep = HERE/'prepared'
        prep.mkdir(mode=0o700, exist_ok=True)
        reference = prepare(files, origin, *env_arguments(repo, 'baseline', prep, runtime, False))
        runners = {}
        for arm in ARMS:
            cache = HERE / (arm+'-cache')
            cache.mkdir(mode=0o700,exist_ok=True)
            if not (cache / reference.name).exists():
                clone(reference, cache/reference.name)
            runners[arm] = env_arguments(repo, arm, cache, runtime, False), cache
        pairs = []
        for turn in range(opts.rounds):
            pair = {}
            for arm in ARMS if turn % 2 else reversed(ARMS):
                (args,env),cache = runners[arm]
                for old in cache.glob('answer-*.json'):
                    old.unlink()
                cold, cold_data = request(files, manifest, args,env,cache)
                warm, warm_data = request(files, manifest,args,env,cache)
                assert cold['indexedFiles']==warm['indexedFiles']==0
                assert stable(cold) == dict(stable(warm),cached=False), 'whole answer differs from complete fresh receipt'
                pair[arm] = {'result':stable(cold), 'fresh':cold_data, 'warm':warm_data}
            assert pair['baseline'].pop('result')==pair['candidate'].pop('result'), 'worker output changed'
            pairs.append(pair)
        assert identity(origin)==evidence
        assert fixtures()[0] == files, 'matched public manifest changed during replay'
        centers = {phase: {arm:{k:statistics.median(p[arm][phase][k] for p in pairs)
                                for k in pairs[0][arm][phase]} for arm in ARMS}
                   for phase in ('fresh','warm')}
        print(json.dumps(dict(documents=len(files),pairs=pairs,summary=centers),indent=2))


if __name__=='__main__':
    main()

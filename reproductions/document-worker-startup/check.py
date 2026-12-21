"""Exact framed startup checks with bounded disposable data."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile

from measure import ARMS, HERE, digest, env_arguments, frames, identity, request, stable


def fixtures(folder):
    (folder / 'alpha.txt').write_text('alpha beta\n', encoding='utf-8')
    with ZipFile(folder / 'beta.docx', 'w') as packet:
        packet.writestr(
            'word/document.xml',
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>beta gamma</w:t></w:r></w:p></w:body></w:document>',
        )
    (folder / 'gamma.txt').write_text('alpha gamma\n', encoding='utf-8')


def files_at(folder):
    records = []
    for path in sorted(folder.iterdir()):
        info = identity(path)
        records.append(dict(path=str(path), name=path.name, bytes=info[2],
                            version=digest(json.dumps(info))))
    return records


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument('--repo', required=True, type=Path)
    opts.add_argument('--runtime', required=True, type=Path)
    args = opts.parse_args()
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        root = Path(name)
        source = root / 'source'
        source.mkdir()
        fixtures(source)
        workers = {}
        for arm in ARMS:
            path = root / arm
            path.mkdir()
            workers[arm] = env_arguments(args.repo, arm, path, args.runtime, False, (source,)), path

        def together(words, counts, cached, reindexed=0):
            files = files_at(source)
            phase = frames(files)
            outputs = []
            for payload, path in workers.values():
                result,_ = request(files, phase, *payload, path, words=words)
                assert result['frequency']['counts'] == counts
                assert result['cached'] == cached and result['indexedFiles'] == reindexed
                assert any(proof['name']=='beta.docx' for proof in result['citations']), 'missing XML witness'
                outputs.append(stable(result))
            assert outputs[0] == outputs[1], 'full response mismatch'

        together(('gamma', 'beta'), [2, 2], False, 3)
        prior, = (root / 'baseline').glob('answer-*.json')
        shutil.copyfile(prior, root / 'candidate' / prior.name)
        together(('gamma', 'beta'), [2, 2], True)
        together(('beta', 'gamma'), [2, 2], False)
        # Changing one source invalidates the complete receipt and keeps
        # valid XML content and its citation in both independent workers.
        (source / 'gamma.txt').write_text('alpha\n', encoding='utf-8')
        together(('gamma', 'beta'), [1, 2], False, 1)
    print('four exact framed pairs with XML ingestion, reordered witnesses, a manifest-free cache hit and revalidation')


if __name__ == '__main__':
    main()

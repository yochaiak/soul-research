"""Create only new, local synthetic source-revision controls."""
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
import sys


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--runtime', type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo / 'apps' / 'desktop' / 'scripts'))
    sys.path.append(str(args.runtime.resolve(strict=True)))
    from data_corpus import initialize, write_document

    args.directory.mkdir(mode=0o700)
    scenarios = {
        'before': ('alpha beta', 'beta', 'alpha', 'beta gamma'),
        'after': ('gamma', 'alpha beta', 'alpha', 'alpha gamma'),
    }
    for name, texts in scenarios.items():
        path = args.directory / f'{name}.sqlite'
        with closing(initialize(path)) as db:
            with db:
                db.execute('INSERT INTO snapshot VALUES (?)', (name,))
                for slot, text in enumerate(texts):
                    doc = slot + 1
                    passages, sections = write_document(db, doc, (('page 1', text),))
                    db.execute('INSERT INTO docs VALUES (?,?,?,?,?,NULL)',
                               (doc, f'fixture-{slot}', slot, passages, sections))
            db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        path.chmod(0o600)


if __name__ == '__main__':
    main()

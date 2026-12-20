"""Repeat recorded seeds against the original native processes without touching study files."""
import json
from tempfile import TemporaryFile
import time
import study
from independent import regrade


def main():
    start = time.perf_counter()
    study.main('check')
    compared = 0
    with (study.HERE / 'formal/trials.jsonl').open() as source, TemporaryFile('w+t') as journal:
        for i, line in enumerate(source):
            original = json.loads(line)
            replay = study.trial(i, journal, False, original)
            study.check(study.replay_identity(replay) == study.replay_identity(original),
                        f'native replay divergence at trial {i+1}')
            regrade(replay)
            compared += 1
    study.check(compared == 256, 'incomplete replay')
    print(f'Reproduced {compared} trials across both conditions in {time.perf_counter()-start:.3f} seconds.')


if __name__ == '__main__':
    main()

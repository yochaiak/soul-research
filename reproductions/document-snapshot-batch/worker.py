"""Experimental one-scope batch wrapper around unchanged Python worker validation."""

import io
import sys


def process_batch(worker, stream):
    header = worker.frame(stream, worker.MIB)
    common = header['common']
    plans = header['plans']
    worker.check(set(header) == {'common', 'plans'} and common.get('op') == 'query' and
                 'plan' not in common and 'files' not in common and common.get('version') and
                 isinstance(plans, list) and 1 <= len(plans) <= 8 and
                 all(isinstance(plan, dict) and plan.get('comparison') == 'frequency' for plan in plans),
                 'data_plan')

    class SharedManifest:
        raw = None
        cursor = None

        def event(self, row):
            if row.get('requestManifest') is not True:
                original_send(row)
                return
            worker.check(row == {'requestManifest': True, 'namesOnly': False})
            if self.raw is None:
                original_send(row)
                self.raw = stream.read(16 * worker.MIB + 1)
                worker.check(len(self.raw) <= 16 * worker.MIB, 'data_limit')
            self.cursor = io.BytesIO(self.raw)

        def readline(self, limit):
            return self.cursor.readline(limit)

        def read(self, count):
            return self.cursor.read(count)

    mirror = SharedManifest()
    original_send = worker.send
    worker.send = mirror.event
    completed = []
    try:
        for plan in plans:
            request = dict(common, plan=plan)
            result = worker.run(request, lambda *_: None, mirror)
            worker.check(result.get('version') == common['version'] and 'resumeIndex' not in result, 'data_changed')
            completed.append(result)
    finally:
        worker.send = original_send
    # The supervisor buffers every answer until the process finishes and
    # the current source fixture has passed its final identity check.
    for result in completed:
        original_send({'result': result})


def main():
    mode, scripts, layers = sys.argv[1:]
    sys.path.extend((scripts, layers))
    import data_worker

    if mode == 'single':
        data_worker.main(framed=True)
    elif mode == 'group':
        try:
            process_batch(data_worker, sys.stdin.buffer)
        except (ValueError, KeyError, TypeError, AttributeError):
            data_worker.send({'error': 'data_invalid'})
    else:
        raise ValueError('unsupported experimental mode')


if __name__ == '__main__':
    main()

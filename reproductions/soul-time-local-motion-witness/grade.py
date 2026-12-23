"""Grade the fixed RoboLoc-G transcript from separately retained optical frames."""
import argparse
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path


REQUESTS = tuple(range(1, 25))
ARMS = ('interval', 'point_sign', 'no_read', 'hard_bound')
CONTROLS = ('wrong_take', 'wrong_slot', 'stale_time', 'missing_reference')
SENSITIVITY_MM = Fraction('12.04')


def load(path):
    return json.loads(path.read_bytes())


def pinned(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Readout bytes differ from prior SHA-256 commitment')
    return json.loads(data)


def number(value):
    return Fraction(value) if value is not None else None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def side(value):
    return 'positive' if value >= 0 else 'negative'


def interval(value, margin):
    if value >= margin:
        return True
    if value < -margin:
        return False
    return None


def exact_summary(values):
    if not values:
        return None
    return {'count': len(values), 'max': str(max(values)), 'mean': str(sum(values) / len(values))}


def grade(provider, reference, transcript):
    require(all(item['dataset'] == 'roboloc-g-v3' for item in (provider, reference, transcript)),
            'Wrong dataset')
    require(provider['archives_sha256'] == reference['archives_sha256'] == transcript['archives_sha256'],
            'Archive pin disagree')
    require(provider['development']['take'] == reference['development_take'] == 'zigzag1'
            and reference['held_take'] == 'zigzag3', 'Frozen development and held takes changed')
    require(all(tuple(row['slot'] for row in rows) == REQUESTS for rows in
                (reference['development'], provider['held'], reference['held'], transcript['rows'])),
            'Frozen request order changed')
    errors = [abs(number(row['observer_x_mm']) - number(row['optical_x_mm']))
              for row in reference['development'] if row['optical_x_mm'] is not None]
    require(errors == list(map(Fraction, provider['development']['abs_error_mm'])),
            'Development residuals are inconsistent with independent optical rows')
    n = len(errors)
    require(n >= 8, 'Insufficient development pairs')
    radius = sorted(errors)[(9 * n + 9) // 10 - 1]
    require(n == transcript['development_n'] and radius == Fraction(transcript['empirical_margin_mm']),
            'Nearest-rank development margin changed')

    exact = {arm: Counter() for arm in ARMS}
    sensitivity = {arm: Counter() for arm in ARMS}
    controls = dict.fromkeys(CONTROLS, 0)
    observer_delta = []
    optical_delta = []
    held_errors = []
    exposed_counts = Counter()
    sensitivity_ref = Counter()
    gradeable = Counter()
    for observed, held, response in zip(provider['held'], reference['held'], transcript['rows'], strict=True):
        require(observed['take'] == 'zigzag3', 'Wrong held take')
        require(all(observed[a] == held[b] for a, b in
                    (('requested_s', 'requested_s'), ('observer_s', 'observer_s'),
                     ('aligned_reference_s', 'aligned_reference_s'), ('estimate_mm', 'observer_x_mm'))),
                'Provider inputs disagree with frozen custody rows')
        g_time = number(held['observer_s'])
        req_time = number(held['requested_s'])
        o_time = number(held['aligned_reference_s'])
        g_x = number(held['observer_x_mm'])
        o_x = number(held['optical_x_mm'])
        admitted_g = g_time is not None and g_x is not None and abs(g_time - req_time) <= Fraction('0.050')
        if admitted_g:
            observer_delta.append(abs(g_time - req_time))
            exposed_counts['valid_observer'] += 1
        admitted = admitted_g and o_time is not None and o_x is not None and abs(g_time - o_time) <= Fraction('0.010')
        if admitted:
            optical_delta.append(abs(g_time - o_time))
            held_errors.append(abs(g_x - o_x))
            gradeable[side(o_x)] += 1
        elif not admitted_g:
            exposed_counts['missing_observer'] += 1
        else:
            exposed_counts['missing_reference'] += 1
        retained = admitted and abs(o_x) > SENSITIVITY_MM
        if retained:
            sensitivity_ref[side(o_x)] += 1
        expected = {
            'interval': interval(g_x, radius) if admitted else None,
            'point_sign': g_x >= 0 if admitted else None,
            'no_read': None,
            'hard_bound': None,
        }
        require(all(response[arm] is verdict for arm, verdict in expected.items()), 'Held transcript decision differs')
        require(response['controls'] == dict.fromkeys(CONTROLS), 'An invalid input authorized a decision')
        for key in controls:
            controls[key] += 1
        for arm in ARMS:
            actual = response[arm]
            exact[arm]['abstain' if actual is None else 'positive' if actual else 'negative'] += 1
            if admitted and actual is not None:
                exact[arm]['match' if actual == (o_x >= 0) else 'mismatch'] += 1
            if retained:
                sensitivity[arm]['abstain' if actual is None else 'positive' if actual else 'negative'] += 1
                if actual is not None:
                    sensitivity[arm]['match' if actual == (o_x >= 0) else 'mismatch'] += 1
    arm_fields = ('positive', 'negative', 'abstain', 'match', 'mismatch')
    return {
        'dataset': provider['dataset'],
        'archives_sha256': provider['archives_sha256'],
        'requested_held': len(REQUESTS),
        'development_n': n,
        'empirical_margin_mm': str(radius),
        'held_valid_observer': exposed_counts['valid_observer'],
        'held_missing_observer': exposed_counts['missing_observer'],
        'held_missing_reference': exposed_counts['missing_reference'],
        'held_observer_delta_s': exact_summary(observer_delta),
        'held_optical_delta_s': exact_summary(optical_delta),
        'held_disagreement_mm': exact_summary(held_errors),
        'optical_reference': {label: gradeable[label] for label in ('positive', 'negative')},
        'arms': {arm: {field: counts[field] for field in arm_fields} for arm, counts in exact.items()},
        'sensitivity_12p04_mm': {
            'optical_reference': {label: sensitivity_ref[label] for label in ('positive', 'negative')},
            'arms': {arm: {field: counts[field] for field in arm_fields} for arm, counts in sensitivity.items()},
        },
        'logical_held_reads': {'interval': len(REQUESTS), 'point_sign': len(REQUESTS),
                               'no_read': 0, 'hard_bound': 0},
        'negative_control_refusals': controls,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('provider', type=Path)
    parser.add_argument('provider_sha256')
    parser.add_argument('reference', type=Path)
    parser.add_argument('transcript', type=Path)
    parser.add_argument('transcript_sha256')
    args = parser.parse_args()
    provider = pinned(args.provider, args.provider_sha256)
    reference = load(args.reference)
    transcript = pinned(args.transcript, args.transcript_sha256)
    report = grade(provider, reference, transcript)
    report['transcript_sha256'] = args.transcript_sha256
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()

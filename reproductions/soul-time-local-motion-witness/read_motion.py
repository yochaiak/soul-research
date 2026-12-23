"""Run the timestamp-gated physical witness without the held optical positions."""
import argparse
import hashlib
import json
import resource
import sys
import time
from fractions import Fraction
from pathlib import Path

DATASET = 'roboloc-g-v3'
DEVELOPMENT = 'zigzag1'
HELD = 'zigzag3'
SLOTS = tuple(range(1, 25))
OBSERVER_TOLERANCE = Fraction('0.050')
REFERENCE_TOLERANCE = Fraction('0.010')
HELD_FIELDS = {'slot', 'take', 'requested_s', 'observer_s', 'aligned_reference_s', 'estimate_mm'}


def exact(token):
    if not isinstance(token, str) or token != token.strip():
        raise ValueError('Expected an exact numeric string')
    return Fraction(token)


def admissible_indication(row, slot):
    if row is None or set(row) != HELD_FIELDS or row['take'] != HELD or row['slot'] != slot:
        return None
    try:
        requested = exact(row['requested_s'])
        observer = exact(row['observer_s'])
        reference = exact(row['aligned_reference_s'])
        indication = exact(row['estimate_mm'])
    except (ValueError, ZeroDivisionError):
        return None
    if abs(observer - requested) > OBSERVER_TOLERANCE:
        return None
    if abs(reference - observer) > REFERENCE_TOLERANCE:
        return None
    return indication


def interval_decision(indication, margin):
    if indication is None:
        return None
    if indication - margin >= 0:
        return True
    if indication + margin < 0:
        return False
    return None


def evaluate(provider, archive_pins):
    if set(provider) != {'dataset', 'archives_sha256', 'development', 'held'}:
        raise ValueError('Provider must contain an observation-only envelope')
    if provider['dataset'] != DATASET or provider['archives_sha256'] != archive_pins:
        raise ValueError('Provider does not match the original archive pins')
    development = provider['development']
    if set(development) != {'take', 'abs_error_mm'} or development['take'] != DEVELOPMENT:
        raise ValueError('Wrong development take')
    errors = sorted(exact(error) for error in development['abs_error_mm'])
    count = len(errors)
    if not 8 <= count <= len(SLOTS) or any(error < 0 for error in errors):
        raise ValueError('The frozen calibration requires at least eight matched discrepancies')
    rank = (9 * count + 9) // 10
    margin = errors[rank - 1]
    if tuple(row['slot'] for row in provider['held']) != SLOTS:
        raise ValueError('Frozen held slots changed')

    results = []
    for slot, row in zip(SLOTS, provider['held'], strict=True):
        released = admissible_indication(row, slot)
        controls = {
            'wrong_take': admissible_indication(dict(row, take=DEVELOPMENT), slot),
            'wrong_slot': admissible_indication(dict(row, slot=slot + 1), slot),
            'stale_time': admissible_indication(
                dict(row, observer_s=str(exact(row['requested_s']) + 1)), slot
            ),
            'missing_reference': admissible_indication(dict(row, aligned_reference_s=None), slot),
        }
        if any(value is not None for value in controls.values()):
            raise ValueError('An invalid epoch admitted an indication')
        results.append({
            'slot': slot,
            'interval': interval_decision(released, margin),
            'point_sign': released >= 0 if released is not None else None,
            'no_read': None,
            'hard_bound': None,
            'controls': controls,
        })
    return {
        'dataset': DATASET,
        'archives_sha256': archive_pins,
        'development_n': count,
        'empirical_margin_mm': str(margin),
        'rows': results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('provider', type=Path)
    parser.add_argument('transcript', type=Path)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--provider-sha256', required=True)
    parser.add_argument('--metrics', type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    raw = args.provider.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.provider_sha256:
        raise ValueError('Provider bytes differ from the custodian receipt')
    manifest = json.loads(args.manifest.read_bytes())
    archive_pins = {name: entry['sha256'] for name, entry in manifest['archives'].items()}
    provider = json.loads(raw)
    load_ns = time.perf_counter_ns() - started
    started = time.perf_counter_ns()
    transcript = evaluate(provider, archive_pins)
    replay_ns = time.perf_counter_ns() - started
    with args.transcript.open('x', encoding='utf-8') as file:
        file.write(json.dumps(transcript, sort_keys=True, indent=2) + '\n')
    resident = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    metrics = {
        'provider_bytes': len(raw),
        'transcript_bytes': args.transcript.stat().st_size,
        'load_and_digest_ns': load_ns,
        'read_and_control_replay_ns': replay_ns,
        'process_peak_rss_bytes': resident if sys.platform == 'darwin' else resident * 1024,
    }
    with args.metrics.open('x', encoding='utf-8') as file:
        file.write(json.dumps(metrics, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    main()

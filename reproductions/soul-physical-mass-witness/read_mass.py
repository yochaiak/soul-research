"""Evaluate the frozen BIPM participant observations without the pilot rows."""
import argparse
import hashlib
import json
import resource
import sys
import time
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path


COMPARISON = 'GULFMET.M.M-S2'
EPOCH = 'GULFMET.M.M-S2/SASO-NMCC/Table 3'
NOMINALS = ('5 mg', '2 g', '50 g', '1 kg', '2 kg')
RECORD_FIELDS = {'nominal', 'epoch', 'unit', 'k', 'deviation', 'expanded_uncertainty'}


def parse_reading(row, nominal):
    if not isinstance(row, dict) or set(row) != RECORD_FIELDS:
        return None
    if row['nominal'] != nominal or row['epoch'] != EPOCH or row['unit'] != 'mg':
        return None
    if type(row['k']) is not int or row['k'] != 2:
        return None
    raw = (row['deviation'], row['expanded_uncertainty'])
    if not all(isinstance(token, str) and token == token.strip() for token in raw):
        return None
    try:
        deviation, uncertainty = map(Decimal, raw)
    except InvalidOperation:
        return None
    if not deviation.is_finite() or not uncertainty.is_finite() or uncertainty <= 0:
        return None
    return Fraction(deviation), Fraction(uncertainty)


def interval_sign(center, radius):
    if center - radius >= 0:
        return True
    if center + radius < 0:
        return False
    return None


def authorize(row, nominal):
    reading = parse_reading(row, nominal)
    return interval_sign(*reading) if reading is not None else None


def evaluate(provider, report_digest):
    if set(provider) != {'source_sha256', 'comparison', 'rows'}:
        raise ValueError('Only participant readouts may enter the reader')
    if provider['comparison'] != COMPARISON or provider['source_sha256'] != report_digest:
        raise ValueError('Participant envelope disagrees with the pinned BIPM report')
    supplied = provider['rows']
    if tuple(row.get('nominal') for row in supplied) != NOMINALS:
        raise ValueError('Frozen artifact membership or order changed')

    transcript_rows = []
    for index, (nominal, reading) in enumerate(zip(NOMINALS, supplied, strict=True)):
        parsed = parse_reading(reading, nominal)
        if parsed is None:
            raise ValueError('A frozen participant record is invalid')
        foreign = supplied[index - 1]
        controls = {
            'wrong_nominal': authorize(foreign, nominal),
            'stale_epoch': authorize(dict(reading, epoch='different-circulation'), nominal),
            'missing': authorize(None, nominal),
            'wrong_k': authorize(dict(reading, k=1), nominal),
        }
        if any(value is not None for value in controls.values()):
            raise ValueError('An invalid readout issued a witness')
        center, radius = parsed
        transcript_rows.append({
            'nominal': nominal,
            'calibrated': interval_sign(center, radius),
            'point_sign': center >= 0,
            'no_read': None,
            'hard_bound': None,
            'controls': controls,
        })
    boundary = {
        'starts_at_zero': interval_sign(Fraction(1), Fraction(1)),
        'ends_at_zero': interval_sign(Fraction(-1), Fraction(1)),
        'below_zero': interval_sign(Fraction(-2), Fraction(1)),
        'straddles_zero': interval_sign(Fraction(0), Fraction(1)),
    }
    if boundary != {'starts_at_zero': True, 'ends_at_zero': None,
                    'below_zero': False, 'straddles_zero': None}:
        raise ValueError('Interval boundary checks failed')
    return {
        'source_sha256': report_digest,
        'comparison': COMPARISON,
        'rows': transcript_rows,
        'boundary': boundary,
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
        raise ValueError('Participant bytes differ from the custodian handoff')
    manifest = json.loads(args.manifest.read_bytes())
    if manifest['comparison'] != COMPARISON:
        raise ValueError('Wrong report manifest')
    provider = json.loads(raw)
    load_ns = time.perf_counter_ns() - started
    started = time.perf_counter_ns()
    transcript = evaluate(provider, manifest['sha256'])
    evaluate_ns = time.perf_counter_ns() - started
    with args.transcript.open('x', encoding='utf-8') as file:
        file.write(json.dumps(transcript, sort_keys=True, indent=2) + '\n')
    resident = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    metrics = {
        'provider_bytes': len(raw),
        'transcript_bytes': args.transcript.stat().st_size,
        'load_and_digest_ns': load_ns,
        'read_and_control_replay_ns': evaluate_ns,
        'process_peak_rss_bytes': resident if sys.platform == 'darwin' else resident * 1024,
    }
    with args.metrics.open('x', encoding='utf-8') as file:
        file.write(json.dumps(metrics, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    main()

"""Prepare RoboLoc-G observations and a withheld optical reference in separate files."""
import argparse
import bisect
import csv
import hashlib
import io
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from zoneinfo import ZoneInfo

DOI = '10.5281/zenodo.24752871'
DEVELOPMENT = 'zigzag1'
HELD = 'zigzag3'
EPOCHS = range(1, 25)
OPTICAL_SHIFT_S = Fraction('0.0162')
MAX_OBSERVER_S = Fraction('0.050')
MAX_OPTICAL_S = Fraction('0.010')


@dataclass(frozen=True)
class Sample:
    number: int
    timestamp: Fraction
    x_mm: Fraction | None


def exact_decimal(token):
    try:
        value = Decimal(token)
    except (InvalidOperation, TypeError):
        return None
    return Fraction(value) if value.is_finite() else None


def validate_archive(path, pin):
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != pin:
        raise ValueError('Archive does not match its opaque SHA-256 pin')


def member_reader(archive, basename):
    matches = [name for name in archive.namelist() if PurePosixPath(name).name == basename]
    if len(matches) != 1:
        raise ValueError(f'Expected a unique released member {basename}')
    stream = io.TextIOWrapper(archive.open(matches[0]), encoding='utf-8-sig', newline='')
    return matches[0], stream


def require_monotone(samples):
    if not samples or any(a.timestamp >= b.timestamp for a, b in zip(samples, samples[1:])):
        raise ValueError('Expected strictly increasing capture timestamps')


def load_gantry(archive, take):
    basename = f'{take}_ground_truth_optitrack.csv'
    name, stream = member_reader(archive, basename)
    with stream:
        reader = csv.DictReader(stream)
        if not {'time', 'Grua.X'} <= set(reader.fieldnames or ()):
            raise ValueError('Gantry export has no Unix time or platform X')
        samples = []
        for index, row in enumerate(reader, 1):
            moment = exact_decimal(row['time'])
            if moment is None:
                raise ValueError('Invalid time in gantry export')
            samples.append(Sample(index, moment, exact_decimal(row['Grua.X'])))
    require_monotone(samples)
    return samples, name


def capture_origin(meta):
    stamp = meta['Capture Start Time'].strip()
    if not stamp.upper().endswith((' AM', ' PM')):
        suffix = 'PM' if meta['Take Name'].strip().endswith('PM') else 'AM'
        stamp += ' ' + suffix
    date = datetime.strptime(stamp, '%Y-%m-%d %I.%M.%S.%f %p')
    zone = ZoneInfo('Europe/Madrid')
    local = date.replace(tzinfo=zone)
    if local.utcoffset() != local.replace(fold=1).utcoffset():
        raise ValueError('Capture origin is ambiguous in Europe/Madrid')
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    offset = local.astimezone(timezone.utc) - epoch
    return Fraction(offset.days * 86400 + offset.seconds) + Fraction(offset.microseconds, 1000000)


def load_optical(archive, take):
    basename = f'{take}_optitrack.csv'
    name, stream = member_reader(archive, basename)
    with stream:
        reader = (row for row in csv.reader(stream) if any(field.strip() for field in row))
        headers = [next(reader) for _ in range(6)]
        meta = dict(zip(headers[0][::2], headers[0][1::2]))
        # Version 3's CSV exports explicitly say Millimeters, although the
        # broader Zenodo metadata describes the OptiTrack system in meters.
        unit = meta.get('Length Units', '').strip().lower()
        if unit not in {'millimeter', 'millimeters', 'mm'}:
            raise ValueError('Expected millimeters as declared by the pinned OptiTrack export')
        origin = capture_origin(meta)
        xs = [index for index, columns in enumerate(zip(headers[1], headers[2], headers[4], headers[5]))
              if tuple(value.strip() for value in columns) == ('Rigid Body', 'Grua', 'Position', 'X')]
        if len(xs) != 1 or tuple(x.strip() for x in headers[5][:2]) != ('Frame', 'Time (Seconds)'):
            raise ValueError('Expected a unique raw Grua position X and OptiTrack frame/time headers')
        x_index = xs[0]
        samples = []
        for row in reader:
            if not any(row):
                continue
            if len(row) <= x_index:
                raise ValueError('Short OptiTrack row')
            displacement = exact_decimal(row[x_index])
            seconds = exact_decimal(row[1])
            if seconds is None:
                raise ValueError('Invalid OptiTrack relative timestamp')
            samples.append(Sample(
                int(row[0]),
                origin + seconds + OPTICAL_SHIFT_S,
                displacement,
            ))
    require_monotone(samples)
    return samples, name


def nearest(samples, times, epoch, tolerance):
    offset = bisect.bisect_left(times, epoch)
    choices = samples[max(0, offset - 1):offset + 1]
    best = min(choices, key=lambda sample: (abs(sample.timestamp - epoch), sample.timestamp), default=None)
    if best is None or abs(best.timestamp - epoch) > tolerance:
        return None
    return best


def paired_batches(gantry_archive, optical_archive, take):
    gantry, gantry_name = load_gantry(gantry_archive, take)
    optical, optical_name = load_optical(optical_archive, take)
    observer_times = [sample.timestamp for sample in gantry]
    valid_optical = [sample for sample in optical if sample.x_mm is not None]
    optical_times = [sample.timestamp for sample in valid_optical]
    start, stop = observer_times[0], observer_times[-1]
    batches = []
    for index in EPOCHS:
        request_time = start + (stop - start) * Fraction(index, 25)
        observed = nearest(gantry, observer_times, request_time, MAX_OBSERVER_S)
        grade_epoch = observed.timestamp if observed is not None and observed.x_mm is not None else None
        reference = (nearest(valid_optical, optical_times, grade_epoch, MAX_OPTICAL_S)
                     if grade_epoch is not None else None)
        batches.append((index, request_time, observed, reference))
    source = {'gantry_member': gantry_name, 'optical_member': optical_name,
              'gantry_rows': len(gantry), 'optical_rows': len(optical),
              'optical_visible_rows': len(valid_optical)}
    return batches, source


def encode(value):
    return str(value) if value is not None else None


def write_json(path, payload):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(payload, stream, sort_keys=True, indent=2)
        stream.write('\n')
    os.chmod(path, 0o600)


def prepare(args):
    archives = {'GROUND_TRUTH.zip': args.gantry_sha256,
                'OPTITRACK_MEASUREMENTS_CSV.zip': args.optical_sha256}
    common = {'dataset': 'roboloc-g-v3', 'archives_sha256': archives}
    validate_archive(args.gantry, args.gantry_sha256)
    validate_archive(args.optical, args.optical_sha256)
    with ZipFile(args.gantry) as gantry, ZipFile(args.optical) as optical:
        development, development_source = paired_batches(gantry, optical, DEVELOPMENT)
        held, held_source = paired_batches(gantry, optical, HELD)

    errors = [encode(abs(observer.x_mm - optical.x_mm))
              for _, _, observer, optical in development if optical is not None]
    if len(errors) < 8:
        raise ValueError('Insufficient admissible development pairs')

    def exposed(slot, request, observer, optical):
        return {
            'slot': slot,
            'take': HELD,
            'requested_s': encode(request),
            'observer_s': encode(observer.timestamp if observer is not None else None),
            'aligned_reference_s': encode(optical.timestamp if optical is not None else None),
            'estimate_mm': encode(observer.x_mm if observer is not None else None),
        }

    def reserved(rows):
        return [
            {'slot': slot,
             'requested_s': encode(request),
             'observer_s': encode(observer.timestamp if observer is not None else None),
             'observer_row': observer.number if observer is not None else None,
             'observer_x_mm': encode(observer.x_mm if observer is not None else None),
             'aligned_reference_s': encode(optical.timestamp if optical is not None else None),
             'optical_frame': optical.number if optical is not None else None,
             'optical_x_mm': encode(optical.x_mm if optical is not None else None)}
            for slot, request, observer, optical in rows
        ]

    provider = {**common, 'development': {'take': DEVELOPMENT, 'abs_error_mm': errors},
                'held': [exposed(*batch) for batch in held]}
    reference = {**common, 'development_take': DEVELOPMENT, 'held_take': HELD,
                 'development': reserved(development), 'held': reserved(held)}
    receipt = {**common, 'development_source': development_source, 'held_source': held_source,
               'development_requested': len(development), 'development_eligible': len(errors),
               'held_requested': len(held),
               'held_joined': sum(optical is not None for _, _, _, optical in held),
               'compressed_bytes': {'ground_truth': args.gantry.stat().st_size,
                                    'optitrack': args.optical.stat().st_size}}
    write_json(args.provider, provider)
    write_json(args.reference, reference)
    receipt['provider_bytes'] = args.provider.stat().st_size
    receipt['held_reference_bytes'] = args.reference.stat().st_size
    print(json.dumps(receipt, sort_keys=True, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gantry', type=Path)
    parser.add_argument('gantry_sha256')
    parser.add_argument('optical', type=Path)
    parser.add_argument('optical_sha256')
    parser.add_argument('provider', type=Path)
    parser.add_argument('reference', type=Path)
    prepare(parser.parse_args())


if __name__ == '__main__':
    main()

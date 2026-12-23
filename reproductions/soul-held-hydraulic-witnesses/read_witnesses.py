"""Run the frozen exact and abstaining readers without opening reference labels."""
import argparse
import hashlib
import json
import resource
import sys
import time
from collections import Counter
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path


CALIBRATION = tuple(range(1, 257))
HELD = tuple(range(641, 705)) + tuple(range(1281, 1345)) + tuple(range(1921, 1985))
BLOCKS = tuple(range(12))
SAMPLES_PER_BLOCK = 500
ARMS = ('fixed_full', 'chronological_stop', 'ranked_stop', 'no_acquisition')


@dataclass(frozen=True)
class Epoch:
    source: str
    cycle: int
    incarnation: str = 'frozen-uci-archive'
    channel: str = 'PS1'


@dataclass(frozen=True)
class Reading:
    epoch: Epoch
    block: int
    peak: Decimal


def decode_rows(rows, members):
    if tuple(row['cycle'] for row in rows) != members:
        raise ValueError('Frozen membership or order changed')
    indexed = {}
    for row in rows:
        flag = row['flag']
        raw = row['blocks']
        if flag not in (0, 1) or len(raw) != len(BLOCKS):
            raise ValueError('Invalid stability flag or readout count')
        if any(not isinstance(token, str) for token in raw):
            raise ValueError('Readouts must preserve exact decimal strings')
        peaks = tuple(map(Decimal, raw))
        if any(not peak.is_finite() for peak in peaks):
            raise ValueError('Nonfinite pressure readout')
        indexed[row['cycle']] = flag, peaks
    return indexed


def authorize(expected, final_epoch, readings, threshold):
    if expected != final_epoch or not readings:
        return None
    blocks = set()
    above = False
    for reading in readings:
        if reading is None or reading.epoch != expected or reading.block not in BLOCKS:
            return None
        if not isinstance(reading.peak, Decimal) or not reading.peak.is_finite():
            return None
        if reading.block in blocks:
            return None
        blocks.add(reading.block)
        above |= reading.peak >= threshold
    if above:
        return True
    if blocks == set(BLOCKS):
        return False
    return None


def read_cycle(epoch, peaks, order, threshold, may_stop):
    readings = []
    verification_ns = 0
    for block in order:
        reading = Reading(epoch, block, peaks[block])
        started = time.perf_counter_ns()
        if reading.epoch != epoch or reading.block != block:
            raise ValueError('Receiver returned the wrong source, epoch or block')
        reached = reading.peak >= threshold
        verification_ns += time.perf_counter_ns() - started
        readings.append(reading)
        if may_stop and reached:
            break
    started = time.perf_counter_ns()
    decision = authorize(epoch, epoch, readings, threshold)
    verification_ns += time.perf_counter_ns() - started
    return {'blocks': [reading.block for reading in readings], 'decision': decision}, verification_ns


def adverse_controls(source, held, threshold):
    admitted = [cycle for cycle, (flag, _) in held.items() if flag == 0]
    if len(admitted) < 2:
        raise ValueError('A distinct held epoch is required for the stale control')
    races = {}
    for index, cycle in enumerate(admitted):
        expected = Epoch(source, cycle)
        prior = Epoch(source, admitted[index - 1])
        prior_peaks = held[prior.cycle][1]
        block = next((k for k in BLOCKS if prior_peaks[k] >= threshold), 0)
        foreign = Reading(prior, block, prior_peaks[block])
        peaks = held[cycle][1]
        all_reads = [Reading(expected, k, peaks[k]) for k in BLOCKS]
        positive = next((reading for reading in all_reads if reading.peak >= threshold), None)
        actionable = [positive] if positive is not None else all_reads
        first, *rest = actionable
        wrong_channel = replace(first, epoch=replace(expected, channel='PS2'))
        changed = replace(expected, incarnation='reopened')
        if authorize(expected, expected, actionable, threshold) is None:
            raise AssertionError('Malformed control must alter an otherwise sufficient read')
        gated = {
            'foreign': authorize(expected, expected, [foreign], threshold),
            'wrong_channel': authorize(expected, expected, [wrong_channel, *rest], threshold),
            'missing': authorize(expected, expected, [None, *rest], threshold),
            'changed_incarnation': authorize(expected, changed, actionable, threshold),
        }
        if any(value is not None for value in gated.values()):
            raise AssertionError('Invalid readout authorized a decision')
        # Numerators over four for P(report=0/1 | true block indicator).
        channel = {False: (3, 1), True: (1, 3)}
        positive_weights = channel[peaks[0] >= threshold]
        noisy_targets = [{target for target in (False, True)
                          if any(channel[indicator][report] for indicator in channel
                                 if target or not indicator)}
                         for report in (0, 1)]
        valve_targets = {label == 100 for label in (73, 80, 90, 100)}
        races[cycle] = {
            'cycle': cycle, 'foreign_cycle': prior.cycle, 'foreign_block': block,
            'unguarded_positive': foreign.peak >= threshold, 'guarded': gated,
            'shared_support_numerators_for_0_and_1': positive_weights,
            'noisy_decisions': [next(iter(values)) if len(values) == 1 else None
                                for values in noisy_targets],
            'valve_decision': next(iter(valve_targets)) if len(valve_targets) == 1 else None,
        }
    return races


def run(provider):
    source = provider['source_sha256']
    calibration = decode_rows(provider['calibration'], CALIBRATION)
    held = decode_rows(provider['held'], HELD)
    admitted_calibration = [peaks for flag, peaks in calibration.values() if flag == 0]
    if not admitted_calibration:
        raise ValueError('Frozen calibration contains no admitted cycles')
    started = time.perf_counter_ns()
    maxima = sorted(max(peaks) for peaks in admitted_calibration)
    threshold = maxima[(len(maxima) - 1) // 2]
    threshold_ns = time.perf_counter_ns() - started
    started = time.perf_counter_ns()
    support = Counter(index for peaks in admitted_calibration
                      for index, peak in enumerate(peaks) if peak >= threshold)
    rank = tuple(sorted(BLOCKS, key=lambda index: (-support[index], index)))
    rank_ns = time.perf_counter_ns() - started

    timings = dict.fromkeys(ARMS, 0)
    verification = dict.fromkeys(ARMS, 0)
    rows = []
    for cycle, (flag, peaks) in held.items():
        outcomes = {}
        for arm in ARMS:
            if flag or arm == 'no_acquisition':
                outcomes[arm] = {'blocks': [], 'decision': None}
                continue
            order = rank if arm == 'ranked_stop' else BLOCKS
            started = time.perf_counter_ns()
            outcomes[arm], verified_ns = read_cycle(
                Epoch(source, cycle), peaks, order, threshold, arm != 'fixed_full'
            )
            timings[arm] += time.perf_counter_ns() - started
            verification[arm] += verified_ns
        rows.append({'cycle': cycle, 'flag': flag, 'outcomes': outcomes})
    controls = adverse_controls(source, held, threshold)
    transcript = {
        'source_sha256': source,
        'admitted_calibration': len(admitted_calibration),
        'threshold': str(threshold), 'rank': rank,
        'rank_support': [support[k] for k in BLOCKS],
        'rows': rows, 'controls': list(controls.values()),
    }
    return transcript, {
        'threshold_ns': threshold_ns, 'training_order_ns': rank_ns,
        'arm_ns': timings, 'arm_verification_ns': verification,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('provider', type=Path)
    parser.add_argument('transcript', type=Path)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--provider-sha256', required=True)
    parser.add_argument('--metrics', type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    raw = args.provider.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.provider_sha256:
        raise ValueError('Prepared observations do not match the custodian receipt')
    provider = json.loads(raw)
    manifest = json.loads(args.manifest.read_text())
    if provider['source_sha256'] != manifest['sha256']:
        raise ValueError('Prepared observations do not match the frozen source')
    provider_load_ns = time.perf_counter_ns() - started
    transcript, measurements = run(provider)
    args.transcript.write_text(json.dumps(transcript, sort_keys=True, separators=(',', ':')) + '\n')
    measurements['provider_load_ns'] = provider_load_ns
    measurements['provider_bytes'] = args.provider.stat().st_size
    measurements['transcript_bytes'] = args.transcript.stat().st_size
    resident = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    measurements['process_peak_rss_bytes'] = resident if sys.platform == 'darwin' else resident * 1024
    args.metrics.write_text(json.dumps(measurements, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    main()

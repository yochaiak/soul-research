# Cycle 58 exact stream checks

The released Engine evaluates finite projective programs using checked signed 128-bit arithmetic. A certified raw affine segment may use a recurrence. An explicit list with unchanged endpoints can have changed interior observations, so the current list must qualify before the recurrence runs. [Cycle 58 summary](https://yochaiak.github.io/soul-research/updates.html#cycle-58) · [Released segment semantics](https://github.com/yochaiak/soul-engine/blob/v0.2.0-rc.2/docs/PROJECTIVE-SEGMENTS.md)

## Run offline

Use Python 3.12 or later, Rust 1.97.1 and Cargo with the native toolchain already available. Obtain the named source archive once. The runner checks its published SHA-256, builds in a temporary directory and invokes Cargo in offline mode. [Engine rc.2 source archive](https://github.com/yochaiak/soul-engine/releases/download/v0.2.0-rc.2/SOUL-Engine-0.2.0-rc.2-SOURCE.tar.gz) · [Published checksums](https://github.com/yochaiak/soul-engine/releases/download/v0.2.0-rc.2/SHA256SUMS)

From this directory, replace the archive path with the location of that file.

```sh
python3 -IBS verify.py /path/to/SOUL-Engine-0.2.0-rc.2-SOURCE.tar.gz > replay.txt
diff -u expected.txt replay.txt
python3 -IBS verify.py /path/to/SOUL-Engine-0.2.0-rc.2-SOURCE.tar.gz --bench
```

## Exact evidence

The six workloads specify the fixed law, raw coordinates, length and optional changed point in [workloads.tsv](workloads.tsv). The first two lists reproduce the released example. Both have endpoints `(-2,1)` and `(2,1)`. In the genuine progression, the reciprocal applied twice must preserve the first pole at index 2. The explicit list with center `(9,1)` must refuse the segment certificate and return the live value `9/1`. The same genuine progression also passes when supplied as a compact start, step and length.

| Explicit input | Points | Distinct points inspected during segment qualification | Certificate | First typed refusal, zero-based index |
| --- | ---: | ---: | --- | --- |
| Example | 5 | 5 | Yes | 2, pole |
| Center drift | 5 | 4 | NonAffine | — |
| Invalid input | 5 | 4 | NonAffine | 2, invalid coordinate |
| Overflow before cancellation | 3 | 3 | Unproved | 1, overflow |
| Long affine | 8,193 | 8,193 | Yes | 4,096, pole |
| Penultimate drift | 8,193 | 8,193 | NonAffine | 4,096, pole |

The inspected-point counts are derived from the pinned constructor. It reads both endpoints, derives the step from the first two points and checks later points until the first mismatch. They exclude subsequent exact evaluation and verification. When the input directly supplies the whole progression as a declaration, its certificate consumes the compact description. [Pinned constructor](https://github.com/yochaiak/soul-engine/blob/v0.2.0-rc.2/core/src/polynomial/projective/program/segment.rs#L70)

The Python oracle evaluates each stage with exact fractions and checks every signed multiplication, sum and normalized coordinate. It builds a receipt of one status byte and two little-endian signed 128-bit words per record. The Rust literal evaluator, generic compiled evaluator, reciprocal specialization and segment evaluator each compare every ordered byte of all **16,404** records. A reduction-equivalent noncanonical payload, changed status or payload, swapped records, bad length and a finite value substituted for a typed refusal give **164** rejected verifier comparisons. The fixture for `2x` followed by `x/2` preserves the first checked overflow even though their unbounded composition is the identity.

## Timed comparison

The same in-memory current program, raw input list and expected bytes are available to all timed arms.

- **Compiled** composes the program once with its pole and width guards and checks every point.
- **Specialized** recognizes two reciprocal stages from their coefficients. It checks positive-denominator inputs by canonical reduction with a retained zero pole. It uses checked literal evaluation for inputs outside its safe range and the same generic compiled evaluator for other programs.
- **Segment** checks the current explicit list, compiles the segment if eligible and uses the original checked evaluator after refusal. It charges the failed scan and fallback in the same lifetime.

All three arms time their proof acquisition, full receipt comparison and disposal. The program acquisition, fixture creation, read of the completed receipt, external oracle, malformed controls and executable build are shared setup outside the timer. Each run has twelve counterbalanced repeats with each of the six possible arm orders used twice. No segment proof or compiled program persists across repeats. Output rows are `timing fixture repeat compiled_ns specialized_ns segment_ns`.

The public fixtures independently exercise the same issues with the released Engine methods. The original 20-case, six-arm periodic implementation and its full raw panel are outside the public release archive. The public Cycle 58 summary reports how many cases cleared its preset margin. The following timings measure the distinct six-case public replay. [Original public result](https://yochaiak.github.io/soul-research/updates.html#cycle-58)

Two runs on macOS 26.2 ARM64 with Rust 1.97.1 and Python 3.14.6 ran with network access denied. The medians below are in microseconds. They represent the entire timed verifier call on the fixture and include proof refusal where applicable. The [paired raw timings](timings.tsv) record all 144 pairs of corresponding observations for any two arms, with no outlier removal.

| Workload | Compiled, run 1 / 2 | Specialized, run 1 / 2 | Segment, run 1 / 2 |
| --- | ---: | ---: | ---: |
| Example | 0.167 / 0.167 | 0.042 / 0.042 | 0.125 / 0.083 |
| Center drift | 0.167 / 0.166 | 0.083 / 0.042 | 0.167 / 0.167 |
| Invalid input | 0.167 / 0.125 | 0.042 / 0.042 | 0.166 / 0.125 |
| Overflow before cancellation | 0.167 / 0.125 | 0.167 / 0.125 | 0.125 / 0.084 |
| Long affine | 115.355 / 116.959 | 47.292 / 54.938 | 65.500 / 70.584 |
| Penultimate drift | 117.209 / 118.146 | 48.854 / 54.604 | 224.438 / 217.500 |

The descriptive gate for this panel uses three conditions. The median paired saving must clear both 100 ns and 5% of the comparator median, with at least nine faster repetitions out of twelve. Only the long affine segment clears it against the generic compiled arm in both runs. No case clears it against the equally informed conventional specialization. The penultimate drift forces a scan and fallback, whose median cost is about 1.8–1.9 times the generic compiled arm. These are host-local synthetic measurements.

# COMPRESS-002 paid-residual development result

The Engine and conventional finite-difference implementation generated identical archives, candidate models and block selections on all six frozen development panels. The [frozen protocol](../PAID-RESIDUAL-PROTOCOL.md) specifies the input construction, acceptance, byte accounting and budgets.

Household voltage used **12,415 bytes**, including **204 framing bytes** and **12,211 residual-frame bytes**. All 512 acquired affine and quadratic attempts failed the exact four-anchor condition. Of the 64 blocks, 63 chose first differences and one chose second differences. The full fixed-difference ablation used the same 12,415 bytes. Whole-stream delta plus Zstandard used 7,509 native bytes and 7,513 bytes after adding the CRC over original bytes. The intervention failed its development acceptance on unmodified voltage.

Every input below is a 16,384-byte typed stream. All reported archive bytes include original-byte integrity or an equivalent native integrity check.

| Panel | RPR1 literal | RPR1 fixed delta | RPR1 fixed delta/delta² | RPR1 Engine and conventional | Whole-source Zstd | Whole-stream delta + Zstd | Whole-stream delta² + Zstd |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Voltage | 16,588 | 12,416 | 12,415 | 12,415 | 8,627 | 7,513 | 7,839 |
| Voltage with three altered readings | 16,588 | 12,418 | 12,417 | 12,417 | 8,629 | 7,522 | 7,849 |
| Pseudorandom | 16,588 | 16,588 | 16,588 | 16,588 | 16,397 | 16,405 | 16,405 |
| Clock | 16,588 | 1,804 | 1,804 | 1,804 | 10,122 | 37 | 37 |
| Jittered clock | 16,588 | 1,841 | 1,841 | 1,841 | 10,122 | 65 | 69 |
| Quadratic with three exceptions per block | 16,588 | 9,164 | 3,148 | 3,148 | 227 | 170 | 79 |

Every acquisition arm selected fixed or literal modes. The forced quadratic diagnostic recovered all 64 models and paid for every exception. It used 3,404 bytes, including 1,536 model bytes, compared with 3,148 bytes for fixed second differences. Pseudorandom input triggered 64 literal fallbacks and was 200 bytes larger than integrity-normalized raw. The uniform timestamp format used 20 bytes and rejected the perturbed clock as specified. The jittered clock round-tripped from the 65-byte normalized whole-stream delta archive.

## Native Sprintz comparison

Both 16-bit specialist modes ran on Linux x86-64 with AVX2 and BMI2. The archive sizes below include the native metadata, a four-byte lane-layout tag and the four-byte CRC over the original i32 samples. A Rosetta functional replay reproduced the input and archive digests for all 30 control rows, all 12 development rows and all four paired rows. The [native receipt](receipts/sprintz-linux-x86_64.json) records the build pin, flags and five measured repetitions per panel and mode.

| Panel | Sprintz Delta | Sprintz XFF/FIRE |
| --- | ---: | ---: |
| Voltage | 6,624 | 6,627 |
| Voltage with three altered readings | 6,624 | 6,627 |
| Pseudorandom | 16,912 | 16,912 |
| Clock | 1,576 | 2,087 |
| Jittered clock | 1,580 | 2,087 |
| Quadratic with three exceptions per block | 5,140 | 5,141 |

The paired voltage comparison used identical verified timestamp archives for all value encodings. With a 20-byte uniform clock, RPR1 Engine used 12,445 bytes and Sprintz Delta used 6,654 bytes including the pair header. With the 65-byte jittered clock, they used 12,490 and 6,699 bytes. Both restored the complete interleaved source.

## Verification and provenance

The Rust tests cover origin translation, fourth-anchor checks, frame boundaries, corruption, and paid exceptions. The separate Python encoder and reader check exact archives, reconstruction, wire accounting, candidate coefficients, selected anchors and fit and frame limits. Both five-repetition macOS reruns reproduced the same exact archive digests and non-timing proposal traces. A separate verification run checked all 31 Rust panel/arm combinations twice with its own input parsing. The [macOS receipt](receipts/development-macos-arm64.json) reports per-panel runs and the [proposal trace](receipts/proposals.json.gz) preserves every proposal and refusal. The macOS and [native Linux receipts](receipts/development-linux-x86_64.json) agree across 56 successful shared rows and the expected jittered-clock refusal. Both receivers used commit `3096a86fe854ec8eaa4b4aa93af248faccccd46a`. The first hosted setup attempt stopped before scoring because the Zstandard CLI build required a static library. The retry built both library variants and passed.

The shared measurement includes process startup and transport. On Linux, voltage median end-to-end times were 5.052 ms for Engine, 4.676 ms for the matched conventional arm, 5.302 ms for whole-stream delta plus Zstandard and 7.278 ms for Sprintz Delta. The native shared runner observed a conservative combined RSS bound of 66,117,632 bytes. The Sprintz wrapper pins one CPU and caps its codec process address space at 64 MiB. The runners use different subprocess transport and memory measurement.

The study reuses the first 4,096 rows and the exact UCI archive digest from the [original development run](../README.md). The upstream household data is CC BY 4.0. It remains external to the repository. The development result leaves the M1 scoring gate open and keeps the held cohorts unopened.

## Reproduce

Use Rust 1.97.1, Python 3.11 or later, and Zstandard CLI and shared library 1.5.7. Set `SOUL_ZSTD_LIB` to the shared library path when it is outside standard locations. Retrieve the ZIP from the linked [UCI archive](https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip).

```sh
cd reproductions/soul-compress-002
shasum -a 256 -c paid-residual-protocol.sha256
cd paid-residual
cargo build --release --locked
cargo test --offline --locked
python3 -B test_independent.py -v
python3 -B experiment.py score /path/to/uci.zip \
  --receipt /tmp/paid-residual-receipt.json \
  --trace /tmp/paid-residual-trace.json.gz \
  --export-clocks /tmp/paid-residual-clocks
```

Use the [Sprintz receiver instructions](sprintz/README.md) for the specialized comparison. To compare the committed evidence across receivers, run:

```sh
python3 -B verify_receipts.py receipts/development-macos-arm64.json \
  receipts/development-linux-x86_64.json receipts/sprintz-linux-x86_64.json \
  receipts/sprintz-rosetta-functional.json
```

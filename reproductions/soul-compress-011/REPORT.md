# COMPRESS-011 native directory comparison

All three Rust receivers exactly restored the same development archives and chunks. Adaptive u16 used **248 and 56 fewer native retained bytes** than typed u32 at 64 and 256 samples per frame. Stride-eight packed used the fewest bytes overall. Every paired timing range crossed zero.

| Samples per frame | Common archive | Retained layout | Inline bytes | Vector capacity bytes | Total retained bytes |
| ---: | ---: | --- | ---: | ---: | ---: |
| 64 | 12,568 | Typed u32 | 120 | 760 | 880 |
| 64 | 12,568 | Adaptive u16 | 120 | 512 | 632 |
| 64 | 12,568 | Packed | 120 | 453 | **573** |
| 256 | 10,006 | Typed u32 | 120 | 184 | 304 |
| 256 | 10,006 | Adaptive u16 | 120 | 128 | 248 |
| 256 | 10,006 | Packed | 120 | 121 | **241** |

The inline ledger charges 20 bytes of metadata, 72 bytes for the table enum, its selectors and vector headers, 24 bytes for the CRC vector header, and four bytes of alignment padding. The packed heap charge includes 28 and four checkpoint bytes. Both adaptive development arms used u16 relative starts and u16 centered restart differences. Their offset and restart vectors held 63 or 15 values each and reserved 64 or 16 entries. The two vectors therefore paid four bytes of spare capacity combined per directory. Allocator bookkeeping and transient buffers are outside these retained bytes.

The 64-sample archive pays 13 header, 44 offset, 125 restart, 256 checksum and 12,130 payload bytes. The 256-sample archive pays 13, 18, 35, 64 and 9,876 bytes for the same components. Wire parameter and padding charges are in the machine-readable receipt. All three receivers use the same complete wire, with zero serialized checkpoint and selector bytes.

## Seeks, exactness and failure checks

Each arm read 438 or 130 metadata bytes at setup, and 12,956 or 40,883 application bytes over setup and the 65-request workload. Requests read only overlapping frame extents. A separate archive fingerprint read cost one full archive and the reference read cost 16,384 bytes in each native process. Those provenance reads are outside per-trial counters. Every logical prefix tied.

Seven Rust synthetic tests and independent executable controls exercised malformed widths and padding, strict compressed frame limits, exact mixed u16/u32 selection at 65,535 and 65,536, and unsigned endpoints. Two valid synthetic DFR8 archives forced the wide restart fallback and passed full and crossing chunk restoration. Offset fallback was verified on synthetic descriptors because the file limit makes it unreachable in the scored workload. Corruption in skipped frames preserved the untouched chunk, and touched or full restores detected the relevant errors.

The independent verifier reconstructed both archive wires, checked six full restores and **390 exact chunk outputs and absolute seek/read spans**, verified complete and retained byte accounting, and reconciled the timing equations. There were zero scored and independent failures. The held-out and different-site suites stayed closed. [Freeze](https://github.com/yochaiak/soul-research/issues/77#issuecomment-7951704248) · [Primary receipt](receipts/development-macos-arm64.json) · [Independent receipt](receipts/independent.json)

## Native timing

| Samples per frame | Typed / packed / adaptive median setup, µs | Adaptive saving vs typed, paired µs | Adaptive saving vs packed, paired µs | Packed saving vs typed, paired µs |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 13.46 / 13.71 / 14.83 | −0.37 [−6.12, +3.04] | +1.87 [−1.62, +5.46] | −2.24 [−11.58, +3.55] |
| 256 | 13.79 / 16.63 / 15.17 | −6.79 [−27.99, +33.17] | +2.46 [−23.04, +17.41] | −4.95 [−9.93, +15.76] |

Paired times include setup and the full 65-request workload. Positive values favor the layout listed first in each contrast. Adaptive beat packed in three and four of five trials, and beat typed in two of five at each size. The ranges crossed zero in all six paired comparisons. Native peak RSS was 3,899,392 bytes across the separate frame-size processes. The staging Python wrapper peaked at 34,652,160 bytes. Full restore stages and individual request-prefix measurements are in the receipt. These measurements concern this release build and local receiver.

## Scientific attribution

This is Production Engineering and Optimization. People supplied all three directory representations, the width cutoffs, checkpoint stride and reconstruction code. No acquisition code runs in any arm, so removing SOUL leaves the same receiver and no attributable byte gain. The matched comparisons are between the three conventional directory implementations. The experiment demonstrated no new Engine capability. [Primary fundamental workstream](https://github.com/yochaiak/soul-research/issues/78)

## Reproduce

Use Rust 1.97.1, pinned Zstandard 1.5.7, Python 3.11, and the [frozen source](PROTOCOL.md).

```sh
cd reproductions/soul-compress-011
shasum -a 256 -c protocol.sha256
cargo test --locked
cargo build --release --locked
binary="$PWD/target/release/compress011-native"
python3.11 -B independent.py --self-test --binary "$binary"
frozen=49ece2d9246fe69d2e9a7ad01843bb3c0eba5ff0
scratch="$(mktemp -d)"
python3.11 -B run.py /path/to/uci.zip --binary "$binary" --frozen-commit "$frozen" \
  --scratch "$scratch/archives" --receipt "$scratch/primary.json"
python3.11 -B independent.py --source /path/to/uci.zip --binary "$binary" --frozen-commit "$frozen" \
  --scratch "$scratch/archives" --primary "$scratch/primary.json" --receipt "$scratch/independent.json"
```

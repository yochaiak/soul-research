# COMPRESS-010 adaptive narrow typed directories

Both development archives used u16 offsets and centered u16 restart deltas. Adaptive state retained **205 and 13 fewer attributed CPython bytes** than direct u32, and **61 and 9 more** than checkpointed packing, at 64 and 256 samples per frame. It was faster than packed in the median setup-inclusive workload at both sizes. The direct u32 baseline had the lowest paired median at both sizes.

| Samples per frame | Common archive | Retained layout | Content bytes | Attributed CPython bytes |
| ---: | ---: | --- | ---: | ---: |
| 64 | 12,568 B | Typed u32 | 780 | 1,103 |
| 64 | 12,568 B | Checkpointed packed | 473 | **837** |
| 64 | 12,568 B | Adaptive typed | 534 | 898 |
| 256 | 10,006 B | Typed u32 | 204 | 527 |
| 256 | 10,006 B | Checkpointed packed | 141 | **505** |
| 256 | 10,006 B | Adaptive typed | 150 | 514 |

The archive pays 13 header, 44 offset, 125 restart, 256 checksum and 12,130 payload bytes at 64 samples. At 256 it pays 13, 18, 35, 64 and 9,876 bytes for the same components. All arms use the same byte-identical predecessor archive at each size. No checkpoint or adaptive selector bytes are serialized. Packed runtime checkpoints cost 28 or 4 bytes.

Adaptive content bytes include 20 fixed metadata bytes, two selectors, a four-byte u32 restart minimum, offset and restart slabs of 126 bytes each at 64 samples or 30 each at 256, and complete u32 CRC slabs of 256 or 64 bytes. The restart minima were 229,080 and 229,630 respectively. The CPython totals separately charge actual containers, integers and byte arrays with identity deduplication. The primary peak RSS was 33,898,496 bytes and the independent peak was 32,735,232 bytes.

## Direct seeks and fallbacks

Every arm read 438 or 130 directory bytes once at setup and 12,956 or 40,883 total logical bytes for the 65-request workload. Every arm returned 4,160 rows, decoding 4,224 or 16,896 rows of overlapping frames and reading 12,518 or 40,753 payload bytes. All logical prefixes tied. Adaptive lookup visited at most two typed offsets, one restart, one restart minimum, one CRC and two selectors per selected frame. It used no checkpoint or gap traversal.

The 65,535 and 65,536 accessor controls exercised all four combinations of narrow and wide tables with exact unsigned arithmetic, including values near u32 maximum. Two valid synthetic DFR8 archives forced u32 restart fallback with u16 offsets. Their full and crossing chunk restores were exact and passed touched versus skipped corruption controls. Offset fallback was exercised independently on synthetic directory descriptors. The scored archive size cap excludes offset overflow in this workload. Neither development archive needed fallback.

## Receiver timing

| Samples per frame | Typed / packed / adaptive setup medians, µs | Adaptive saving vs packed, paired µs | Adaptive saving vs u32, paired µs |
| ---: | ---: | ---: | ---: |
| 64 | 74.5 / 106.2 / 84.5 | +92.1 [−275.7, +133.1] | −41.8 [−398.7, −6.0] |
| 256 | 48.0 / 56.5 / 54.3 | +88.0 [+68.3, +128.2] | −7.2 [−26.3, +33.2] |

Paired values are medians and ranges over five runs. Positive values indicate adaptive completed the setup-inclusive workload sooner. Adaptive beat packed in four of five runs at 64 samples and all five at 256. It beat u32 in zero and two runs, respectively. The adaptive conversion medians were 14.9 and 8.2 µs, versus 5.0 and 3.8 µs for u32 and 37.1 and 13.5 µs for packed. Full restore timings and all request-prefix crossovers are retained in the primary receipt. These timings apply to the local CPython receiver.

## Independent verification

The independent parser regenerated both exact prior DFR8 archives, verified all six complete restores and 390 exact unbuffered chunk outputs and spans, and checked all 240 frame paths. It independently checked both fallback branches, selectors and retained slabs, complete byte ledgers and timing arithmetic. No restore, accounting or verification failures occurred. Held-out and different-site data stayed closed. [Pre-score freeze](https://github.com/yochaiak/soul-research/issues/75#issuecomment-7951204106) · [Primary receipt](receipts/development-macos-arm64.json) · [Independent receipt](receipts/independent.json)

## Reproduce

Use CPython 3.11.13 for both receivers, Zstandard 1.5.7 and the source pinned in the [protocol](PROTOCOL.md).

```sh
cd reproductions/soul-compress-010
shasum -a 256 -c protocol.sha256
python3.11 -B -m unittest -v test_directory.py test_run.py
python3.11 -B independent.py --self-test
frozen=2573f2b1a50944a68a789f1b22210fb6dda2d281
scratch="$(mktemp -d)"
python3.11 -B run.py /path/to/uci.zip --frozen-commit "$frozen" \
  --scratch "$scratch/archives" --receipt "$scratch/primary.json"
python3.11 -B independent.py --source /path/to/uci.zip --frozen-commit "$frozen" \
  --scratch "$scratch/archives" --primary "$scratch/primary.json" \
  --receipt "$scratch/independent.json"
```

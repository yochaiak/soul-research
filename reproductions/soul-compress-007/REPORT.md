# COMPRESS-007 packed directory and validated reuse

The packed DFP7 indexes cut the complete **64- and 256-sample archives by 208 and 42 bytes**, respectively. Validated reuse preserved those savings and removed repeated directory reads. An independent implementation reconstructed both full archives and verified 520 request outputs with exact extent accounting. This experiment measured only the frozen development Voltage prefix.

| Frame samples | Complete DFA4 → DFP7 | Index bytes | Cold directory bytes | Cold first request, including payload | Retained Python graph, either reused directory |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 12,903 → 12,695 | 252 → 44 | 773 → 565 | 969 → 761 | 8,444 |
| 256 | 10,073 → 10,031 | 60 → 18 | 197 → 155 | 818 → 776 | 2,696 |

Each archive pays 13 header bytes. At 64 samples it pays 252 restart bytes, 256 frame-checksum bytes and 12,130 payload bytes. At 256 it pays 60 restart bytes, 64 checksum bytes and 9,876 payload bytes. The charged compact index includes the mode, minimum, width and packed fields, including five and seven trailing padding bits. The original residual frames were copied verbatim. The two reuse arms retained 781 and 205 bytes under the reference semantic count, including explicit offsets, restarts, checksums, header and payload extents. The reread arms retained no directory between requests.

## Repeated chunk access

| Frame samples | DFA4 reread | DFA4 reuse | DFP7 reread | DFP7 reuse | Payload bytes in each arm | Decoded rows in each arm |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 62,763 | 13,291 | 49,243 | 13,083 | 12,518 | 4,224 |
| 256 | 53,558 | 40,950 | 50,828 | 40,908 | 40,753 | 16,896 |

The table counts application read bytes across the 65 requests and setup. All arms returned the same 4,160 rows. Seeks and read spans selected exactly the overlapping frames. All reuse paths saved bytes starting at request two. Packing saved bytes from request one. Packing plus reuse saved **49,680 and 12,650 logical bytes** against DFA4 reread, and **208 and 42 bytes** against DFA4 reuse. Filesystem readahead and physical disk activity are outside these counts.

## Receiver cost

| Frame samples | Raw → packed validation, µs | Raw → packed setup with reuse, µs | DFA4 reread / reuse, ms | DFP7 reread / reuse, ms |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 25.5 → 42.3 | 44.3 → 57.8 | 2.519 / 1.004 | 3.505 / 1.001 |
| 256 | 11.8 → 19.3 | 30.0 → 38.5 | 2.846 / 2.259 | 3.316 / 2.240 |

These are medians of five repetitions in the same Python receiver. Workload totals include setup and all requests. Packed reread was slower in every paired trial, with median penalties of 979 and 393 µs. Packed reuse versus raw reuse yielded paired savings of 18.0 µs at 64 samples and −12.3 µs at 256. The respective ranges were −14.7 to +48.8 µs and −82.4 to +142.5 µs. Both ranges crossed zero. For DFP7, reuse paid its timing cost by request two in all five repetitions at either frame size. The complete restore times appear in the primary receipt. One repack took 35.2 and 18.8 µs, respectively. Peak RSS was 30,441,472 bytes in the primary run and 30,392,320 bytes in the matched independent replay.

## Independent checks and failures

The independent implementation parsed the packed fields, reconstructed the exact prior DFA4 bytes and verified every frame, full restore, chunk digest and expected payload read span. It checked the primary timing crossover arithmetic and exact raw counters from COMPRESS-005. Twelve synthetic corruption and bounds conditions passed, including touched-frame rejection and exact reads that skip unrelated damage. The initial independent run used CPython 3.14.6 while the primary used 3.11.13. At both frame sizes the first audit rejected the attributed-memory value because the five tuples in the retained graph cost eight additional bytes each on 3.14.6. The matched 3.11.13 replay verified both memory values and every other check on the original scored artifacts. The primary run and matched verification had zero failures. Held-out and different-site data stayed closed. [Primary receipt](receipts/development-macos-arm64.json) · [Matched independent receipt](receipts/independent.json) · [Initial independent failure](receipts/independent-initial-python314.json) · [Failure and recovery log](https://github.com/yochaiak/soul-research/issues/70#issuecomment-7950148571)

## Reproduce

Use the same CPython interpreter for both commands to reproduce attributed memory. The scored run used CPython 3.11.13, Zstandard 1.5.7 and macOS arm64. The source is pinned in the [protocol](PROTOCOL.md). [Pre-score freeze](https://github.com/yochaiak/soul-research/issues/70#issuecomment-7950126198)

```sh
cd reproductions/soul-compress-007
shasum -a 256 -c protocol.sha256
python3.11 -B -m unittest -v test_run.py
python3.11 -B independent.py --self-test
frozen=f73c98e8451bd6c745aabff4f36b2e71284b79d6
scratch="$(mktemp -d)"
python3.11 -B run.py /path/to/uci.zip --frozen-commit "$frozen" \
  --scratch "$scratch/archives" --receipt "$scratch/primary.json"
python3.11 -B independent.py --frozen-commit "$frozen" --source /path/to/uci.zip \
  --archives "$scratch/archives" --primary "$scratch/primary.json" --receipt "$scratch/independent.json"
```

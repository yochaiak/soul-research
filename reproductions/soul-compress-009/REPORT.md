# COMPRESS-009 checkpointed packed directories

All three retained directories restored the same full archives and exact chunks. Checkpointed packing retained the fewest bytes. Its additional savings over fixed-width typed state were **266 attributed Python bytes at 64 samples per frame** and **22 bytes at 256 samples**. Its median setup-inclusive workload took **116.6 and 86.9 µs longer** than typed lookup, respectively.

| Samples per frame | Common archive | Retained directory | Content bytes | Attributed CPython bytes | Runtime checkpoint bytes |
| ---: | ---: | --- | ---: | ---: | ---: |
| 64 | 12,568 B | Expanded | 1,040 | 8,444 | 0 |
| 64 | 12,568 B | Typed | 780 | 1,103 | 0 |
| 64 | 12,568 B | Packed, stride 8 | **473** | **837** | 28 |
| 256 | 10,006 B | Expanded | 272 | 2,696 | 0 |
| 256 | 10,006 B | Typed | 204 | 527 | 0 |
| 256 | 10,006 B | Packed, stride 8 | **141** | **505** | 4 |

The fixed-width content ledger charges each stored scalar or expanded table element as four bytes. The attributed graph separately charges actual CPython tuples, integers and byte arrays, deduplicated by object identity. The 64-sample archive pays 13 header, 44 offset, 125 restart, 256 checksum and 12,130 payload bytes. The 256-sample archive pays 13, 18, 35, 64 and 9,876 bytes for the same components. Packed offset and restart bytes include their mode, minimum, width, fields and padding. All arms use the exact COMPRESS-008 global archive, with **zero serialized checkpoint bytes**. See the receipts for the wire and retained component ledgers.

## Direct seeks and lookup work

All three strategies read **438 and 130 directory bytes** at setup and **12,956 and 40,883 total logical bytes** respectively over 65 requests. They returned 4,160 rows, decoding 4,224 and 16,896 rows because requests restore their overlapping compressed frames first. Each path touched 66 frames in total per workload. All request prefixes tied in logical bytes. Only selected compressed frames were read.

The stride-eight arm unpacked 231 prefix gap fields at each frame size, plus 65 and 62 current gap fields and 65 and 62 restart fields. It read 58 and 32 stored checkpoint words. Frame zero starts from the implicit zero checkpoint. All individual frame accesses stayed within seven preceding gaps, one current gap and one restart field. The typed baseline used direct u32 loads and derived lengths from the adjacent offset or terminal extent.

## Receiver timing

| Samples per frame | Expanded / typed / packed setup medians, µs | Typed penalty vs expanded, µs | Packed penalty vs expanded, µs | Packed penalty vs typed, µs |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 71.7 / 74.6 / 107.8 | 31.2 [10.1, 51.6] | 147.7 [140.4, 164.3] | 116.6 [106.2, 130.3] |
| 256 | 67.0 / 68.4 / 80.6 | 79.2 [18.2, 149.2] | 138.3 [89.4, 236.1] | 86.9 [−38.7, 120.1] |

Penalties are the paired medians and ranges over five measured setup-inclusive workloads in the same local CPython receiver. The common parser validates the full directory once. Packed conversion then compares its captured fields with that transient expanded directory and constructs the checkpoints. Its median conversion took 37.4 and 16.1 µs. Expanded beat both compact arms across all trial totals. Packed beat typed once at 256 samples, with a sustained crossover from request seven in that trial. It never beat typed over a complete 64-sample workload. Complete full-restore timing and request series are in the primary receipt. Peak process RSS was 33,488,896 bytes in the primary run and 33,243,136 bytes in the independent replay.

## Independent verification

The independent parser regenerated both exact prior DFR8 archives, verified **six complete restores and 390 exact chunk restores**, and reconciled every selected read span, retained byte ledger, checkpoint bound and timing crossover. It checked 240 frame descriptors across the three receivers. Synthetic tests included empty and partial final archives, checkpoint crossings, malformed packed fields, zero-width fields, invalid range bounds and touched versus skipped corruption. There were zero scored or verification failures. The held-out and different-site suites stayed closed. [Signed freeze](https://github.com/yochaiak/soul-research/issues/73#issuecomment-7950886521) · [Primary receipt](receipts/development-macos-arm64.json) · [Independent receipt](receipts/independent.json)

## Reproduce

Use CPython 3.11.13 for both receivers, Zstandard 1.5.7 and the source pinned in the [protocol](PROTOCOL.md).

```sh
cd reproductions/soul-compress-009
shasum -a 256 -c protocol.sha256
python3.11 -B -m unittest -v test_directory.py test_run.py
python3.11 -B independent.py --self-test
frozen=57843bec36cec4cab128eedbe9362539e562227e
scratch="$(mktemp -d)"
python3.11 -B run.py /path/to/uci.zip --frozen-commit "$frozen" \
  --scratch "$scratch/archives" --receipt "$scratch/primary.json"
python3.11 -B independent.py --source /path/to/uci.zip --frozen-commit "$frozen" \
  --scratch "$scratch/archives" --primary "$scratch/primary.json" \
  --receipt "$scratch/independent.json"
```

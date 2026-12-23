# COMPRESS-005 validated directory reuse

Reading and validating the DFA4 directory once reduced logical reads by **49,472 bytes** for 64-sample frames and **12,608 bytes** for 256-sample frames across the frozen 65-request workload. The strict logical-byte break-even was request **2** at both sizes. The experiments used the same archive bytes, requests, seek path and touched-frame validation in both arms.

| Frame samples | Complete archive | Reread directory bytes | Reuse setup bytes | Reuse request metadata | Payload bytes per arm | Total logical bytes, reread → reuse | Decoded rows per arm |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 12,903 | 50,245 | 773 | 0 | 12,518 | 62,763 → 13,291 | 4,224 |
| 256 | 10,073 | 12,805 | 197 | 0 | 40,753 | 53,558 → 40,950 | 16,896 |

The first complete request reads the same directory and payload in either arm. Each subsequent request saves one directory load. Both arms returned 4,160 rows in total. The retained Rust directory cost **1,136 bytes** for 64-sample frames and **368 bytes** for 256. This includes the 104-byte inline structure and actual vector capacities. The reread arm retained no directory across calls. Both arms used the same read-only, immutable archive file for their workload. These counters measure logical reads, including metadata, independent of the kernel file cache.

## Timing and memory

| Frame samples | Median validated setup | Native median restore, reread → reuse | Median paired native total saving, with setup | Primary sustained native crossover |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 6.500 µs | 0.388 → 0.260 ms | 0.120 ms | Requests 1–3 |
| 256 | 6.625 µs | 0.404 → 0.276 ms | 0.115 ms | Requests 2–5 |

The independently run process confirmed the logical counts and the native timing direction. Its observed sustained native crossing ranges were requests 1–3 and 1–7. The primary process-inclusive paired wall-time ranges crossed zero at both sizes. Their median reuse-minus-reread differences were −0.064 ms and +0.064 ms. The process-inclusive comparison gave no stable speedup. The primary maximum combined RSS was 34,996,224 bytes, with 35,864,576 bytes on the separate independent replay.

## Exactness and scope

The protocol and evaluator were frozen at `1adac4d6ef095fdfb73dbd905833ff5ece826c08` and protocol SHA-256 `4ab25b8f1a14c9b2837fb1173df796addf2b644d1a33c27e9ac0c19ed9f2fed7`. An independent CSV and exact-rational projection matched the original development Voltage digest and regenerated both indexed archives exactly. The independent receipt also audits all 1,560 primary arm-request rows, including warm-ups. Both arms passed every exact slice and touched CRC check. Seven Rust synthetic tests and the frozen workload passed. There were zero scored failures, and held data stayed closed. [Freeze and approval](https://github.com/yochaiak/soul-research/issues/67#issuecomment-7949796432) · [Primary receipt](receipts/development-macos-arm64.json) · [Independent receipt](receipts/independent.json)

Build with Rust 1.97.1 and use the pinned UCI archive from the [protocol](PROTOCOL.md).

```sh
cd reproductions/soul-compress-005
shasum -a 256 -c protocol.sha256
cargo build --release --locked
python3 -B run.py /path/to/uci.zip \
  --frozen-commit 1adac4d6ef095fdfb73dbd905833ff5ece826c08 \
  --receipt /tmp/compress-005.json
```

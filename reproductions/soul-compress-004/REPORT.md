# COMPRESS-004 indexed development voltage results

All four DFA4 archives and all 260 chunk requests restored the exact registered voltage bytes. The development input was 4,096 samples, 16,384 bytes, and zero missing-voltage sentinels. The independent encoder and both decoders matched complete archive, residual, per-frame and chunk-read trace digests.

## Archive bytes

| Frame samples | Frames | Zstandard payload | Offsets | Restart words | Frame CRCs | Complete archive |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 64 | 12,130 | 252 | 252 | 256 | 12,903 |
| 256 | 16 | 9,876 | 60 | 60 | 64 | 10,073 |
| 1,024 | 4 | 7,964 | 12 | 12 | 16 | 8,017 |
| 4,096 | 1 | 7,040 | 0 | 0 | 4 | 7,057 |

Each complete archive includes a 13-byte header. The first frame's offset and zero predictor state are implied. Each later frame costs four offset bytes and four bytes for its predecessor word. Every frame has a four-byte CRC over its original samples. No external predictor state is required.

Relative to the indexed 64-sample baseline, the 256- and 1,024-sample archives saved **2,830** and **4,886 bytes**. They used **3,016** and **960 bytes** more than the indexed 4,096-sample baseline. The 64- and 4,096-sample compressed frame digests match their respective COMPRESS-003 carry-mode frames exactly. The indexed layout added 632 and 2 complete bytes at those endpoints.

## Chunk restoration

All requests returned 64 rows. The aligned workload visited each start from 0 through 4,032 in increments of 64. The fixed crossing request started at 1,023. Rows decoded include the complete frames needed to restore the requested range.

| Frame samples | Aligned maximum rows decoded | Crossing rows decoded | Maximum aligned bytes read | Crossing bytes read |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 64 | 128 | 973 | 1,161 |
| 256 | 256 | 512 | 864 | 1,446 |
| 1,024 | 1,024 | 2,048 | 2,157 | 4,132 |
| 4,096 | 4,096 | 4,096 | 7,057 | 7,057 |

The crossing request supplies the maximum decoded rows over the full workload for each frame size. The reader loads the full directory and directly seeks to the overlapping compressed frames. Directory bytes, including the header, total 773, 197, 53 and 17 in frame-size order. Those bytes explain why the 256-sample layout had a lower worst-case aligned read count than the 64-sample layout despite decoding four times as many rows. The counts are logical reads through the decoder, separate from filesystem read-ahead and caching.

Chunk restoration checks the CRC of each selected full frame, then returns the slice. Full-archive restoration also checks the whole-input CRC and verifies stored restart words against the preceding restored samples. Synthetic corruption tests verified that a chunk can skip an unrelated damaged frame while selected-frame damage fails verification.

## Timing and verification

Median wall times on the local macOS ARM64 receiver, in milliseconds:

| Frame samples | Encode | Full decode and check | Aligned chunk | Crossing chunk | Peak combined RSS, bytes |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 2.866 | 2.763 | 2.552 | 2.454 | 33,816,576 |
| 256 | 2.593 | 2.541 | 2.569 | 2.518 | 34,062,336 |
| 1,024 | 2.565 | 2.542 | 3.175 | 2.515 | 34,258,944 |
| 4,096 | 2.512 | 2.462 | 2.480 | 2.576 | 34,553,856 |

These short invocations include process startup, file I/O and output checks. The primary receipt has the five measured repetitions after each warm-up, with medians and ranges. All repetitions stayed within the 30-second and 64 MiB limits. There were **zero scored failures**. The synthetic rejection tests cover invalid requests, corruption and bad metadata.

The registered protocol was frozen at SHA-256 `b65447b6b38b22be61d728a93713f2888e7d662836acdf5eb49b347af42686ba` with evaluator commit `09a4ee74d13eee93effb22acdb493b6a0556e682`. The freeze and independent approval preceded source access. The independent replay used a separate CSV and exact-rational Voltage projection and matched all four archive digests and all 260 read traces. Held-out and different-site data stayed closed. [Freeze](https://github.com/yochaiak/soul-research/issues/65#issuecomment-7949428995) · [Pre-score review](https://github.com/yochaiak/soul-research/issues/65#issuecomment-7949437301) · [Primary receipt](receipts/development-macos-arm64.json) · [Independent receipt](receipts/independent.json)

## Reproduce

Use Rust 1.97.1, Python 3.11 or later, and the exact libzstd 1.5.7 shared library for the independent verifier. Set `SOUL_ZSTD_LIB` when it is outside standard discovery paths. The [protocol](PROTOCOL.md) pins the source archive and registered voltage digest.

```sh
cd reproductions/soul-compress-004
shasum -a 256 -c protocol.sha256
cargo build --release --locked
cargo test --offline --locked
python3 -B test_verify.py -v
python3 -B run.py /path/to/uci.zip \
  --frozen-commit 09a4ee74d13eee93effb22acdb493b6a0556e682 \
  --receipt /tmp/compress-004-receipt.json
```

# COMPRESS-003 development voltage results

On the frozen 4,096-sample development voltage panel, 64-sample Zstandard frames cost **5,106–5,216 more bytes** than a whole-stream frame. Resetting first differences every 64 samples cost **82–192 more bytes**. The framing effect was larger under both reset policies.

All archives include the 13-byte common header and the original-byte CRC. The typed input was 16,384 bytes, with no missing-voltage sentinels. The integrity-normalized raw reference is 16,388 bytes.

| Mode | Predictor | Zstandard framing | Header | Length entries | Compressed frames | Complete bytes |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 0 | Carry | One frame | 13 | 2 | 7,040 | **7,055** |
| 1 | Reset every 64 | One frame | 13 | 2 | 7,232 | 7,247 |
| 2 | Carry | 64 frames | 13 | 128 | 12,130 | 12,271 |
| 3 | Reset every 64 | 64 frames | 13 | 128 | 12,212 | 12,353 |

Framing increased outer length entries by **126 bytes** in each comparison. The remaining **5,090 bytes** with carry and **4,980 bytes** with resets are the change in compressed frame bytes, including native frame overhead and the effect of Zstandard's changed compression context. These were measured together. Switching the reset policy added no outer framing or serialized restart bytes.

The resets cost 192 bytes with one frame and 82 bytes with 64 frames. The preregistered interaction was **−110 bytes**. The two effects therefore depend on the fixed setting of the other factor. The end-to-end corner comparison from block resets and block frames to carried prediction and one frame reduced the complete archive from 12,353 to 7,055 bytes, a difference of 5,298 bytes.

The COMPRESS-002 fixed first-difference RPR1 archive and DF31 mode 3 each used 12,212 compressed frame bytes on this input. Their complete sizes differed by 63 bytes of outer framing. The earlier whole-stream delta plus Zstandard reference used different framing and codec invocation settings. Both earlier sizes remain historical context outside the four factorial contrasts.

## Verification and failures

The [frozen protocol](PROTOCOL.md) was independently reviewed and recorded before scoring at evaluator commit `ea2d681d981d4491991c7075084366129be2ebc0`. Protocol SHA-256 is `6cd86c4b769417df1e7f33e58d1599e02983ac07c47818608bbe6afb2d4af44d`. The [freeze](https://github.com/yochaiak/soul-research/issues/63#issuecomment-7949166414) and [pre-score review](https://github.com/yochaiak/soul-research/issues/63#issuecomment-7949176383) are linked from #63.

A separate CSV and exact-rational projection matched the frozen voltage digest. The independent encoder reproduced each archive byte-for-byte, and both inverses restored the source. Framing left the residual streams unchanged. The reset policies differed at exactly 63 words, all at internal reset boundaries. All four cells repeated their archive bytes, passed integrity and byte-count checks, and stayed within the time and resource caps. There were no evaluation failures. Synthetic tests rejected malformed frame lengths, checksums and residual frames.

One local macOS ARM64 receiver measured five repetitions per cell after one unscored warm-up. Median encode-plus-decode/check wall times were 5.462, 5.628, 5.714 and 5.610 ms in mode order. Peak conservative combined RSS was 33,046,528 bytes. The timings include process startup and temporary-file transport. The [primary receipt](receipts/development-macos-arm64.json) preserves individual timings and frame sizes, and the [independent receipt](receipts/independent.json) preserves separate archive and residual verification.

This measures conventional predictor and framing choices on the development voltage input. Held-out and different-site data remained closed throughout COMPRESS-003.

## Reproduce

With Rust 1.97.1, Python 3.11 or newer, and libzstd 1.5.7 available to the independent verifier, run from this directory:

```sh
shasum -a 256 -c protocol.sha256
cargo build --release --locked
cargo test --locked --offline
python3 -B test_verify.py -v
python3 -B run.py /path/to/uci.zip \
  --frozen-commit ea2d681d981d4491991c7075084366129be2ebc0 \
  --receipt /tmp/compress-003-receipt.json
```

The [protocol](PROTOCOL.md) pins the public source ZIP and typed input digests. Set `SOUL_ZSTD_LIB` if the exact shared library is outside its standard discovery paths.

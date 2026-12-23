# COMPRESS-003 development voltage ablation

Measure the storage effects of independently framed residuals and predictor resets in [Research #63](https://github.com/yochaiak/soul-research/issues/63). The [COMPRESS-002 development result](../soul-compress-002/paid-residual/README.md) found 12,416 bytes for RPR1 fixed first differences and 7,513 bytes for integrity-normalized whole-stream delta plus Zstandard. Different archive layouts and frame settings limit what that comparison can attribute. This ablation holds the first-difference rule and archive syntax fixed. The codec uses a conventional recurrence and a fixed engineering adapter. SOUL discovery and model inference are outside this experiment.

## Frozen input

Record this protocol, its SHA-256 and the scoring implementation revision before deriving or scoring the registered fixture. Check the protocol digest before opening the source for scoring.

Use only the first 4,096 data rows of `household_power_consumption.txt` in Georges Hebrail and Alice Berard’s [UCI household-power dataset](https://doi.org/10.24432/C58K54), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [source ZIP](https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip) must have SHA-256 `9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff`. Project only `Voltage` from those rows in file order. Convert exact decimal volts to integral millivolts and serialize signed little-endian i32. Preserve blank and `?` values as `−2147483648`. Reject non-finite values, fractional millivolts, and numeric values outside `−2147483647…2147483647`. Require 16,384 typed bytes with SHA-256 `5b16d8d4295426d10de2f30895b71c1b3fb236dd0767baf99bac5f7928bd76f7`, as registered by COMPRESS-002. Stop consuming data rows at 4,096. Clock, altered voltage, later temporal windows and any different-site data are excluded. Synthetic fixtures may exercise the implementation outside scoring. Keep source, extracted bytes, residuals and archives out of the repository and publish aggregate receipts and digests.

## Factorial and wire format

Interpret each i32 sample as a 32-bit word. The residual of each sample is its word minus the previous word modulo 2³². The inverse adds the previous reconstructed word modulo 2³². Start from zero and reset to zero at the boundaries selected by the mode. Serialize residual words as little-endian u32. A framing boundary has no effect on predictor state. A reset boundary has no effect on the planned frame partition.

| Mode | Predictor zero state | Zstandard frames |
| --- | --- | --- |
| 0 | Stream start only | One whole-stream frame |
| 1 | Stream start and every 64 samples | One whole-stream frame |
| 2 | Stream start only | One frame per 64 samples |
| 3 | Stream start and every 64 samples | One frame per 64 samples |

Mode bit 0 selects 64-sample resets and bit 1 selects 64-sample frames. Each DF31 archive starts with `DF31` ASCII, one mode byte, a little-endian u32 sample count, and a little-endian u32 IEEE CRC-32 over the original typed input. The 13-byte header is followed by one little-endian u16 compressed size before each single Zstandard frame. Count 4,096 is required for scoring. The frame partition and reset schedule are inferred from the mode and count. No other metadata, padding or fallback applies. Check payload size before conversion to u16, use each frame’s exact expected decoded size as the output bound and reject malformed lengths, extra bytes, invalid modes, oversized counts and CRC failures.

Use the Zstandard 1.5.7 library in all cells, one-shot at level 3 with one thread, content size included, and no dictionary or frame checksum. The archive CRC provides original-byte integrity. The initial zero and block resets require no serialized state. Carry-over requires one previous reconstructed word. In mode 2 a frame’s residuals can be decoded in isolation, but reconstructing its voltage requires the preceding word. The experiment adds no seek index or predictor snapshots.

## Scoring and verification

For each mode, record raw bytes, header bytes, frame count, 2-byte frame-length entries, summed compressed frame bytes, and complete archive bytes and digest. Check `total = 13 + 2 × frames + compressed frame bytes`. The integrity-normalized raw reference is 16,388 bytes, comprising typed input and its 4-byte CRC. Report prior COMPRESS-002 observations as historical context. They do not participate in the factorial contrasts.

Report signed contrasts in bytes, with a positive value indicating higher cost for 64-sample treatment. Let `A0…A3` be complete archive sizes. Reset costs are `A1 − A0` at whole-stream framing and `A3 − A2` at block framing. Framing costs are `A2 − A0` with carry-over and `A3 − A1` with block resets. The interaction is `(A3 − A2) − (A1 − A0)`, equivalently `(A3 − A1) − (A2 − A0)`. Report the same contrasts for summed compressed frame bytes and outer length bytes. Both framing contrasts contain 126 extra outer length bytes. Reset contrasts have identical fixed and outer framing costs. The compressed-frame term includes native frame overhead and any change in compression context or coding choices. Interpret conditional effects and their interaction without assigning the shared term to one factor.

Independently regenerate both residual streams and parse and inverse every archive. Verify the original bytes and CRC, exact reconstructed lengths, each frame’s residual bytes, and archive digest and complete accounting against the independent encoder. The concatenated residual bytes must agree between framing modes for each fixed reset schedule. Comparing reset schedules, words can differ only at the 63 internal reset boundaries. A decode error, digest or accounting mismatch, unexpected residual change or resource breach invalidates the affected cell and any contrast using it. Keep every result or failure, including ties and expansions. Do not substitute another panel or change settings after scoring.

Use one native receiver and identical resource settings for the four cells. After one unscored warm-up per cell, run five sequential measured repetitions per cell, with a 30-second cap per encode/decode/verification repetition and a 64 MiB conservative harness-plus-codec RSS bound. Record receiver, executable and codec identities, repeated digest agreement, encode and decode/check wall-time medians and ranges, and peak RSS with its measurement boundary. These short development timings include the recorded invocation and I/O costs. They carry no product performance, energy, held-out or M1 milestone claim.

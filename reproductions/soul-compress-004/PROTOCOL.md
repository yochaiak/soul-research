# COMPRESS-004 indexed development voltage study

Compare the complete archive cost and the work needed to restore a fixed voltage chunk across 64-, 256-, 1,024- and 4,096-sample Zstandard frames. The [COMPRESS-003 result](../soul-compress-003/REPORT.md) isolates a large small-frame cost under carried first differences. This study keeps the predictor, source and Zstandard settings fixed and pays for indexed access. The recurrence is conventional. The index and restart words are properties of the archive format. [Research #65](https://github.com/yochaiak/soul-research/issues/65)

## Frozen input

Record this protocol, its SHA-256 and the reviewed evaluator revision before deriving or scoring the voltage fixture. Check the frozen protocol digest before opening the source for scoring.

Use only the first 4,096 data rows of `household_power_consumption.txt` in Georges Hebrail and Alice Berard’s [UCI household-power dataset](https://doi.org/10.24432/C58K54), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [source ZIP](https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip) must have SHA-256 `9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff`. Project only `Voltage` from those rows in file order. Convert exact decimal volts to integral millivolts and serialize signed little-endian i32. Preserve blank and `?` values as −2,147,483,648. Reject non-finite values, fractional millivolts and numeric values outside −2,147,483,647 through 2,147,483,647. Require 16,384 typed bytes with SHA-256 `5b16d8d4295426d10de2f30895b71c1b3fb236dd0767baf99bac5f7928bd76f7`, as registered by COMPRESS-003. Stop consuming data rows at 4,096. The other fields, altered panels, later windows and any different-site data are outside the study. Use synthetic fixtures for pre-score tests. Keep source, typed voltage, residuals and archives out of the repository.

## Predictor, frames and wire

Represent each sample by its original 32-bit word. From initial state zero, subtract the preceding word modulo 2³² to form each little-endian u32 residual. Carry the previous source word through frame boundaries. For frame zero the decoder starts from zero. An independently sought later frame starts from the indexed predecessor word and adds its residuals modulo 2³². The cumulative sum restores the frame because each subtraction and inverse addition uses the same preceding word. The restart word supplies exactly the missing state for that recurrence.

Use Zstandard 1.5.7, one-shot level 3, one thread, content size included, with dictionary and frame checksum disabled. Set the frame sample capacity to 64, 256, 1,024 or 4,096. The final frame holds the remaining samples. Count 4,096 for every scored archive and cap decoded counts at 4,096. Synthetic tests may exercise a smaller count, including zero.

Each DFA4 archive has a 13-byte header. It contains ASCII `DFA4`, u8 log₂(frame sample capacity), u32 LE sample count and u32 LE IEEE CRC-32 over the complete original typed input. For `N = ceil(count / frame capacity)`, the header is followed by these little-endian arrays in order and then by the frame payloads.

| Array | Serialized contents |
| --- | --- |
| Offsets | One u32 per frame after frame zero. Each offset is relative to the beginning of the payload. Frame zero starts at offset zero. |
| Restart words | One u32 per frame after frame zero. Each is the original sample word just before that frame. |
| Frame checksums | One u32 IEEE CRC-32 per frame over that frame's original sample bytes. |

Concatenate the independent Zstandard frames without padding or length prefixes. Offsets delimit consecutive frames and the archive end delimits the last frame. A zero-count archive has no arrays or payload. Validate header limits, strictly increasing offsets and frame extents. Bound decoded bytes by each frame's expected sample count times four, and require that its payload contains exactly one regular frame with the expected content size and settings. Verify each restored frame's CRC. Full restoration also checks each restart against the preceding restored word and verifies the whole-input CRC.

Count header, index, restart, frame-checksum and compressed frame bytes separately. For positive `N`, the complete total is `13 + 4(N − 1) + 4(N − 1) + 4N + sum(compressed frame bytes)`. The four scored partitions contain 64, 16, 4 and one frames. There is no separate size field for a frame, no stored initial zero and no external decoder state. The raw integrity-normalized reference is 16,388 bytes. Compare the compressed frame sizes and ordered frame digests for the 64 and 4,096 endpoints against COMPRESS-003 modes 2 and 0 respectively. Those historical archive totals use the DF31 wire and remain separate from the indexed results. [Endpoint receipt](../soul-compress-003/receipts/development-macos-arm64.json)

## Registered chunk restores

Validate all 64 aligned requests of 64 samples each, with zero-based starts 0, 64, …, 4,032. Validate one additional 64-sample request starting at 1,023, which crosses the common 1,024 boundary. Freeze the request list before scoring. For each request read metadata and use file seeks to visit only the intersecting compressed frames. Restore and check the full original sample bytes of each touched frame before taking the requested range. Verify the resulting requested bytes with both the candidate and independent implementations, and compare both to the same original slice. Independently reconstruct every complete archive too.

Record actual touched frame indices, rows decoded, compressed payload bytes read and metadata bytes read for every request. Count decoded rows across the entire touched frames, including rows outside the returned slice. Seeking and file-size queries are operations, with zero byte reads for this accounting. Metadata and payload counts describe the decoder's logical reads. Report maxima for the aligned set and separately for the crossing request and for all registered requests. For 64, 256, 1,024 and 4,096 samples per frame, aligned requests touch one frame each. The crossing request should touch two, two, two and one frames respectively. Its corresponding decoded-row bounds are 128, 512, 2,048 and 4,096.

Keep complete archive size and chunk work as separate outputs. Report both for all four frame sizes, with byte differences against the two indexed endpoints. Record expansions, ties and failures. Preserve expected synthetic refusals for invalid requests, offsets, restart words, frame lengths and checksums separately from scored failures. A relevant byte, checksum, extent, model-state, row-bound, data-selection or resource mismatch invalidates the affected result. Keep the failure and do not replace the panel or revise settings after scoring.

## Timing and limits

Use one native receiver and identical resource settings for all sizes. For each size, run one unscored warm-up followed by five sequential measured encode and full-restore repetitions. Also run one warm-up and five sequential measurements each for the aligned timing probe `start=1024,length=64` and the crossing probe `start=1023,length=64`. Record median and range for encode, full decode/check and chunk decode/check wall times, and note the process, file-I/O and output comparison included in each boundary. Record peak conservative combined harness-plus-codec RSS. Cap every repetition at 30 seconds and 64 MiB, and keep receiver, executable and Zstandard identities alongside the receipts.

The study measures indexed framing on one development voltage panel. Product performance, SOUL acquisition, held-out generalization and M1 qualification require separate evidence.

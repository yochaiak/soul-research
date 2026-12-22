# COMPRESS-006 bounded recursive description study

Sign and record this protocol, the exact evaluator revision, and its independent pre-score review before reading the development source in this study. Run the [offset and Engine probe](PROTOCOL.md) first. Use its verified receipt for the actual candidate descriptions and synthetic parameter controls. Keep held-out and different-site input closed.

## Inputs and stages

Recreate the 64-, 256-, 1,024- and 4,096-sample DFA4 archives from the first 4,096 Voltage values using the unchanged COMPRESS-003 development projection and COMPRESS-004 exact writer. Verify the development source and typed input digests and every full archive digest from the previously registered [independent receipt](../soul-compress-004/receipts/independent.json) before considering any candidate. Measure each nonempty original offset and restart table, all per-frame compressed lengths as LE u32 words, each concatenation of compressed Zstandard frames, and each complete DFA4 archive. Also measure the common carried residual stream once and verify its existing digest. The four layout sizes of the same Voltage observations are dependent experiments. Publish no raw values or opaque payload files.

Measure acquired-description round trips using the Engine probe's deduplicated exact models, including models that lost on complete cost. Order cases by label and preserve the probe's proposal order. Serialize each name as its ASCII bytes preceded by u8 length, its scope as u8 (whole 0 or group 1), its start and count as u16 LE, its degree as u8, and its coefficient words as signed i64 LE. Keep the actual archive-structure proposals, the two synthetic exact-law controls, and a separate 128-byte control of 32 repetitions of the four Zstandard magic bytes distinct. Include every archived instruction and coefficient in the layer measurements. This is compression of the model descriptions themselves. Their shorter representation alone grants no byte reduction on the original voltage archive.

## Complete description

RCL1 is an experimental wrapper. The 13-byte header is ASCII `RCL1`, LE u32 original byte count, LE u32 IEEE CRC-32 of the exact original bytes, and u8 layer count from zero through three. Each record is one u8 transformation ID and one LE u32 untransformed length, followed after the entire record table by the final layer payload. The inverse runs in reverse order with the recorded decoded limits. Each layer's private parameters reside in its payload, including parameters compressed by later layers. Compare all complete archive bytes. A zero-layer raw candidate pays the same header and original integrity check. No padding, per-file dictionary or data-specific external state is shared from outside the wrapper.

| ID | Reversible operation |
| ---: | --- |
| 1 | Zstandard 1.5.7 one-shot level 3, existing exact frame defaults |
| 2 | Zlib level 9, native frame bytes retained |
| 3 | Byte run pairs of u8 length 1–255 and one value byte |
| 4 | Reorder four-byte words into four byte lanes of inferred length |
| 5 | Modular first difference of LE u32 words from zero |
| 6 | ZigZag on each word viewed as signed i32 |
| 7 | Expand each byte into eight one-byte bits, emitted in bit-plane-major order |
| 8 | LE u32 minimum, u8 width, fixed-width centered words packed least significant bit first with zero high padding |
| 9 | Fused word delta, ZigZag and centered packing with the same packed metadata |
| 10 | One four-byte repeated phrase followed by escaped bytes. Escape 255 and tag 0 mean literal 255. Escape 255 and tag 1 mean the phrase. Select from four most frequent four-byte windows occurring at least three times, ordered by descending count and lexical ties. Use the smallest complete phrase payload, with lexical tie break. |
| 11 | Exact affine or quadratic fit of all LE u32 words as mathematical integers. Store degree u8 and two or three LE signed i64 forward coefficients. Verify the entire sequence. This is a conventional comparator. |
| 12 | Fused bit-plane expansion followed by a Zstandard frame, with expanded length inferred from the original length |
| 13 | Fused four-byte shuffle followed by a Zstandard frame |
| 14 | Strictly increasing positive LE u32 offset words as positive deltas followed by centered packing |

## Search and assessment

Run the exact same discovery set on each representation. Try all fourteen legal operations from the root and from up to four states retained at each later depth, with at most three layers. Prioritize complete current size, fewer layers, and lexicographic transformation records. Within each depth keep the best path for a given payload digest. Predeclare a maximum of 16,384 input bytes and 131,072 bytes per intermediate; reject candidates outside those limits. In addition to the beam, force four paths in order: `7→1`, `7→3→1`, `4→9`, and `5→6→8`. This allows an expanding intermediate to be tested even if it loses the beam ranking. A bounded or inapplicable step has no size claim. Apply at most 136 operation attempts per case. Accept a layer only after restoring the preceding bytes and reject any path that fails its independent or full integrity check.

The strongest measured single-layer reference is the best of all eligible one-record representations and raw under the same envelope. This includes fused pipelines 9, 12 and 13 and direct monotone offset packing. Report whether another layer saves complete bytes, each transformation identifier, intermediate byte sizes, complete description bytes, round-trip integrity and failures. Preserve all outcomes of forced paths. Treat a smaller cost relative to raw as a property of the chosen pipeline. Attribute a gain relative to the declared single-layer alternatives only after including every extra layer record. The specialized embedded DFA4 offset encoding in the first study has parent context and stays a separate baseline. More general comparisons must account for differences in shared context and access.

An RCL1 table wrapper can preserve exact DFA4 offsets after one bounded table restoration. Direct frame seeks can then use that restored table. A wrapper around the entire DFA4 archive must first materialize the archive. This study measures whole-wrapper restore costs and avoids treating those wrappers as independently seekable production archives.

Record one receiver's wall time across the complete search, its process peak RSS, and five timed encode and decode/check repetitions after one warm-up for the selected and strongest single-layer recipes and each applicable forced path. Time complete recipes, including serialization and exact byte comparison. The search deadline and each timed repetition are capped at 30 seconds. Report a process peak RSS budget breach above 64 MiB and preserve all failures. Measure independent RCL1 reversal, archive digests and exact underlying development and synthetic inputs before qualifying the results. The limits, zero or more useful exact Engine proposals, and loss cases are evidence specific to this development workload.

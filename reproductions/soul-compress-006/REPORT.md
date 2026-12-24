# COMPRESS-006 recursive descriptions of DFA4 outputs

The charged offset encoding reproduced Yochai Akoka's three preliminary sizes. The bounded recursive search found **zero wins over the strongest measured single-layer encoding in 22 cases**. These findings concern the registered development voltage and synthetic controls.

## Reproduced offset tables

An offset list is recoverable from the first N−1 positive frame lengths by summing them from the known zero payload offset. The measured complete encoding pays one tag byte, two minimum bytes, a width byte and a packed stream. The parent supplies the same frame count and payload extent to each indexed alternative.

| Samples per frame | Original offsets | Packed index, complete | Width | Projected DFA4 archive | With stride-8 checkpoints | Maximum packed fields per seek, plain → checkpointed |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 252 B | 44 B | 5 bits | 12,695 B | 72 B | 63 → 7 |
| 256 | 60 B | 18 B | 7 bits | 10,031 B | 22 B | 15 → 7 |
| 1,024 | 12 B | 7 B | 8 bits | 8,012 B | 7 B | 3 → 3 |
| 4,096 | 0 B | 0 B | — | 7,057 B | 0 B | 0 → 0 |

Packed padding counts are 5, 7 and 0 bits for the three nonempty tables. At 1,024 samples the centered representation ties tagged u16 absolute and delta encodings and tagged ULEB128 delta. The complete source and restored offsets, all frame spans and all registered competitors matched independent decoding. These archive totals are projections after charging the compact index. Rebuilding the conventional index preserves direct lookup and retains 252, 60 or 12 useful u32 bytes. The checkpoint variant makes a different stored-byte versus setup-work trade. [Metadata and probe receipt](receipts/metadata.json)

## Released Engine discovery

The released SOUL Engine and the matched finite-difference solver received the same bounded affine and quadratic witnesses. They agreed on all **89 attempts per arm** across eight actual offset and length arrays. Each found two exact local quadratic descriptions for 64-sample framing. The complete descriptions lost to the strongest conventional encoding, and neither was selected. Both solvers reconstructed the positive affine and quadratic controls from identical four-byte descriptions. Grouping, serialization and candidate selection were fixed by the study adapter. The actual data showed no Engine-specific byte advantage.

## Recursive storage, reconstruction and expansion

Every measured description pays the RCL1 header, transform identifiers, reconstruction extents, parameters, padding and integrity. The search explored depth at most three and attempted 2,971 operations across 20 actual and two synthetic cases. It verified 1,869 reversible candidate layers, including 1,335 expanding steps. Peak process RSS was 40,009,728 bytes, and the longest observed case search was about 262 ms. The receipts record complete per-recipe costs and five warmed encode and restore measurements.

| Actual representation | Source bytes | Best complete RCL1 bytes | Selected |
| --- | ---: | ---: | --- |
| 64-sample restart words | 252 | 142 | Centered word packing |
| 256-sample restart words | 60 | 52 | Centered word packing |
| 64-sample frame lengths | 256 | 63 | Centered word packing |
| Carried residual stream | 16,384 | 7,058 | Zstandard |
| Complete 64-sample DFA4 archive | 12,903 | 12,249 | Zlib |
| Complete 256-sample DFA4 archive | 10,073 | 10,015 | Zlib |
| Actual Engine proposal descriptions | 82 | 74 | Zlib |

The whole-archive Zlib results require outer restoration before the DFA4 offsets can be used. The standalone RCL1 offset cases cost 63 and 37 bytes for 64 and 256 samples, including their standalone envelope. The embedded 44- and 18-byte index descriptions use the DFA4 parent context and preserve frame-span lookup after index restoration.

Temporary expansion helped against raw storage on some frozen paths. The 64-sample length array expanded from 256 to 2,048 bytes of bit planes, then used 1,170 bytes of run pairs and a 183-byte Zstandard payload. Its complete three-layer description was **211 bytes**, against **269 bytes** for raw RCL1 and **63 bytes** for the strongest single-layer representation. No tested expansion or recursive path beat its strongest flat comparator. The fused single-layer candidates charge their transformation instructions under the same envelope.

The independent auditor checked all 44 flat and selected archives, all 22 strongest flat minima and all 88 forced outcomes. Seventy-four forced outcomes were applicable and the others stopped at a declared eligibility or size condition. The auditor verified the decoded data, cumulative length accounting, archive and input digests, resource limits and recipe timing summaries. No scored or verification failures occurred. Held-out and different-site data stayed closed. [Recursive results](receipts/recursive.json) · [Independent verification](receipts/independent.json)

The exact evaluator is `3025bf33070112bb1024c709f0ada641bb6ce063`. Metadata and search were independently approved before scoring. These experiments report the tested search family and budgets. A new packing scheme or new data family needs its own frozen evaluation. [Freeze and approval](https://github.com/yochaiak/soul-research/issues/68#issuecomment-7949929329)

## Reproduce

Rust 1.97.1, Python 3.11 or later, and libzstd 1.5.7. Set `SOUL_ZSTD_LIB` if required. The source ZIP and exact development projection are pinned in the [search protocol](SEARCH-PROTOCOL.md).

The frozen files name two commits by an earlier number. Engine 0.3.1 is `6dd068fbaac97f207edb0e5cf2750c8126d1aec4`, tag `v0.3.1`. The COMPRESS-004 receipt is in `3a3c0bbd93ed7bba00956e9a3d429ba5bc457db6`. The commands build the probe from a copy with the present number, and `git replace` links the other one. That link exists only in your own clone.

```sh
cd reproductions/soul-compress-006
shasum -a 256 -c protocol.sha256
shasum -a 256 -c search-protocol.sha256
probe="$(mktemp -d)"
cp -R engine_probe/. "$probe"
earlier="$(sed -n 's/.*rev = "\([0-9a-f]*\)".*/\1/p' engine_probe/Cargo.toml)"
sed -i.bak "s/$earlier/6dd068fbaac97f207edb0e5cf2750c8126d1aec4/g" "$probe/Cargo.toml" "$probe/Cargo.lock"
cargo build --release --locked --manifest-path "$probe/Cargo.toml" --target-dir engine_probe/target
git replace -f "$(sed -n 's/^BASELINE_COMMIT = "\(.*\)"/\1/p' metadata.py)" 3a3c0bbd93ed7bba00956e9a3d429ba5bc457db6
python3 -B test_metadata.py -v
frozen=3025bf33070112bb1024c709f0ada641bb6ce063
python3 -B metadata.py --frozen-commit "$frozen" --receipt /tmp/c006-metadata.json
python3 -B search.py /path/to/uci.zip --engine-receipt /tmp/c006-metadata.json \
  --frozen-commit "$frozen" --receipt /tmp/c006-recursive.json --artifacts /tmp/c006-wire
python3 -B independent.py --frozen-commit "$frozen" --receipt /tmp/c006-independent.json
python3 -B independent.py --frozen-commit "$frozen" --receipt /tmp/c006-independent.json \
  --recursive-receipt /tmp/c006-recursive.json --artifacts /tmp/c006-wire \
  --source /path/to/uci.zip --engine-receipt /tmp/c006-metadata.json
```

# COMPRESS-015 first format-blind evaluation

An opaque-byte search recovered useful three-byte raster structure on two separately sourced photographs. On one photograph, it also inferred a 681-byte period that the downstream assessor confirmed was the exact row length. The chosen two-lag composition beat the strongest registered ordinary archive for that file by **3,294 bytes (6.49%)**. Across the five whole files, learned layouts saved **240,729 bytes (19.27%)** over identity plus the same Zstandard. The strongest ordinary archive mix remained **18,818 bytes smaller**. The actual released Engine added **zero compression gain** over the matched conventional chooser.

An independent implementation reproduced **221** paid prefix trials and restored **89** complete archives byte for byte. Both phases had zero recorded execution, accounting or replay failures.

[Track A · Research #90](https://github.com/yochaiak/soul-research/issues/90) · [Track B · Engine #40](https://github.com/yochaiak/soul-engine/issues/40) · [Pre-score freeze](https://github.com/yochaiak/soul-research/issues/90#issuecomment-7954351557) · [Published selection lock](https://github.com/yochaiak/soul-research/issues/90#issuecomment-7954377535)

## Track A · Representation discovery

| Whole real source | Original bytes | Locked learned layout | Complete learned archive | Identity + Zstandard | Strongest registered ordinary archive |
| --- | ---: | --- | ---: | ---: | --- |
| Pepper photograph | 786,490 | Three-lane gather and adjacent delta | 533,907 | 740,758 | XZ delta 3 · 522,762 |
| Reference photograph | 101,484 | Stride differences at 3 and 681 bytes | **47,496** | 81,374 | XZ delta 3 · 50,790 |
| Exoplanet observations | 36,263 | Identity | 9,724 | 9,724 | bzip2 9 · 7,958 |
| jq manual source | 147,278 | Identity | 42,934 | 42,934 | bzip2 9 · 33,755 |
| Lua release gzip | 374,332 | Stride 314 for Engine and direct; identity for the other choosers | 374,372 | 374,372 | Literal · 374,350 |
| **Total** | **1,445,847** | | **1,008,433** | **1,249,162** | **989,615** |

The Pepper learner selected the exact three-lane gather plus delta used in COMPRESS-014, with no supplied image type or channel count. It saved 206,851 bytes (27.92%) versus identity plus Zstandard. The later assessor read a 512 × 512 RGB raster beginning at byte 58. Its true row period of 1,536 bytes was in the blind long-lag shortlist but was not selected. The independent format-informed row-only delta used 528,863 bytes.

On the reference image, the learner selected lags 3 and 681. Away from the exact boundary anchors, its two-step byte transform is `x[i] − x[i−3] − x[i−681] + x[i−684] (mod 256)`. The two lags matched the assessor's three channels and 681 bytes per row in a 227 × 149 image. The complete file, including its original 15-byte header, underwent the same reversible operation. At the same Zstandard backend, the fixed lane-three transform used 58,237 bytes and the known-row-only delta used 53,754. The blind composition used 47,496 bytes. This demonstrates a useful two-axis byte relationship. Absolute header alignment, the full shape and unique semantic interpretation were outside the discovery grammar.

The same blind procedure selected identity for the exoplanet and manual files and obtained no non-image savings. On the Lua prefix, the two residual-ranked shortlists omitted identity and chose stride 314 at a tied paid prefix price. Order-zero and exhaustive prefix selected identity. The different layouts tied on the whole file, and literal won. A later experiment can compare explicit identity admission and selection payback under the same fixed trial budget.

The learner saw only the first 16 KiB from each staged file. Its locks were independently checked before the separate process encoded original bytes beyond the prefix. The untouched suffixes accounted for 1,363,927 of the 1,445,847 original bytes. This measures generalization within newly acquired whole files. The study did not freeze one layout and apply it with zero fitting to a different file.

Every FLR1 archive pays five transform bytes, 13 other header bytes including exact length and original CRC, and all native payload bytes. For the five learned archives those totals were 25, 65 and 1,008,343 bytes. No fitted law, corpus dictionary, training state, file identity or Engine install is needed to decode. Ordinary codec and PNM/PNG specialist packets pay all native framing and verbatim original PNM header costs. Native baselines, both fixed conventional layout controls, recorded source digests and complete per-arm ledgers are in the receipts.

## Track B · SOUL intelligence

People supplied the lag bands and scan bound, modular operators, grammar, predictor support rule, exact trial cap and codecs. The search inferred the two raster programs from anonymous prefixes. There were 221 unique paid prefix encodes and 40 logical exact trial allowances for each eight-candidate chooser across five files. The common geometry stage sampled 10,485,760 byte pairs across its dense lags. The independent direct rational fit received the same observations and exact budget as the released Engine.

The released v0.3.1 Engine performed 58 exact fits. Of 221 layout candidates, 163 lacked four supported modal points. Of the 58 fits that reached the Engine, 52 were inconsistent, six were accepted and four improved the held-half nomination proxy. The conventional exact solver returned the same witnesses and rankings. For actual whole archive size, Engine, direct, order-zero and exact-prefix selection all cost **1,008,433 bytes**. Better local rank proxies did not improve the paid outcome over cheaper alternatives in this cohort. Removing only released Engine execution saved **0 bytes**. Removing the entire layout search increased both raster archives. The pinned 473,568-byte bridge is a shared encoder dependency, and there was no new released Engine capability.

| Measured local arm | Sum archive encode | Sum archive decode |
| --- | ---: | ---: |
| Released Engine-selected layout | 78.61 ms | 92.47 ms |
| Matched direct | 78.48 ms | 91.83 ms |
| Order zero | 64.59 ms | 75.80 ms |
| Exact prefix | 67.49 ms | 76.32 ms |
| Engine-off identity | 32.74 ms | 30.43 ms |
| Strongest ordinary mix | 147.08 ms | 48.64 ms |

These whole-archive timings exclude discovery and include native subprocess startup. The five common geometry passes took 994.14 ms and paid prefix pricing took 1,212.20 ms. Released Engine fit time summed to 21.07 ms against 0.633 ms for the matched conventional fits. Peak primary-process RSS was 37.81 MiB in discovery and 40.98 MiB in evaluation. Maximum codec child RSS was 72.77 MiB for encoding and 15.31 MiB for decoding. The released Engine child peaked at 1.55 MiB. These are single local runs on macOS arm64.

## Verification and next experiments

Independent checks verified exact source and prefix hashes, the dense lag scan and matchable fit inputs, all 221 paid native prefix encodes, deterministic shortlisted choices and the approved lock before whole encoding. Both post-lock image assessments and all 89 whole archive sizes and exact restores matched. Existing frozen evidence and withheld panels stayed closed. The non-image result and Engine tie stay in the research record.

The next geometry experiment should test alignment, row/plane axes, and boundary payback on different unseen whole files. Compare inferred origins, selected periods and composed predictors separately from semantic geometry. The Engine track can ask whether a genuinely different released or experimentally witnessed nomination mechanism improves trial coverage or net time over the direct and marginal comparators. Graphs and recursive hierarchy keep their own paid topology, termination and unseen-source gates. [Continuing roadmap](ROADMAP.md)

| Evidence | Primary | Independent |
| --- | --- | --- |
| Prefix discovery and paid trials | [Gzipped receipt](receipts/discover-primary.json.gz) | [Gzipped receipt](receipts/discover-independent.json.gz) |
| Whole-file evaluation | [Gzipped receipt](receipts/evaluate-primary.json.gz) | [Gzipped receipt](receipts/evaluate-independent.json.gz) |

The [selection lock](receipts/selection-lock.json) is SHA-256 `7276adda75801581b44046f316eedccf012fa8b945a67298cb75aa246d7ca989`. The [whole-source registry](sources.json) gives exact URLs, provenance, byte sizes and immutable Git object IDs where available. Original source files and archive payloads are unstaged from the repository.

## Reproduce

Use the [frozen protocol](PROTOCOL.md), CPython 3.11.13, exact recorded codec versions and the pinned COMPRESS-013 release bridge. The bytes of all published timing-bearing receipts are retained, and new runs receive a new lock digest despite identical decisions.

The discovery phase accepts only the original bridge build. A rebuild will normally [have a different digest](../soul-compress-013/EXTERNAL-REPORT.md#reproduce), and these commands will then stop at the bridge check.

```sh
cd reproductions/soul-compress-015
frozen=0d06f21c4640da4d6f7a40e351fc06d7bb38789d
scratch="$(mktemp -d)"
python3.11 -B run.py --phase discover --frozen-commit "$frozen" --scratch "$scratch" --receipt "$scratch-discover.json"
python3.11 -B independent.py --phase discover --frozen-commit "$frozen" --scratch "$scratch" \
  --primary "$scratch-discover.json" --receipt "$scratch-discover-independent.json"
lock="$(shasum -a 256 "$scratch/selection-lock.json" | cut -d ' ' -f 1)"
python3.11 -B run.py --phase evaluate --frozen-commit "$frozen" --scratch "$scratch" --lock-sha "$lock" \
  --receipt "$scratch-evaluate.json"
python3.11 -B independent.py --phase evaluate --frozen-commit "$frozen" --scratch "$scratch" --lock-sha "$lock" \
  --discover-audit "$scratch-discover-independent.json" --primary "$scratch-evaluate.json" \
  --receipt "$scratch-evaluate-independent.json"
```

# COMPRESS-008 paid restart packing and block-local laws

Global centered restart packing produced the smallest complete archive at both registered frame sizes. It saved **127 and 25 bytes** against DFP7 and preserved exact direct seeks. Both matched solvers refused all development law attempts. The block-local law wires fell back to centered packing in every group and were larger than the global representation.

| Samples per frame | Representation | Complete archive | Restart section | Directory read once | Logical bytes over 65 requests, reread / reuse |
| ---: | --- | ---: | ---: | ---: | ---: |
| 64 | DFP7 raw u32 | 12,695 | 252 | 565 | 49,243 / 13,083 |
| 64 | Global centered | **12,568** | **125** | **438** | **40,988 / 12,956** |
| 64 | Block, direct law or Engine law | 12,599 | 156 | 469 | 43,003 / 12,987 |
| 256 | DFP7 raw u32 | 10,031 | 60 | 155 | 50,828 / 40,908 |
| 256 | Global centered | **10,006** | **35** | **130** | **49,203 / 40,883** |
| 256 | Block, direct law or Engine law | 10,011 | 40 | 135 | 49,528 / 40,888 |

At 64 samples, the common header, offset, frame CRC and compressed payload byte costs were 13, 44, 256 and 12,130. At 256 they were 13, 18, 64 and 9,876. Each global restart section paid one mode, four minimum bytes, one width byte and 119 or 29 packed bytes, including seven padding bits at each size. The per-block sections paid one mode, 8 or 2 group selectors, 32 or 8 minimum bytes, 8 or 2 width bytes and 107 or 27 packed bytes, including five padding bits. The position and extent of each group derive from its fixed eight-word wire rule. The scored law sections stored zero coefficient and exception bytes because all groups used centered packing. Direct-law and Engine-law archives matched byte for byte. The conventional block archive uses a different restart mode tag with the same cost.

The released Engine and direct finite differences attempted 16 laws each on 64-sample framing and 4 each on 256-sample framing. No full block fit the registered affine or quadratic family. Law-enabled archives cost 31 and 5 bytes more than the strongest conventional archive. Both solvers selected paid exact laws on positive synthetic controls. At fixed, distinct positions each registered polynomial has a unique exact coefficient tuple. Sharing the same witness and wire makes the Engine comparison a test of matching exact discovery and refusal behavior. No Engine-specific compression gain was measured.

Each representation decoded 4,224 and 16,896 rows, respectively, over the 65-request workloads. Every arm returned 4,160 rows. The receiver read 12,518 and 40,753 payload bytes per arm. Reuse retained 781 and 205 reference semantic bytes, with 8,444 and 2,696 bytes attributed to the same expanded CPython 3.11.13 directory graph across layouts. The reread paths retained zero directory bytes between requests. All reuse arms saved logical bytes at request two. Global packing saved logical bytes at request one versus the same policy on DFP7.

## Receiver costs

| Samples per frame | Validated setup, DFP7 → global, µs | Global reread paired penalty vs DFP7, µs | Global reuse paired saving vs DFP7, µs | Global reuse saving vs global reread, µs |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 62.4 → 78.1 | 574.8 [303.3, 712.9] | −4.1 [−20.5, 12.9] | 2,931.6 [2,891.8, 3,028.5] |
| 256 | 41.8 → 43.7 | 288.8 [143.3, 330.5] | −52.2 [−108.4, 113.2] | 1,279.1 [1,146.7, 1,407.3] |

Results are the corrected run, with five measurements and ranges across paired trials. Setup columns show the medians for each path. Global rereads were slower in every pair. With reuse, the packed versus raw restart timings crossed zero at both frame sizes. Reuse within global packing stayed faster by the second request in every pair. These are local application measurements including setup. Read counts measure bytes delivered to the receiver.

The one-run full restoration times for global packing were 954 and 581 µs. Constructing the global restart archive from ready DFP7 components took 32.9 and 16.3 µs. DFP7 control construction cost 1,918 and 774 µs, including 33.1 and 19.3 µs to repack the original encoded DFA4. The Engine probe subprocess took about 3 ms at each size, including process overhead. Native solver observations are in the receipt. Primary peak RSS was 33,685,504 bytes, with a conservative 5,439,488-byte peak over reaped children, including Git preflight subprocesses.

## Verification and failure record

The independent parser verified all 10 complete archive inverses against the exact DFP7 controls and all 1,300 exact unbuffered chunk outputs and read spans. It independently verified paid byte costs, per-group cost minima, exact witness eligibility, attributed retained state and all 38 timing and logical contrast records. Synthetic tests covered malformed restarts, missing support, packed padding, partial and crossing requests, and skipped versus touched corruption. There were zero restore or byte-accounting failures. Held-out and different-site data stayed closed.

A candidate loop reused the control start variable in the first frozen run, making the isolated DFA4 construction sub-timing negative at both sizes. Receipt review caught the defect. The original measurements and their independent replay are preserved. The signed correction changed the timestamp variable and added a nonnegative, additive timing regression. Both frozen revisions passed independent pre-score review. Corrected archives, restart models and chunk read traces agree exactly with the originals. The corrected timing splits are nonnegative and sum to the recorded control totals. [First freeze](https://github.com/yochaiak/soul-research/issues/71#issuecomment-7950442255) · [Failure](https://github.com/yochaiak/soul-research/issues/71#issuecomment-7950464902) · [Correction freeze](https://github.com/yochaiak/soul-research/issues/71#issuecomment-7950593651)

[Corrected primary receipt](receipts/development-macos-arm64.json) · [Corrected independent replay](receipts/independent.json) · [Initial primary receipt](receipts/development-initial-timing.json) · [Initial independent replay](receipts/independent-initial-timing.json)

## Reproduce

Use the source pinned by the [protocol](PROTOCOL.md), Rust 1.97.1 for the Engine probe, CPython 3.11.13 in both receivers, and Zstandard 1.5.7.

The frozen build files name Engine 0.3.1 by an earlier commit number. The present one is `6dd068fbaac97f207edb0e5cf2750c8126d1aec4`, tag `v0.3.1`. The commands build the probe from a copy with that number. The copy also holds the probe of COMPRESS-006, because this one includes its source.

```sh
cd reproductions/soul-compress-008
shasum -a 256 -c protocol.sha256
copy="$(mktemp -d)"
git -C .. archive HEAD soul-compress-006/engine_probe soul-compress-008/engine_probe | tar -xf - -C "$copy"
earlier="$(sed -n 's/.*rev = "\([0-9a-f]*\)".*/\1/p' engine_probe/Cargo.toml)"
sed -i.bak "s/$earlier/6dd068fbaac97f207edb0e5cf2750c8126d1aec4/g" "$copy"/soul-compress-008/engine_probe/Cargo.*
cargo build --release --locked --manifest-path "$copy/soul-compress-008/engine_probe/Cargo.toml" --target-dir engine_probe/target
python3.11 -B -m unittest -v test_restart.py test_run.py
python3.11 -B independent.py --self-test
frozen=79a4f4e6973d8bad786287e51c4680d2e56daae5
probe="$PWD/engine_probe/target/release/compress008-engine-probe"
scratch="$(mktemp -d)"
python3.11 -B run.py /path/to/uci.zip --engine-probe "$probe" \
  --frozen-commit "$frozen" --scratch "$scratch/archives" --receipt "$scratch/primary.json"
python3.11 -B independent.py --source /path/to/uci.zip --engine-probe "$probe" \
  --frozen-commit "$frozen" --scratch "$scratch/archives" --primary "$scratch/primary.json" \
  --receipt "$scratch/independent.json"
```

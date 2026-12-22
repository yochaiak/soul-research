# Independent verification of COMPRESS-001

The independent Python implementation translates the [published WEAK contact law](https://github.com/yochaiak/soul-engine/blob/v0.3.1/docs/SOUL-RUNTIME.md#weak-contact-law) into exact rational arithmetic. It enumerates both descendants of every nonempty binary history through depth 16. Each rational pair is converted to the frozen 16-byte coordinate record only after checking its denominator. The independent archive reader follows the study protocol with its own coordinate tree and compares complete decoded bytes.

| Panel | Original bytes | Command archive bytes | Byte comparison |
| --- | ---: | ---: | --- |
| Ordered exhaustive Scope histories | 16,777,216 | 131,081 | Exact in both readers |
| Seeded sampled Scope histories | 1,048,576 | 8,201 | Exact in both readers |
| Out-of-law sampled stream | 1,048,576 | 1,048,585 | Exact in both readers |
| Deterministic pseudorandom stream | 1,048,576 | 1,048,585 | Exact in both readers |
| Pinned public source | 1,705 | 1,714 | Exact in both readers |

The two Scope panels fit the same command bytes with the exact conventional recurrence. The ordered panel also reconstructs from a 9-byte enumeration recipe in both readers. Both methods rely on the fixed public contact law. The out-of-law, pseudorandom and source-code controls use literal storage and gain 9 bytes of format overhead.

The reference reproduces all 131,070 distinct pairs across depths 1–16. The original pilot's 3,056-byte coordinate sample and 512 Boolean tables remain unresolved pending the underlying fixtures and wire specifications.

## Reproduction

From this directory in a full repository checkout, build the pinned Rust executable and run the Python grade. The grade compares the independent fixtures to freshly generated Engine bytes, measures complete archive sizes, reconstructs all five panels with both readers and checks the implicit enumeration mode.

```sh
cargo build --release --locked
python3 independent-verifier.py --engine target/release/compress-001
```

The recorded grade ran on macOS 26.2 arm64 with Python 3.9.6 and Rust 1.97.1. [Exact receipt](independent-verifier.json) · [Frozen protocol](PROTOCOL.md)

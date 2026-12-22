# COMPRESS-001 | Recovering binary Scope commands

The [frozen protocol](PROTOCOL.md) defines the proposed Cycle 95 reproduction. The [pinned SOUL Engine 0.3.1](https://github.com/yochaiak/soul-engine/releases/tag/v0.3.1) and a separately authored rational implementation both found **131,070 distinct final coordinate pairs** across all Boolean Scope words of lengths 1 through 16. Both readers reconstructed the exact output in all five frozen panels. [Independent grade](independent-verifier.json)

| Panel | Original bytes | Engine archive bytes | Best measured comparator | Comparator bytes |
| --- | ---: | ---: | --- | ---: |
| Ordered full-depth trajectories | 16,777,216 | 131,081 | Implicit enumeration with the same supplied law | 9 |
| Sampled full-depth trajectories | 1,048,576 | 8,201 | Explicit commands with independent rational replay | 8,201 |
| Sampled trajectories after one altered byte | 1,048,576 | 1,048,585 | xz | 126,164 |
| Pseudorandom control | 1,048,576 | 1,048,585 | Raw bytes | 1,048,576 |
| Pinned public JavaScript source | 1,705 | 1,714 | Brotli | 706 |

Each full-depth trajectory contains 256 expanded bytes. Each history needs two bytes when its generator is supplied. The nine-byte archive framing gives 99.2187% savings on the ordered panel and 99.2179% on the sampled panel. xz was the smallest generic archive for both panels, at 617,264 bytes and 126,172 bytes respectively. An equally informed conventional reader uses the same two-byte command words. The ordered enumeration can convey the entire sequence with only the nine-byte outer framing. One altered coordinate, a pseudorandom control and the JavaScript source all use literal fallback.

The encoder infers command bits by evaluating the two supplied next-state transitions and matching both exact resident coordinates. It never receives the generator seed or fixture command words. The contact law, canonical serialization and 16-step grouping are supplied assumptions. The research archive lacks embedded integrity metadata. [Full measurements](results.json)

The synthetic sizes and distinct count reproduce numerical counterparts to two pilot observations. The original pilot archive and its layout were unavailable. The 3,056-to-80 byte coordinate claim and 8,192-to-2,440 byte Boolean table claim remain unresolved pending exact fixture and archive provenance. No external-data savings threshold was scored. [Pilot issue](https://github.com/yochaiak/soul-research/issues/56)

## Reproduce

Use Python 3, Rust and Cargo in a Git checkout with the specified Research fixture revision. Cargo fetches the pinned public Engine on first build. The fixed compressor comparisons use installed gzip, xz, Zstandard, Brotli and LZ4 when present.

```sh
cd reproductions/soul-compress-001
shasum -a 256 -c protocol.sha256
work=$(mktemp -d)
python3 -B run.py "$work" > "$work/measurements.json"
python3 -B independent-verifier.py \
  --engine target/release/compress-001 \
  --engine-archive "$work/ordered.sca" \
  --engine-expansion "$work/ordered.bin"
```

Archive sizes and digests should match the committed measurements. The throughput values come from one warmed subprocess run per method on an Apple M4 Pro and include startup and pipe I/O. They do not measure platform portability, energy, peak memory or production streaming.

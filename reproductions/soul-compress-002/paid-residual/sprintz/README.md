# Sprintz specialist comparator

The bridge compiles the original Sprintz Delta and XFF/FIRE entry points at the pinned upstream commit. Sprintz source is fetched at build time under its [Apache-2.0 license](https://github.com/dblalock/sprintz/blob/a056cdb67d049669875ab5487359aca99ae873ea/LICENSE). It stages each little-endian i32 as two interleaved u16 lanes, low half followed by high half. Metadata is enabled at two dimensions. The native header is eight bytes. The standalone archive adds a four-byte layout marker, `SD16` for Delta or `SX16` for XFF. The integrity-normalized length includes an additional four-byte CRC-32 over restored source bytes.

The upstream 16-bit interface returns a word count that can round an odd frame down by one byte. The bridge returns the bytes through the first byte beyond the reported word count for inspection. An independent two-lane frame walker parses metadata, per-block bit widths, run counts and the literal tail to calculate the actual native byte length. It checks the decoded row count and frame boundary before the upstream decoder is invoked. The staging probe byte counts only when the frame extends to it.

## Run

From the Research checkout, after deriving the frozen development panels and exporting the two selected conventional clock archives, run:

```sh
python3 reproductions/soul-compress-002/paid-residual/sprintz/run.py \
  --panels "$panels" \
  --clock-archive "$clocks/clock.tck" \
  --jittered-clock-archive "$clocks/jittered_clock.delta_zstd" \
  --receipt "$results/sprintz-native.json"
```

Use Linux x86-64 with AVX2 and BMI2, Clang, and Zstandard CLI 1.5.7 on the path. The runner fetches the exact pinned upstream commit and records compiler, options, executable digest, complete archive accounting and five measured repetitions after a warm-up. Linux pins the codec to one CPU and limits the codec child to 64 MiB of virtual address space. Each timed repetition includes the wrapper, staging, subprocess I/O, upstream codec, normalization and exact restoration check. Rosetta can run functional checks with `--allow-translated`; those receipts carry no timings. Pass `--export` with a new scratch directory to keep the normalized and paired archive bytes locally. The study records receipts and digests.

The synthetic control matrix includes bit boundaries, missing sentinels, negative transitions, and partial tails. The runner also checks all six fixed development panels. When verifying paired input, it selects the smallest exact timestamp archive available from the supplied conventional reference and the qualified Sprintz arms and verifies the entire interleaved voltage and clock input. This harness is scoped to encoder-originated archives.

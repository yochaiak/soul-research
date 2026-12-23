# COMPRESS-002 | External exact-law development trial

The [frozen protocol](PROTOCOL.md) follows [COMPRESS-001, proposed global Cycle 95](../soul-compress-001/). This development run has no new published global cycle number. The [research issue](https://github.com/yochaiak/soul-research/issues/58) tracks the independently reviewed held-set protocol.

SOUL Engine affine and polynomial acquisition yielded the same archive as a conventional finite-difference check in every panel. The voltage stream yielded zero exact affine or quadratic blocks. The clock control yielded 64 affine blocks, and fixed first differencing plus Zstandard used substantially fewer bytes. Both Engine and conventional representations reconstructed the exact input with the Rust decoder and a separate Python reader.

| Panel | Typed input bytes | Engine bytes | Engine blocks | Smallest measured comparator |
| --- | ---: | ---: | --- | --- |
| Household voltage | 16,384 | 16,456 | 64 literal | Delta + Zstandard, 7,509 bytes |
| Household clock | 16,384 | 1,096 | 64 affine | Delta + Zstandard, 33 bytes |
| Voltage with three altered readings | 16,384 | 16,456 | 64 literal | Delta + Zstandard, 7,518 bytes |
| Pseudorandom control | 16,384 | 16,456 | 64 literal | Raw, 16,384 bytes |

The tested candidate family contains exact affine and exact quadratic blocks over a supplied sample index. The Engine fits integer observations with the existing released interfaces. The serialized description contains an initial value and differences, or every original sample when a match is absent. The test measures derived, losslessly reconstructed typed streams. The whole upstream CSV was outside the study scope. The timed processes include startup and piped I/O, and the Python delta transform is outside the reported codec process timings. These short development measurements are unsuitable for a throughput claim. [Development receipt](development.json)

Evaluate residual coding as a new hypothesis before opening the held data. Compare acquired predictors with fixed finite differences using the same residual coder, framed bytes and time budget. A positive result would require lower complete bytes at exact reconstruction, comparative cost measured on an independent held receiver, and causal attribution through a matched conventional arm.

## Reproduce

The upstream source is Georges Hebrail and Alice Berard, *Individual Household Electric Power Consumption*, UCI Machine Learning Repository, [DOI 10.24432/C58K54](https://doi.org/10.24432/C58K54), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This directory carries the derivation code and aggregate receipt. Download the original ZIP from the [upstream dataset page](https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption). The harness confirms the recorded ZIP digest and reads only the registered development rows.

```sh
cd reproductions/soul-compress-002
shasum -a 256 -c protocol.sha256
cargo test --locked
python3 -B run.py /path/to/the/upstream-dataset.zip
```

The first build fetches the pinned Engine. Zstandard comparisons use the system `zstd` executable. All byte and digest results should match the receipt when run with the recorded versions.

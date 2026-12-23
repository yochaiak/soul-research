# Time-local optical reference on held RoboLoc-G motion

The independent OptiTrack Grua channel matched all 24 requested held epochs to
a valid optical frame under the declared timing gate. The observer used the
original logged gantry indication, expressed in the native optical frame.
The reference was the separate optical measurement of the moving platform.
A fixed +16.2 ms offset from the source's separate random2 take was applied
before matching. Independent exhaustive search reproduced the selected
gantry row and optical frame identities for all 48 requests over development
and held takes. [Dataset, alignment and instrument characterization](https://doi.org/10.5281/zenodo.24752871) ·
[Author processing code](https://github.com/GTEC-UDC/roboloc-g-dataset-code)

The 24 held optical indications contained 14 negative and 10 nonnegative X
values. The interval rule agreed on all 23 decisions and abstained once. The
point-sign comparator agreed at all 24 epochs. Both readers used the same
24 logged indications. The empirical interval added no observed correctness
on this panel. The no-read and hard-bound arms each abstained 24 times. All 96
injected invalid-read controls refused. This establishes sign agreement
against a time-local, independently measured reference under the source
alignment. It leaves absolute timing and physical position bounds open.

## Test scope

The held take was zigzag3. Development was zigzag1, with the 90th-percentile
nearest-rank margin fixed at 8.2028368339192 mm (rank 22 of 24) before held
scoring. This is a development statistic. Adjacent observations on a
trajectory are correlated. There is no claimed 90% predictive coverage.
The same result evaluated on the frozen sensitivity subset with absolute
optical X above 12.04 mm gave 23 agreements in 23 decisions for both arms.
That scale is twice the source's combined standard uncertainty for the
uncorrected gantry. It is an exclusion used to check sensitivity.

After applying the published correction, the matched timestamp distances
were at most 4.2814 ms, with mean 2.104625 ms. They measure proximity between
the reported timestamps, conditional on the fitted time offset. Held X
disagreements ranged up to 5.690224 mm, with mean 1.920551 mm. The detector
and gantry channels are physically separate. Their common fitted frame and
timing alignment limit what can be said about absolute error.

The selected OptiTrack CSV headers explicitly say millimeters. The custodian
recorded the mismatch with the general dataset description before scoring.
The [unit clarification](PROTOCOL.md#unit-clarification-before-numeric-observation-access)
preserves the original threshold, frame, schedule and tolerance. This work
uses the gantry export before any position-dependent offline correction
fitted to optical data.

## Costs and reproduction

The independent custodian checked 77,326,742 compressed source bytes and
parsed 984 gantry and 13,129 optical rows for development, and 1,196 gantry
and 15,810 optical rows for the held take. Preparation cost 0.72 seconds
wall time and 31,178,752 bytes peak RSS in the recorded run. The observer
received a 7,538-byte envelope and generated a 6,995-byte transcript.
On this host loading and verifying the envelope took approximately 0.098 ms,
and the reader and injected controls took 0.534 ms. Reader peak RSS was
19,857,408 bytes. Separate grading took 0.02 seconds and 20,119,552 bytes
peak RSS. These measures cover archive preparation and processing costs.
The optical and gantry sensing costs of the original campaign are unavailable.

The [protocol](PROTOCOL.md), [opaque archive digests](SOURCE.json) and
[reader transcript](https://github.com/yochaiak/soul-research/issues/92#issuecomment-7954527530)
were committed before their dependent acquisition, parsing and grade stages
respectively. Two observer runs used the exact reader under network denial
and with access to both original archives and the held reference denied.
The [aggregate receipt](RESULTS.json) omits held optical values.

From this directory use Python 3.11+, an IANA time zone database with
Europe/Madrid, and the two original archives downloaded at the URLs in
SOURCE.json. A separate custodian should retain the reference and verify the
participant envelope digest. Freeze the transcript digest before grading.

```sh
scratch=$(mktemp -d)
gantry=/path/to/GROUND_TRUTH.zip
optical=/path/to/OPTITRACK_MEASUREMENTS_CSV.zip
gantry_sha=$(python3.11 -IBS -c 'import json; print(json.load(open("SOURCE.json"))["archives"]["GROUND_TRUTH.zip"]["sha256"])')
optical_sha=$(python3.11 -IBS -c 'import json; print(json.load(open("SOURCE.json"))["archives"]["OPTITRACK_MEASUREMENTS_CSV.zip"]["sha256"])')
python3.11 -IBS prepare.py "$gantry" "$gantry_sha" "$optical" "$optical_sha" \
  "$scratch/provider.json" "$scratch/held-reference.json"
provider_sha=$(shasum -a 256 "$scratch/provider.json" | cut -d ' ' -f 1)
python3.11 -IBS read_motion.py "$scratch/provider.json" "$scratch/transcript.json" \
  --manifest SOURCE.json --provider-sha256 "$provider_sha" --metrics "$scratch/metrics.json"
transcript_sha=$(shasum -a 256 "$scratch/transcript.json" | cut -d ' ' -f 1)
python3.11 -IBS grade.py "$scratch/provider.json" "$provider_sha" \
  "$scratch/held-reference.json" "$scratch/transcript.json" "$transcript_sha" | diff -u RESULTS.json -
```

RoboLoc-G v3 is the work of Tomás Domínguez-Bolaño, Ángel Carro Lagoa,
Valentín Barral Vales, Carlos J. Escudero and José A. García-Naya,
released under CC BY 4.0. [Official dataset](https://doi.org/10.5281/zenodo.24752871)

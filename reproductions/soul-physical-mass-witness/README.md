# Calibrated physical witness from a held mass comparison

The SASO NMCC reader's expanded-uncertainty rule issued four below-nominal
decisions and withheld one. All four agreed with the independently held UME
reference and its before/after point-sign checks. Ordinary point-sign issued
five decisions and all five agreed. At the reported coverage, the interval
rule withheld one decision without improving observed agreement.

The result comes from the five stainless steel standards in BIPM comparison
GULFMET.M.M-S2. These are archived physical laboratory measurements. The
participant and reference laboratories measured the same traveling artifacts
at different times. The pilot measurements bracket the participant episode.
The report supplies expanded uncertainties with coverage factor 2 and a
separate calibration-comparison criterion. Table 4 reports two normalized
deviations beyond unity. The sign result therefore addresses only the stated
nominal-mass threshold. [BIPM final report](https://www.bipm.org/documents/20126/48150699/GULFMET.M.M-S2.pdf/8e9ac65a-7c27-ca3c-59b4-f8430c797948)

## Evidence and cost

| Reader | Logical participant records | Decisions | Reference agreements | Abstentions |
| --- | ---: | ---: | ---: | ---: |
| Expanded-interval rule | 5 | 4 | 4 | 1 |
| Point sign | 5 | 5 | 5 | 0 |
| No read | 0 | 0 | 0 | 5 |
| Require deterministic error bound | 5 | 0 | 0 | 5 |

All five reference intervals decided, and their respective pilot endpoint
point signs agreed with the reference direction. All 20 injected invalid-record
controls refused. The original historical measurements and manufactured
receiver controls have separate roles in the test. The endpoint point
estimates and the participant's reported expanded interval supply neither a
deterministic error bound nor an independent measurement at the participant's
physical time. Reported coverage does not bound the actual mass of an
individual artifact with certainty between the laboratory measurements.
[Expanded uncertainty definition](https://jcgm.bipm.org/vim/en/2.35.html) ·
[Coverage interval definition](https://jcgm.bipm.org/vim/en/2.36.html)

The independently prepared observation envelope was 1,089 bytes. The exact
reader produced a 1,654-byte transcript with 19,808,256 bytes peak process RSS.
It spent about 0.225 ms loading and checking the observation bytes and 0.153 ms
running the decision and injected controls on this host. A separate custodian
timed source digest verification, Poppler extraction and the source split at
0.05 s wall time and 20,840,448 bytes peak RSS, excluding visual review. The
independent grader took 0.02 s and 19,791,872 bytes peak RSS. These are archival
replay measurements. Both decision arms consume the same five prepared records.

## Reproduce

The [protocol](PROTOCOL.md) was committed with a DCO sign-off before retrieval.
The [opaque report digest](SOURCE.json) was committed before opening the
measurement tables. The custodian rendered the two relevant PDF pages, checked
column roles and units, and held UME values separately. The frozen reader ran
twice with network and reference access denied. The resulting transcript
matched byte for byte before the custodian opened the grade. [Transcript commitment](https://github.com/yochaiak/soul-research/issues/85#issuecomment-7954149086)

Download the pinned report from SOURCE.json. For a held evaluation, an
independent custodian prepares the two files and releases only the participant
envelope and its digest. Use Python 3.11 or newer and Poppler's pdftotext from
this directory. Verify the table headers and their units visually against the
original PDF before relying on text extraction.

```sh
scratch=$(mktemp -d)
report=/path/to/GULFMET.M.M-S2.pdf
source_digest=$(python3 -IBS -c 'import json; print(json.load(open("SOURCE.json"))["sha256"])')
python3 -IBS prepare.py "$report" "$scratch/provider.json" "$scratch/reference.json"
provider_digest=$(shasum -a 256 "$scratch/provider.json" | cut -d ' ' -f 1)
python3 -IBS read_mass.py "$scratch/provider.json" "$scratch/transcript.json" \
  --manifest SOURCE.json --provider-sha256 "$provider_digest" --metrics "$scratch/metrics.json"
transcript_digest=$(shasum -a 256 "$scratch/transcript.json" | cut -d ' ' -f 1)
python3 -IBS grade.py "$scratch/provider.json" "$provider_digest" "$scratch/reference.json" \
  "$scratch/transcript.json" "$transcript_digest" "$source_digest" | diff -u RESULTS.json -
```

The [aggregate receipt](RESULTS.json) contains the grade and control counts.
The study reuses reported expanded uncertainty for a registered sign decision.
It finds no positive deterministic physical witness and supplies no basis to
promote a stable runtime capability.

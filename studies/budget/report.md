# Additional 32-observation comparison · private native result

**A deliberately matched prior helped under limited evidence.** The imported copy solved **95 of 256** new panels. An ordinary solver informed of both possible families but given no prior history solved **32 of 256**. An ordinary solver given the same prior solved **95 of 256**. This isolates the value of the information supplied by the selected prior under a strict agreement rule. It does not show superior interpolation or autonomous choice of the right prior.

This is a **secondary study chosen after seeing the [original 64-observation result](../transfer/report.md)**. Its [protocol](protocol.md) and [registration](registration.json) preceded its own prospective draw. Keep the two denominators separate. At 64 observations the same no-history public-family baseline tied the imported copy.

## Results

All methods saw the same 32 settings in the same order. A complete panel required all 96 remaining settings correct with no abstentions. Both copies used the original frozen executable. The receiver selected the donor's four bytes before new target generation. The prior was experimentally matched. The competing public solver conditioned both possible families on the current evidence and required all surviving models to agree.

| Method | Complete / 256 | Correct | Wrong | Withheld |
| --- | ---: | ---: | ---: | ---: |
| Imported, donor and conventional same profile, each | 95 | 12,254 | 0 | 12,322 |
| Conventional public two-family adaptive | 32 | 5,139 | 0 | 19,437 |
| Original profile restored | 0 | 994 | 996 | 22,586 |
| Cold unrestricted | 0 | 0 | 0 | 24,576 |

The paired gain was **63 panels, 24.61 percentage points**. The methods tied on 193 and the imported copy lost none. Both families survived the public solver's consistency check in all 63 additional successes. An informed conventional method with the same matched prior made the same predictions as the imported engine. A conventional method that guessed among consistent models would have a different error policy. No comparison to every possible estimator is implied.

**All added complete solutions came from pair-effect panels.** Among 128 such panels the imported copy solved 95 and the public solver 32. Among 128 triple-effect panels both solved zero. The triple model admits 43 independent coefficients. Thirty-two observations cannot resolve all of them. The imported copy still gave 1,222 correct and 11,066 withheld answers in this stratum, versus 1,161 correct and 11,127 withheld for the public solver. Both had zero errors. Across both strata the restored, mismatched profile made 996 wrong predictions. An unsuitable prior may yield confident errors when available observations cannot exclude it.

| Batch and direction | Wins / losses / ties | Paired gain | 95% descriptive interval | One-sided exact p |
| --- | --- | ---: | --- | ---: |
| 1 A→B | 16 / 0 / 48 | 0.25 | [0.15625, 0.359375] | 0.000015259 |
| 1 B→A | 15 / 0 / 49 | 0.234375 | [0.140625, 0.34375] | 0.000030518 |
| 2 A→B | 21 / 0 / 43 | 0.328125 | [0.21875, 0.4375] | 0.000000477 |
| 2 B→A | 11 / 0 / 53 | 0.171875 | [0.078125, 0.265625] | 0.000488281 |

All four prospective comparisons passed the separately registered 0.0125 threshold. Intervals resample whole paired trials and describe variation within the tested mixture. They are not simultaneous confidence guarantees. No repeated tables across trials or rejected draws were observed.

## Costs and independent checks

Use the [primary environment](../transfer/report.md) and unchanged native binary. The 256 trials required 256 × 2 × 9 × 128 = 589,824 source observations for two trained copies. A third synthetic history was generated solely to preserve the primary generator and never entered a learner. Each arm used 8,192 target contacts across trials. Four native prediction paths including the restored control used 32,768 contacts. Two ordinary comparisons each used 8,192. The cold and ordinary public-family methods require no training observations. Communication uses four binary profile bytes per transfer. No language model was used.

Measured duration through grading was 9.936 s, including 9.373 s evaluator CPU and 1.209 s native CPU across workers. Peak evaluator RSS was 33,341,440 bytes. Donor, receiver with restoration, and cold aggregate CPU were 422.699, 433.500 and 353.097 ms. Their highest individual RSS values were 1,523,712, 1,589,248 and 1,523,712 bytes respectively. Python elapsed time included 2,600.258 ms source preparation, 120.088 ms target generation, 97.559 ms ordinary same-profile calculation, 159.219 ms public-family calculation and 4,303.353 ms grading. Total time includes additional source verification, process handling, journal work and statistics. These single-run measurements do not support cross-language speed or physical energy claims.

[Sixteen development trials](dev/summary.json) checked integrity before registration. Manifest SHA-256 `4770de7f2413b3c4f10e443c25dac4b9119eba263a097cb377ed51cffedf2b8b` binds the secondary code, protocol and primary inventory. The [journal](formal/journal.jsonl) records selections and pre-grade predictions. [All trial receipts](formal/trials.jsonl) include seeds, observations, timing, statuses, ranks and costs. [Complete summary](formal/summary.json) includes both strata. A second execution of the column-space verifier regraded all 256 cases and aggregate results successfully, independently of the native learner and conventional row solver. This is a local verification using a separate algorithm. No external replication is claimed.

```sh
python3 -B studies/budget/study.py verify
```

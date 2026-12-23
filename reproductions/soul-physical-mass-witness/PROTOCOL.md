# Calibrated mass witness protocol

## Source and held membership

Use the BIPM KCDB final report *Bilateral comparison of stainless steel mass
standards, GULFMET.M.M-S2*, January 2018. The weights circulated from TÜBİTAK
UME to SASO NMCC and back to UME. Freeze all five nominal artifacts in this
order: 5 mg, 2 g, 50 g, 1 kg, 2 kg. The participant reader sees only the SASO
NMCC measurements in Table 3. An independent custodian verifies the printed
units and column headers visually and retains UME-only Table 2 and the two
UME endpoint point estimates in Table 1 for grading. Check from the report
that Table 2 uses only UME measurements. Otherwise stop and report a
provenance failure. Pin the institutional URL, opaque PDF size and SHA-256
before reading any numerical tables. Hold the UME values outside the reader
until recording the SHA-256 of the reader transcript. [BIPM final report](https://www.bipm.org/documents/20126/48150699/GULFMET.M.M-S2.pdf/8e9ac65a-7c27-ca3c-59b4-f8430c797948) ·
[Comparison publication](https://doi.org/10.1088/0026-1394/56/1A/07008)

## Decision and comparison

The physical target is whether an artifact's conventional mass at the
participant's measurement is at least its own nominal mass. Evaluate the
printed signed deviation and expanded uncertainty using exact rational
arithmetic, in mg. The threshold is zero and is fixed for every artifact.
Respect the report's stated coverage factor of 2. For this uncertainty-aware
arm, issue a positive if the closed interval is wholly nonnegative, a negative
if it is wholly strictly negative, and abstain otherwise. In particular an
upper endpoint of zero with negative lower endpoint admits both classes.
Reject malformed readings, non-finite or untyped decimals, nonpositive
uncertainty, wrong units or coverage factor, broken report/circulation epoch
identity or mismatched artifact. Restrict the calculation to the historical
reported uncertainties and measured artifacts.

The reference grade uses independently reported UME-only Table 2 with the
same interval rule, and also requires both UME endpoint point estimates in
Table 1 to be on the same side as that interval conclusion. Separate endpoint
uncertainties are required for endpoint-interval conclusions. This test uses
the Table 1 endpoints only as point-estimate checks. Report cases where the
UME interval straddles nominal, the endpoint estimate signs disagree, the
Table 3 estimate is withheld, and the two independently decisive estimates
disagree. Grade published-coverage comparison only on jointly decisive and
bracket-consistent artifacts. Keep all five in the denominator for coverage.

Compare with a point-sign reader fed the same Table 3 record, and a no-read
baseline that abstains. Both main readers share the exact inputs and report
one already recorded observation per artifact. No additional physical sensing
or selection is performed. A separate hard-bound reader abstains because the
report supplies expanded uncertainties and endpoint observations. It has no
deterministic bound on the true value or a mid-circulation deviation. The
expanded intervals do not supply a joint success probability across the
accepted rows, nor a deterministic hardness result for physical noise.
[Expanded measurement uncertainty](https://jcgm.bipm.org/vim/en/2.36.html)

## Controls and accounting

Rotate participant records by one artifact and verify that even an otherwise
decisive-looking record is rejected for the wrong nominal identity. Reject a
changed circulation identifier on a copied current record with unchanged
measurement values, and reject missing records and wrong coverage factor.
Execute these injected controls for each object. Separately check exact
zero-touch masks with stated hand-constructed examples to verify interval
boundary arithmetic. These are receiver controls on archival inputs.

Record the denominator, decisions, independently gradeable decisions,
disagreements, results of the exact-hard-bound arm and each refusal control.
Record provider read counts and replay bytes, measured time and memory where
available. Article table extraction, source verification and custodian
reference review are preparation costs. Actual laboratory instrument costs
are outside the available observations. Do not infer acquisition savings,
stationarity between pre/post measurements, physical valve state, or a SOUL
Engine gain from this comparison. Conditions for an exact positive physical
claim remain falsifiable by a hard sensor bound and time-local independent
reference.

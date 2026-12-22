# Time-local optical reference for a held motion witness

## Source and experimental scope

Use RoboLoc-G version 3, Zenodo record 24752871, CC BY 4.0. Acquire only
`GROUND_TRUTH.zip` and `OPTITRACK_MEASUREMENTS_CSV.zip`. Record their original
URLs, bytes and SHA-256 while both archives are opaque. Open members only after
the source pin. The data were collected on July 2, 2025. The observer is the
uncorrected logged gantry position expressed in the author's published
OptiTrack coordinate frame (`*_ground_truth_optitrack.csv`, position in mm).
The separate physical reference is the native optical X position of rigid
body Grua in mm as identified by the selected files' export headers. Use the source's uncorrected frame
transform as already applied in the observer export. The relative frame and
time alignment are estimated, so errors in the coordinate frame can be shared.
The observer is a logged gantry indication, and the grading reference is an
independent physical instrument. [Dataset and license](https://doi.org/10.5281/zenodo.24752871) ·
[Author processing code](https://github.com/GTEC-UDC/roboloc-g-dataset-code)

Use take zigzag1 for development and zigzag3 as the completely held take.
The separate author alignment take random2, the offline-corrected gantry
archive, and other motion captures are outside the fit, decision and grade.
Define the target as optical reference X at least zero in the published
OptiTrack coordinates. The data give actual measured motion and a separate
optical reference for aligned epochs. This experiment does not ask whether
other trajectories or the motion between samples satisfy the target.

## Frozen epoch requests

For each take, form 24 requests at equally spaced fractions i/25 for i=1..24
of the interval from the first to last observer timestamp. Timing metadata
alone defines membership. Preserve all requests, even if no measurement pair
exists. Pick the closest logged gantry timestamp at most 0.050 s from a
request. From the optical capture start (Europe/Madrid) and per-frame relative
second, form an absolute timestamp and add the author's fixed +0.0162 s
uncorrected-gantry synchronization offset. Match the closest optical frame
with a finite Grua X reading within 0.010 s of the selected gantry timestamp.
Break ties toward the earlier timestamp, then toward the earlier row. Use
exact timestamp arithmetic and no interpolation. Do not refit synchronization
or the coordinate frame from either of the experiment's two takes. The
0.010 s gate is an observed residual between corrected timestamps, not a
physical bound on synchronization error or motion during that residual.
Record each missing epoch and the skew on admitted pairs.

The custodian prepares development absolute X discrepancies and an
observation-only held envelope containing the gantry estimates and optical
timestamps, with neither held optical X nor reference grades. Timing
availability is an explicit gate observable. Hold the optical measurement
values independently until the observer transcript is committed.

## Decision and costs

If fewer than eight development pairs qualify, stop and report a feasibility
failure. Use the ceiling of 0.90 times the number of development discrepancies
as the one-based nearest rank of their sorted absolute values. Use that
empirical margin on both sides of the held gantry indication. An interval
wholly at or above zero authorizes a positive. An interval with a negative
upper endpoint authorizes a negative. All other cases abstain. The empirical
margin is a development statistic, without a guaranteed coverage probability
or a deterministic error claim. The point-sign arm uses the same observed
position and timing gate. The no-read and hard-bound arms abstain. Source
documentation does not give an end-to-end deterministic optical/gantry
position and synchronization guarantee.

Grade each decided eligible epoch against the sign of the native optical
reference. Also report a fixed sensitivity subset whose absolute optical X
exceeds 12.04 mm. That scale is twice the dataset's reported 6.02 mm combined
standard uncertainty for the uncorrected gantry over the calibration volume.
It is a sensitivity exclusion, not an uncertainty assigned to OptiTrack. Keep
the complete held denominator and grade independent of that cutoff. Report
missed pairs, positive and negative observations, decisions and disagreements
by arm. Separately exercise wrong-take, wrong-slot, stale timestamp with the
same value and missing-reference controls. Treat those injected cases as
offline validation of the archive interface.

Report actual archive preparation and replay work, retained data size,
development comparisons, logical read count and available time/memory
measurements. Samples within one trajectory are correlated. The protocol
qualifies a same-epoch independent reference under the stated synchronization
model and gating, with separate evidence required for a hard bound, a live
epoch protocol or a reusable Engine capability.


## Unit clarification before numeric observation access

The two selected CSV headers report `Length Units,Millimeters` and
`Coordinate Space,Global`. Their instance-specific units take precedence over
the generic repository description. The initial parser stopped at this mismatch
before reading optical numeric rows. The custodian preserves the native
millimeter values. The threshold, coordinate frame, requested epochs,
alignment gates and comparative policy remain as frozen at 42e6525.

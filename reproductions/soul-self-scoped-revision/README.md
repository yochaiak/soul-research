# SOUL renews scope from observations in a pinned read

An older model can match every previous witness while a new feature changes answers between those witnesses. This prototype gives SOUL a raw integer trace inside a real read-only SQLite transaction. The learner receives no revision number, epoch, change notification, piece count or breakpoint coordinate. It uses independently checked snapshot semantics to bind observations, scope inquiries and outputs to one current trace. The prior state is a bank of up to four sets of breakpoint coordinates. The reader remeasures current values even when previously learned coordinates turn out to recur.

## Scope and renewal

The trace contains integer coordinates 0 through 512. Primary-key uniqueness plus an exact row count and the domain extrema establish density. Inside this domain, a breakpoint is a coordinate x at which the adjacent differences y[x]−y[x−1] and y[x+1]−y[x] differ. A range inquiry executes an independent SQL count of these coordinates from the three joined raw rows. It reveals the number of current breakpoints in that range. A scalar count carries no breakpoint locations or fitted slopes.

SOUL first requests the current total. When the shape fits the read limits, it probes the adjacent values at previously learned coordinates, accepting each only if nonzero curvature is observed there. It stops probing retained coordinates once these observations account for the total. Any remaining breakpoints trigger subdivision of ranges. A count on the left half, with its already observed breakpoints subtracted, determines the unresolved count on both halves. A range with no unresolved positions ends, and a range whose unresolved count exhausts the available positions discloses all of them. This yields the exact current set.

When m breakpoints remain after checking retained coordinates, there are at most m active split ranges at each depth and at most ceil(log₂ 511) split depths. There is one root inquiry plus at most m·ceil(log₂ 511) additional range inquiries. This bound applies to inquiry calls. SQLite still reads the required center and neighbor rows for each range. The program separately counts those visits.

Between consecutive exact breakpoints, every adjacent difference is equal. The endpoint values therefore determine every current interior value by integer interpolation. The enforced magnitude limit on each stored value keeps both SQL subtractions inside signed integers. The learner returns the same-snapshot measurements it already obtained and interpolates the other certified outputs. An incomplete domain or exhausted learning budget routes queries to exact current authority. A missing coordinate produces a refusal. An expired or unpinned observation cannot authorize a prediction.

## Observed behavior

Three generated sequences contain 432 requests and 31,200 requested coordinates. The independent exhaustive grader checks every reconstructed 513-point trace. All 31,138 available answers are exact, and 62 queries for the missing coordinate are refused. SOUL certifies 336 requests. It interpolates 22,835 outputs and returns 1,405 values already measured in those snapshots. Current authority handles 6,960 queries across the 96 uncertified requests, including all 62 refusals.

- **Hidden changes.** In 48 requests, a triangular perturbation leaves every immediately prior three-point witness and both endpoints unchanged while adding three breakpoints. The authoritative count exposes the added structure. Every requested perturbation apex is returned exactly. Per request, 12–18 range counts inspect 1,025–1,088 center positions, including the 511-position root. Older bank entries occasionally locate a new breakpoint directly.
- **Recurring structure.** In 48 requests, geometry from an earlier nonconsecutive trace returns with new coefficients. The saved coordinates and one root count recover the complete current law in each case. The 48 root counts inspect all 24,528 center positions and current witness acquisition takes 1,392 point reads.
- **Pinned authority.** Separate writer connections commit 48 changed traces after the reader has pinned each old snapshot. All 48 in-flight requests remain coherent at their snapshot. Each following read observes the committed change and certifies it anew.
- **Refusal and repair.** All 48 missing-coordinate requests keep the prior witness bank and use present raw answers. All 48 complexity-budget cases preserve their exact authority outputs. A later usable snapshot resumes learning. Forty-eight affine traces with no breakpoints each certify using one root inquiry and two endpoints.

The recorded run executes 5,477 range inquiries covering 388,185 logical center rows and 1,164,555 logical center/neighbor instances. Density checks represent 221,568 row identities. In addition, the reader performs 9,323 point reads during acquisition and 6,960 direct authority lookups. SQLite's inspected query plan searches centers by a primary-key range and looks up each neighbor by its primary key. Its progress handler records 82,629 hundred-operation callbacks across the readers. The ledger measures logical row work and sampled interpreter activity.

## Reproduce

```sh
python3.11 -B self_scope.py > local.json
```

The program uses Python's SQLite interface on a filesystem supporting SQLite WAL. It creates and removes its own temporary databases in the working directory. Timings include the pin, learning, range scans, authority, answer generation and rollback. The deliberately overlapping commits are included in their requests. Generation of the synthetic traces, ordinary writes between requests and independent experimental grading are outside the timed reader path. The supplied guarantees are the exact authority query, the dense integer domain and the pinned read semantics. Without an appropriate current authority or equivalent bounded evidence, a silent change can leave every prior witness intact. The experiment demonstrates observable revision given those primitives.

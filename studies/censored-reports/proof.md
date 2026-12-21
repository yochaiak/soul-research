# When a successful policy hides which test is worth running

Cycle 92 computes an exact upkeep policy when the joint demand law has been calibrated. Cycle 93 shows why an ordinary successful short-circuit log can be insufficient even inside Cycle 92's aligned two-cause family. The same log is consistent with opposite optimal choices. An eligible alternative route can gather some of the missing evidence while performing ordinary work. A conventional adaptive planner equipped with the same observations makes the same decisions.

## What the old log can measure

Two already-eligible reports A and B can share one exact verified computation. Cold work costs 120 if either report eventually needs it. Maintaining the proof costs 80. Advance status inspections of A and B cost 17 and 11 respectively. As in Cycle 92, the inspections disclose exact future demand in the model. A positive inspection selects upkeep and ends exploration. A negative result permits another test or a return to cold work. Upkeep after every possible sequence is weakly dominated by immediate upkeep, since it adds nonnegative fees. This leaves cold, upkeep, A only, B only, A then B, and B then A.

The old policy always inspects A first and inspects B only after a negative A. Its log records `1`, `01`, or `00`. Any linkable B-specific delivery receipt for an A-positive case is outside this particular log. The probability of any eventual report is visible here as the chance of a positive trace.

Let the common cause be equally likely low or high. Conditional on the cause the two demand bits are independent. A has conditional probabilities `(1/4, 3/4)` in both worlds. B has probabilities `(1/5, 2/5)` in the low-overlap world and `(1/10, 7/10)` in the high-overlap world. Both types respond in the same direction to the common cause.

| Observable or hidden statistic | Low overlap | High overlap |
| --- | --- | --- |
| First A positive | `1/2` | `1/2` |
| A negative, then B positive | `1/8` | `1/8` |
| Both negative | `3/8` | `3/8` |
| Both positive, hidden by the old trace | `7/40` | `11/40` |
| Marginal B positive | `3/10` | `2/5` |

The old log has identical likelihood under both worlds at all sample sizes for independent opportunities. Its economic blind spot is missing overlap, rather than a lack of observations along the recorded path. If B's marginal is already known for the same complete cohort, the data identify overlap by subtracting `P(A=0,B=1)` from `P(B=1)`. A fully linkable delivery ledger also identifies it without querying live status again. Absence from incomplete delivery history cannot be counted as negative demand.

## Exact decision and robust comparison

Let `x = P(A=1,B=1)` and express fees and maintenance as savings relative to cold. Any positive avoids `120−80=40` work units before fees, and cold work averages `120·5/8=75`. The six policy savings, ordered as above, are `0`, `−5`, `3`, `40x−6`, `5/2`, and `17x−7/8`. The `17x` term comes from the probability of skipping the second inspection after a positive B. The best policy in the low-overlap world is A only at cost 72. The best in the high-overlap world is B only at cost 70. Using A only in both worlds costs 72 in both, and B only costs 74 and 70 respectively. One half A and one half B has regret 1 in both worlds. Every pure policy has average regret at least 1 under equal weights, and randomization cannot improve that lower bound.

For the full aligned family with the same fair cause and fixed A rates, preservation of the log means `3·p(B|low)+p(B|high)=1`. Alignment and valid probabilities give `x∈[1/8,3/8]`. A only is optimal through `x=9/40`, and B only above it. Each difference between two policy savings is affine, so admissibility throughout follows by comparing at both interval ends and the crossover. For minimax regret, mix A with probability `2/5` and B with probability `3/5`. The endpoint regrets equal `12/5`, and convexity proves the interior bound. Conversely, weight low and high endpoints by `3/5` and `2/5`. Every pure policy has weighted regret at least `12/5`, including policies that still inspect both reports. This certifies the robust mixture over the entire aligned interval. These mixtures quantify uncertainty and do not establish that randomization is operationally allowed in a governed workspace.

## Paying for information versus learning during ordinary work

Under equal prior odds on the two fixed worlds, no audit leaves a best average work cost of 72. A paid B inspection on an independently selected A-positive case sees a positive with probability `7/20` or `11/20`. After one such audit, the conventional Bayes decision uses B following a positive and A following a negative. Expected future work is `359/5 = 71.8` per stable opportunity. One audit costs 11 modeled units. Against the best fixed prior decision it therefore produces net savings only after more than 55 comparable future opportunities before extra overhead. With upfront selection, verifying and retaining effort adding `v`, and extra overhead `r` per future use, net benefit requires `N·(1/5−r) > 11+v`. This expression assumes the opportunity for the supplemental read is already available and accounts for waiting or assembling it in `v` when relevant.

Using B only once instead of A only as an ordinary eligible route has the same expected immediate work of 72 under the equal prior. It costs 2 extra units in the low-overlap world and saves 2 units in the high-overlap world. Its ordinary B observation has positive probability `3/10` or `2/5`. The same updated rule yields future work of `719/10 = 71.9`. Running A only gives identical observations in the two worlds and does not teach this distinction. The ordinary route's acquisition therefore has no additional expected task work for this prior, while its storage, selection, and verification overhead still matter. The paid audit improves expected work by only another `1/10` per future opportunity over this one ordinary sample. An application may acquire comparable evidence more cheaply from its already authorized and complete delivery records. The best multi-step combination of these choices is outside this calculation.

These calculations assume two exactly specified populations, stable authority and unchanged work charges. A change in the underlying production cohort can invalidate the calibration. Authority checks, model fit and transfer checks apply before considering the learned ordering. An ordinary exact adaptive planner sees the same posterior or sufficient statistics and matches these savings, including when it gathers its observations from ongoing work.

## SQLite execution and actual product boundary

The executable creates two separate in-memory finance ledgers with integer cents, 40 synthetic opportunities per world and 120 entries per opportunity. Some amounts are negative. Each scoped case has one opening subtotal and a correction. The cold path actually recomputes a SQLite aggregate; the upkeep path reads the provided synthetic proof and combines exact integer operands. Both paths emit the same verified cents for every requested report in each world. An independent Python sum verifies 408 delivered results across 480 policy and opportunity trials. Both complete old-policy transcripts, including the Boolean indication of an eventual delivery, are identical and include 20 `1`, five `01` and 15 `00`. The reference server delivers 32 individual report results in one world and 36 in the other. Those typed deliveries are deliberately outside the old log and explain why linking a complete delivery ledger restores identifiability. The replay verifies the restoration with an actual SQLite join.

The exact policy enumerator also agreed with both the separate individual-mask and the pruned count solvers from [Cycle 92](../latent-reports/proof.md) in 201 cases spanning the aligned family above. That cross-check was run against the previous sealed source. The main standalone replay does not need that source.

Among the 40 low-overlap cases, A only used 40 status reads, 20 proof reads and five cold sums over 600 input rows. In the high-overlap cases, B only used 40 status reads, 16 proof reads and nine cold sums over 1,080 input rows. The cold policy processed 3,000 declared rows per world. Counts describe actual SQL actions and input populations. Work charges in the model are assigned parameters, including the 80-unit upkeep charge, and are not inferred from runtime, row counts or observed disk traffic. SQLite internally optimizes operations. The proof fixture has precomputed opening operands and does not claim to measure production acquisition, engine latency, energy or system maintenance.

Applying either policy requires authorized data covering the same scope, verified costs and checks for calibration drift. In an actual application, a complete delivery cohort can avoid a live inspection. The comparison here uses synthetic inputs and does not change a production runtime.

## Replay

Run with Python 3.14 and its standard SQLite binding. The script opens in-memory databases and requires no packages, network, credentials or external files.

```sh
python3.14 -IBS replay.py | diff -u check.json -
```

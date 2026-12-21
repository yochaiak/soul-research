# Cycle 85 review of rejection work and hidden drift

The reviewed deterministic recurrence is exact for its stated finite horizon. Each eligible request yields the same kind of current proof whether it is rebuilt cold or successfully repaired. The cost schedule or its trusted bounds must be available when each retention decision is made. A cold rebuild supplies no classification of the previous proof. The verified allowance counts operational rejection or inconclusive attempts, including conservative verification failures, rather than only genuinely incompatible edits. Authorization is separate. If revoked, neither kind of computation may publish.

For a fixed deterministic policy, the adversary can calculate the policy's worst feasible path beforehand. A deterministic worst-path argument therefore covers both an adaptive adversary and a fixed schedule. It does not establish the minimax expected cost when the policy's random choices are hidden from an adversary that fixes one schedule before the lottery. Choosing the action before observing the current compatibility remains mandatory.

## Hidden randomization has a boundary of its own

Take three requests and at most one incompatible step. A rejected probe costs one unit above cold on any step. A verified success saves one, two or one unit on the three respective steps. Work is relative to the cold ledger. For example, against a cold cost of 15 per step the successful totals are 14, 13 and 14, and a rejection followed by cold costs 16.

In the deterministic Bellman rule with the allowance still available, the last step chooses cold. At step two the two probe branches are −2 and `1−1=0`, so its value is 0. At step one the two probe branches are `−1+0=−1` and `1−2−1=−2`. Its minimax excess is −1. The same lower bound holds for randomized policies if the adversary sees each realized choice before choosing its input.

Against a fixed unknown schedule, pick either of the following deterministic trees with equal probability. Both probe step one and probe both later requests if step one rejects. After a successful first probe, policy A uses cold for step two and probes step three. Policy B probes step two and uses cold for step three if step two succeeds, or probes step three otherwise.

| Outcome schedule | No rejection | Rejects at 1 | Rejects at 2 | Rejects at 3 |
| --- | ---: | ---: | ---: | ---: |
| A | −2 | −2 | −2 | 0 |
| B | −3 | −2 | −1 | −3 |
| Fair mixture, conditional expected excess | −5/2 | −2 | −3/2 | −3/2 |

The mixture's worst expected excess is −3/2. To see that it is optimal, take a fixed distribution with rejection at step two with probability 3/4 and at step three otherwise. The first step is always compatible and costs at least −1. Skipping step two leaves the third probe's expectation `(1/4)1−(3/4)1=−1/2`. Probing step two has immediate expected excess `(3/4)1−(1/4)2=1/4`. After that probe, the best third choice costs −1 when the second rejects and zero otherwise, an average of −3/4. Either second choice therefore costs at least −1/2 through the end. This gives the same −3/2 lower bound for all causal randomized policies. The lottery only changes what is checked. It changes no rule for accepting a proof. A conventional verified memoizer can implement it.

## What a late rejection costs

Use the original three-revision cost fixture and add a surcharge **d** incurred only on attempts that eventually reject, for example verification spent establishing that the change evidence has incomplete coverage. Its rejection excess becomes `2+d`. Successful gains stay 2, 2 and 4. The state's final probe costs `2+d` in its adverse branch when one failure might remain, and cold wins there. In the middle, the value with one possible failure is `min(0,d−2)`. At the first request the more expensive of the two probe branches is `d−4` for all d≥0. The resulting all-in minimax cost is `min(60,56+d)`. Unconditional probing has worst cost `58+d` and ties cold already at d=2. For d<2 the original adaptive tree remains optimal. Between 2 and 4 it can skip both later attempts after a first success, or probe later if the first rejection exhausted the allowance.

If the surcharge is instead paid on **every** probe, the gains become `2−d,2−d,4−d` as failure excess still rises to `2+d`. Along paths where all three attempts are used, the term is now three surcharges. Backward comparison gives exact all-in minimax cost `min(60,56+3d)`, with break-even d=4/3. The replay checks both formulas independently. An accounting regime that charges the full check only to completed proofs confuses these two boundaries.

## How to qualify the allowance

A bound b on latent incompatible revisions can be converted into a verified rejection allowance only with evidence about the validator. If at most e of the remaining actually compatible revisions can still produce inconclusive checks or no usable proof, the observable failure allowance is at most `min(n,b+e)`. This bound can be attained when the two failure sets are disjoint. A rejection that does not identify the cause cannot justify spending just one of two separate latent allowances. The policy can use the combined budget conservatively. With no bound on inconclusive checks, even perfect hypothetical repairability of the data does not establish cheap operational reuse. If a partial attempt must do proof work before aborting, that work enters the rejection cost regardless of whether the old data was in fact repairable.

There is a different expected-cost comparison if the independent evidence bounds the *whole contract's* breach probability by ε. For the original causal tree with cheap rejection, every covered schedule costs 56. Add the safeguard that the first observed second rejection immediately disables reuse for the rest of this fixed request sequence. The tree's worst uncovered schedule then costs 64, attained by rejections on both initial probes. It pays a surcharge on two attempted checks but sends only fresh authorized computations after either rejection. With the covered and breached schedule distributions otherwise arbitrary, this fixed tree has worst expected cost `56+8ε`, below the cold cost of 60 exactly when ε<1/2. This compares one tree against cold under a distinct probabilistic contract. It establishes no hard worst-case improvement when breaches are possible and does not certify a failure probability from observed successes.

## Scope

The modeled units measure the declared cost schedule. A product claim requires current source and grant evidence and actual costs of acquisition, verification and storage.

## Check the calculations

The replay enumerates distinct deterministic payoff vectors using partitions of the four feasible input schedules. It compares them against a feasible two-policy mixture and a matching fixed-input lower bound. It also checks the surcharge thresholds over 26 exact prices and enumerates all trajectories for the breach control.

```sh
python3 -IBS independent.py | diff -u independent.txt -
shasum -a 256 -c record-85.1.sha256  # at the site root
```

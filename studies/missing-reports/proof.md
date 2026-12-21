# Missing outcomes with bounded delivery selection

## What the evidence identifies

For the same source scope, let a be the observed fraction with a truthful delivered returning report and b the fraction with a delivered ended report. Let m = 1 − a − b be the missing fraction. Assume all three are positive. If a mass x of all cases is both missing and returning, the posterior among missing cases is q = x/m.

The ratio of delivery odds for returning versus ended requests is a(m−x)/(bx). Knowing a and b does not identify x. If independent evidence bounds this ratio between 1/Γ and Γ with Γ ≥ 1, the exact range is

    a/(a+Γb) ≤ q ≤ Γa/(Γa+b).

For any q in the interval, set the two missing masses to mq and m(1−q). They reproduce the same observed delivered counts and satisfy the assumed ratio. Without independent evidence for the odds bound, the delivered counts do not justify it. This algebra assumes truthful reports and a common scope. A sample on a different outcome or scope needs its own support.

With a = b = 1/4, m = 1/2 and Γ = 3, the two compatible endpoints have q = 1/4 and q = 3/4. Delivering more frequently on one class and less frequently on the other changes what silence means while leaving the observed counts fixed.

## Retention and regret

For a missing case, let h be the cost to maintain now, M the net warm saving at the returning branch and B its cold rebuild cost. Assume 0 < h < M ≤ B. An ended request costs nothing when discarded. Waiting has expected work qB and maintaining has expected work h + q(B−M). If q were known, maintain when qM > h.

Write l and u for the identified endpoints. If lM < h < uM, a fixed random maintain decision with probability r has worst expected regret max(r(h−lM), (1−r)(uM−h)). Equalize the two terms to minimize the maximum. The resulting r is (uM−h)/(M(u−l)); the worst regret is (h−lM)(uM−h)/(M(u−l)). Each comparator has the same observed data. The reference for regret is the best uninspected action if the actual q were known. Allowing random decisions does not supply new observations.

At h = 4, M = 11 and B = 15 in the example, the known-q threshold is 4/11. The regret-minimizing policy maintains with probability 17/22. Its worst expected regret is 85/88 work units per missing case. The two deterministic policies remain controls.

## Three fee ceilings

Suppose a separate action resolves the pending outcome before upkeep and costs a fixed known amount. With no fee, maintaining only when a query returns saves known-world work V(q) = min(q(M−h), h(1−q)) relative to the best uninspected policy in that world. At equality with a fee ceiling the two objective values tie.

1. **Uniform per-world improvement.** The fee must be below the minimum of V across the interval. Concavity puts that minimum at an endpoint, giving min(l(M−h), h(1−u)).
2. **Lowest worst total work.** All three absolute cost functions are nondecreasing in q when B ≥ M. The worst endpoint is u. The fee must be below V(u).
3. **Highest worst savings relative to cold.** The available savings before paying a fee are nondecreasing in q, and the worst endpoint is l. The fee must be below V(l).

The three ceilings in this example are 1, 1 and 7/4. At fee 3/2, resolving helps the third objective. It reduces expected work at q = 1/4 from 15/4 to 7/2, and raises expected work at q = 3/4 from 7 to 15/2.

## Finite audit control

If an eligible audit reveals k exact labels from n missing cases and y audited labels are returning, the finite cohort contains between y and y+n−k returning cases without an additional assumption about the unexamined labels. Every integer count in that interval can be realized by the remaining records. A targeted exact audit can settle an upkeep decision once this interval stays on one side of the cost threshold. A cohort close to the threshold can require examining the entire missing set. This finite-cohort guarantee does not infer the next cohort's rate.

This is a model of exact, controlled computation. A real inspection may fail to resolve status or cost more than its visible query, and permission is checked separately. The exact replay uses rational arithmetic on 576 scope and price cases and 219 finite audit profiles. The mathematical result does not assert runtime savings or externally verified delivery behavior.

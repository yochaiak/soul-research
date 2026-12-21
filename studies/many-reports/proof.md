# Several reports for one reusable computation

Cycle 90 established that two requests can share one cold rebuild. Unpaired demand rates then fail to identify the chance that either task will need the result. This study derives a closed-form ordinary policy for any finite number of independent demand bits and shows that measuring every pair can still miss both the shared demand and the best testing order. [Cycle 90 model](../paired-reports/proof.md)

## One proof, several authorized continuations

One already verified subtotal can serve n eligible pending tasks that bind the same exact source, authorized scope, revision and proof obligations. A cold calculation costs M if any task needs the result. Once it runs, the ordinary cold path reuses that result for all compatible requests. Maintaining the proof now costs h with 0<h<M. The positive result of an optional status test resolves the relevant demand bit. It does not decide whether a currently unapproved read is authorized. A paid test of bit i costs cᵢ including lookup, verification and all attributed work, even if negative. All tests in the model are exact and arrive before the maintenance decision. The demand law does not change when a test is run.

Costs below use work units after subtracting common mandatory operations. The independent result assumes an unconstrained inspection budget. Different scope, feasibility constraints, stale reports, late observations or outcome-dependent fees change the decision.

## The complete ordinary policy under independence

Suppose status bits are independent with known probabilities 0<pᵢ<1. Let A=M−h be the benefit if a tested positive triggers maintenance. After seeing any positive, maintain without testing further because the union is known. Along the all-negative path an ordinary rule specifies a list of distinct tests, then either maintains or abandons. If it maintains at the end, it has selected maintenance on every branch and would have done as well or better by maintaining without buying tests. Thus an improving policy tests an ordered subset, maintains on its first positive and otherwise abandons.

For a selected subset, the probability of finding a positive and the associated benefit do not depend on order. The expected fee does. Swapping two adjacent tests i,j changes the expected fee by the probability that their prefix was all negative times

    cᵢ + (1−pᵢ)cⱼ − cⱼ − (1−pⱼ)cᵢ = pⱼcᵢ − pᵢcⱼ.

Sort by increasing ratio rᵢ=cᵢ/pᵢ. A test with rᵢ≥A cannot improve the tested policy once it is in the trailing part of the list. Conversely, every test with rᵢ<A can be included. To see this, insert a currently omitted such test i before the first test with ratio at least rᵢ. Let s be the probability that the following suffix would find no positive, and V its current expected gain conditional on reaching it. Every suffix success has a per-probability net value A−rⱼ ≤ A−rᵢ, so V≤(A−rᵢ)(1−s). The increment from inserting i is pᵢ(A−V)−cᵢ ≥ pᵢ(A−rᵢ)s > 0. This includes the case of an empty suffix. Random choice cannot beat the best deterministic plan under a known law because its expected cost is a mixture.

So compare three ordinary policies. Abandon immediately for zero incremental savings, maintain immediately for M P(any demand)−h, or test every rᵢ<A in ascending ratio and keep on the first positive. In that tested policy the exact net savings against cold are

    sum over chosen i of [ (M−h)pᵢ − cᵢ ] × P(all earlier chosen tests negative).

There is no need to search every sequence under these assumptions. Sorting has O(n log n) comparisons and the probability and work ledger then has O(n) arithmetic terms. A model may discover a meaningful advantage only by improving what is observed, the costs or the verified structure, relative to this same-information ordinary comparator.

**Four-task example.** Rates are (1/4,1/3,1/5,1/10), fees are (1/2,3/2,1/4,1/2), and (M,h)=(10,6). The selected order is task 3 then task 1. Net savings are 19/20 and expected cost is 109/20, versus 32/5 for cold and 6 for blind maintenance. Tasks 2 and 4 are skipped even when the first two tests show no demand. Exact replay enumerates every ordered subset and both stopping decisions across 768 cost/rate cases.

## Pairwise data can leave the whole decision unidentified

For three bits let pᵢ be the single positive probabilities and pᵢⱼ the paired positive probabilities, and let t be the triple positive probability. All eight cells follow from those summaries and the triple intersection. Nonnegativity gives the exact interval

    max(0, p₁₂+p₁₃−p₁, p₁₂+p₂₃−p₂, p₁₃+p₂₃−p₃) ≤ t
    t ≤ min(p₁₂,p₁₃,p₂₃, 1−p₁−p₂−p₃+p₁₂+p₁₃+p₂₃).

Every value in this interval constructs a nonnegative joint table with the reported single and pair marginals. The union probability is Σpᵢ−Σpᵢⱼ+t. If the first two tests are both negative, the probability of a positive third is (p₃−p₁₃−p₂₃+t)/(1−p₁−p₂+p₁₂) when that denominator is nonzero. An identical uncertainty remains for exact finite cohort counts, with the integer points of the interval.

Uniform even and odd parity on three bits yield the same individual and pair probabilities 1/2 and 1/4. Their union probabilities are 3/4 and 1. For M=8 and h=7 the proper blind decision switches from abandon to maintain. After two tested zeros, the last bit is guaranteed to be zero in one world and positive in the other. Buying a third lookup without evidence distinguishing the two worlds faces a different conditional decision even though the observed two-zero prefix has the same probability in both. Calibration that links all relevant statuses to the same committed opportunity, or a verified aggregate OR over that cohort, resolves this modeled ambiguity. More samples of only the same pairs cannot.

More generally, when two n-bit laws match every (n−1)-coordinate marginal, let δ(x) be their pointwise mass difference. Each collapsed marginal forces δ(x^i)=−δ(x) for every coordinate flip, so δ(x)=δ(0)(−1)^popcount(x). The positive mass of the difference is 2^(n−1)|δ(0)| and is at most one. Thus their union probabilities can differ by at most 2^(1−n), and the parity pair achieves this bound. Under a validated set of all these proper marginals, the largest possible change to blind maintenance's expected gross benefit is M·2^(1−n). This bound does not shrink the conditional difference after n−1 zeros, and for n>3 it does not apply to ordinary pairwise summaries alone.

## Dependence breaks conditional greedy ordering

With dependence, the exact ordinary policy can condition on which tests have already been negative. It compares dropping, holding with the current conditional union probability, and testing each remaining bit with its conditional probability and the optimal continuation. Re-sorting only by the next test's conditional benefit-to-fee ratio need not implement that dynamic program.

For an exact OR certificate, consider the positive probabilities (1,6,7,1,1,8,7,1)/32 for states in binary order 000 through 111, with each status test costing one unit. Greedy starts with task 1 because its marginal 17/32 exceeds 1/2 for both others. On a negative it tries task 2 because 8/15 exceeds task 3's 7/15. Its expected fees are 1+(15+7)/32=27/16. The optimal order starts with task 2, then task 3, then task 1 only if both were negative. Its expected fees are 1+(16+2)/32=25/16. Every bit pattern has positive mass so no unqueried demand is ruled out on that path. For any fixed negative prefix, a two-test exchange still uses the conditional rates at that prefix, since both orders reach the same later state on two negatives. That local comparison does not justify the first greedy choice, because exchanging the first test with later alternatives can change which negative prefix reaches them.

## Verify the result

The standard-library replay enumerates every optional plan across 768 independent cases. It compares the exact feasible completions of 2,957 capacity profiles with the three-way bounds, checks the parity witnesses from three through eight tasks, and independently enumerates all six orders in the dependent fixture. Work is measured in the stated synthetic model. To bring the policy into an application, first demonstrate compatible proof scope and authorized reuse, test independence of the evidence and measure all inspection and verification costs.

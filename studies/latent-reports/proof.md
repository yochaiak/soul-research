# Exact upkeep decisions with a shared latent cause

Cycle 91 solved the order of optional truthful status tests when tasks have independent demand, and showed that arbitrary dependence can hide the optimum even when all pairs are measured. Here a structured dependence model admits a smaller exact policy. The gain comes from exploiting a verified shared-cause model and exchangeable status types. Ordinary dynamic programming implements the policy. [Cycle 91 comparison](../many-reports/proof.md)

## Model and scope

An existing verified proof can serve several already-authorized tasks on the same scope and revision. A single cold rebuild at work M can answer every eventual compatible task. At the relevant source commit, preserving the existing proof costs h with 0<h<M. If none asks for the result, a cold policy does no work for this opportunity. Set A=M−h, the gross gain when keeping avoids a cold rebuild. Each paid inspection reveals its modeled demand bit exactly before the maintenance decision, and costs the same known fee on either outcome. The common demand cause does not change when the policy inspects a task. This is a proposed criterion for calibrated, authorized status evidence. A queue flag alone cannot establish future eligibility or replace current proof or grant checks.

Let a shared latent cause Z have K possible values with prior π_z. The worksheet demonstrates K=2. Conditioned on Z, all demand bits are independent. Tasks have T types. Within type t, their conditional positive probabilities p_tz are identical, while their inspection prices can differ. Each type has n_t tasks. Prices within each type are known and sorted. There is no separate binding optional-work budget in the modeled optimum.

A positive test settles the union and makes maintenance optimal. Until then the policy sees only negative results. The only possible action sequences are therefore blind hold, blind drop, or an ordered search ending in drop if every selected test is negative. A search ending in hold always holds, even on a positive branch, and does no better than blind hold because its fees are nonnegative.

## Grouped count state and exact policy

Within a type an optimal planned negative-path sequence can inspect the least expensive members first. Replacing an expensive selected item with a cheaper unselected one of the same type keeps the distribution of every possible result the same and weakly reduces fees. If two selected same-type items appear out of ascending fee order, swap them. The joint result law and action stay unchanged. The fee reduction equals the difference of their fees times the difference in probabilities of reaching the two positions, a nonnegative quantity. This argument requires that task names do not change the utility or legal scope of a positive report.

Let c_t count prior negative tests of type t. The joint mass of reaching the count vector along its all-negative path is

    s(c) = Σ_z π_z ∏_t (1−p_tz)^c_t.

The conditional cause weights are π_z ∏_t (1−p_tz)^c_t / s(c) where s(c)>0. They depend only on counts. At the same count vector, every selected task of a type has the same verification scope and the next available fee is the same. For test type t, the unconditional mass of a first positive on this branch is s(c)−s(c+e_t).

Let F(c) be the gross avoided cold work minus future inspection and upkeep work for a search that will abandon on all subsequent negatives, weighted on the original opportunity scale. With fee f_t(c) for the next test of type t, backward induction gives

    F(c) = max(0, max feasible t {
      A[s(c)−s(c+e_t)] − f_t(c)s(c) + F(c+e_t)
    }).

The terminal value is zero. The complete policy compares F(0), blind hold savings M[1−s(n)]−h, and zero from blind drop. There are at most ∏_t(n_t+1) count states rather than 2^(Σn_t) individual negative subsets. With finite K and fixed T, the direct method takes O(KT∏(n_t+1)) arithmetic operations after sorting prices, with one continuation value per count state. For two types of three tasks the state bounds are 16 versus 64. For two types of twenty tasks it is 441 count states, without evaluating the exponentially large individual table. These bounds count states and arithmetic operations.

## An exact pruning condition and its failure

If Z is binary and all types satisfy p_t1≥p_t0, a candidate whose immediate gain A·P(W_i=1 | prefix)−fee is nonpositive is safe to skip. For a proof, consider an optimal search that would test i next. Its fixed negative-branch continuation has nonnegative value conditional on i being negative, since abandoning is available. For this fixed continuation, the expected value given Z=1 is at least its value given Z=0. Coordinatewise coupling of binary demand with the same uniform random draws makes a positive arrive at least as early when Z=1, with fees no larger and a success benefit no smaller. The posterior on Z=1 after observing i positive is at least the posterior after observing i negative. Conditional independence therefore gives the continuation nonnegative value even on the i-positive branch if it were tried there. The extra gain of testing i versus skipping it and running that same continuation immediately equals the immediate gain of i minus the positive-branch probability times that continuation value on the i-positive branch. It is nonpositive. Thus there is an optimum without that candidate. This is a sufficient dominance criterion. It does not imply that the best current fee-to-success ratio should be tested first.

Opposite loading invalidates the pruning rule. Take two equally likely causes and two tests with conditional positive probabilities (4/5,1/20) and (1/20,4/5), inspection fees 9/4 each, and M=25,h=20. The uninspected union probability is 81/100. Blind hold saves 1/4 relative to cold. Each single inspection ending in drop on a negative has standalone net savings −1/8. Testing both in sequence and stopping on the first positive saves 81/160 because a first negative makes the other task promising. Pruning all standalone-negative candidates discards that improvement. This resembles a search for complementary evidence, even though each label is exact.

## Six-task witness and exact ordinary comparison

Use equal latent priors. Three A tasks have conditional positive probabilities (1/20,9/10). Three B tasks have (1/5,4/5). Each type has prices (1/2,3/4,1). With M=12,h=7 the exact policy chooses B then B then B along its all-negative search, keeping on the first positive. Its net gain is 497/200 against cold. Its expected absolute cost is 860137/125000.

A greedy rule that recomputes conditional fee per positive probability starts with B. After that negative the high-cause posterior is 1/5 and the next positive probabilities are 11/50 for A and 8/25 for B. A's ratio 25/11 is smaller than B's 75/32, so greedy chooses A. The resulting negative route is B,A,B,B. Its gain is 4867/2000, which is 103/2000 less than the optimum. The exact grouped policy includes the value and price of later alternatives, even when all loads move in the same direction.

The reference solver gives every job its own state identity. It constructs the complete joint outcome law and minimizes actual absolute cost across all individually addressable negative subsets. It does not use the count state, typed fee ordering or pruning. Python verifies parity with that solver across 216 latent-model cases and verifies the monotone pruning result in 96 aligned-load cases. It separately reproduces both witnesses. This tests the decision mathematics, not a SOUL capability beyond the equally informed ordinary solver.

## Verify the result

The standalone replay compares the grouped dynamic program and its pruning condition with an unrestricted conventional individual-state solver. It includes 216 latent-model cases, 96 aligned-load cases and both worked examples. The browser implements the exact count-state recurrence on the six-task example. In an application, first verify the common cause and type assumptions, authorized scope and actual inspection costs.

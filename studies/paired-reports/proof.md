# Paired queue evidence for one reusable computation

Cycle 89 showed that selectively delivered reports can hide the true value of a pending query. A different obstruction persists when both individual demand rates are verified and there are no missing labels. The joint demand for one reusable result depends on whether the requests recur together or substitute for each other. Unpaired marginal audits can miss that distinction. [Cycle 89 bounds](../missing-reports/proof.md)

## Exact scenario and what unpaired audits can establish

Consider a single currently verified subtotal that can serve either of two already-authorized tasks. Both tasks bind the same computation, exact source revision, proof scope and sufficient statistics. Either task may lead to an eligible query before the next relevant revision. After the first cold rebuild, the second query on that same scope and revision can reuse it under the same validation rules. The cold baseline already gets this reuse. Thus the warm proof avoids one rebuild of cost M when either query arrives. It does not save twice when both arrive. Maintenance before knowing whether demand arrives costs h with 0<h<M. Mandatory authorization, publication and shared costs are equal and excluded. The outcome process does not change when the application buys evidence.

Let the eligible-demand bits be W₁ and W₂. Let p₁ and p₂ be the verified marginal probabilities and θ=P(W₁=W₂=1). The joint masses for neither, second only, first only and both are

    (1 − p₁ − p₂ + θ, p₂ − θ, p₁ − θ, θ).

Nonnegative masses permit precisely max(0,p₁+p₂−1) ≤ θ ≤ min(p₁,p₂). The same construction gives sharp integer bounds when audit data are exact cohort counts. With n cases and positive counts n₁,n₂, the number of matched positives can be any integer from max(0,n₁+n₂−n) to min(n₁,n₂). Anonymous or unpaired samples observed even indefinitely cannot identify the intersection in this model. If paired exact audits disclose the four joint counts on an authorized subcohort, subtract those cases and apply the same bounds to the residual table. With whole-cohort paired truth, one aggregate union count suffices to recover θ from the two marginals. Task or user identities are unnecessary to publish that count, though the underlying pairing and collection require authorized evidence.

Set p₁=p₂=1/2. One world has both tasks demand the result together or neither demand it. Another world has exactly one demand on every opportunity. Both give identical marginal counts. The union demand π=p₁+p₂−θ is respectively 1/2 and 1. At M=8 and h=6, blind upkeep costs 6 while cold rebuilding costs 4 in the first world and 8 in the second. The correct blind decision reverses without any change in either observed rate.

## What a paired lookup buys at a single authorized decision

Separate retrospective calibration from status lookups before one current upkeep decision. The following uses ideal truthful lookups that resolve a modeled demand bit before the commit. Actual queue metadata need independent verification before it can support that assumption. A pending callback alone does not prove future eligibility.

If the current joint law is calibrated, the best uninspected net savings relative to cold is max(0,Mπ−h). Pay cᵢ to reveal Wᵢ. If it is positive, maintain. If it is negative, only the other bit can make upkeep useful. For pᵢ<1 its probability is q=(pⱼ−θ)/(1−pᵢ). Three ordinary options remain. Discard for zero savings, maintain for expected savings Mq−h, or pay cⱼ and maintain exactly when the second bit is positive for expected savings q(M−h)−cⱼ. If pᵢ=1, there is no negative branch. This conditional decision gives total expected savings

    Sᵢ = −cᵢ + pᵢ(M−h) + max [
        0,
        M(pⱼ−θ) − h(1−pᵢ),
        (M−h)(pⱼ−θ) − cⱼ(1−pᵢ)
    ].

The additional exact second bit is worth at most min(q(M−h),h(1−q)) at that decision. Dependence determines q, even with unchanged pⱼ. In the example, after a negative first lookup q is zero in the together world and one in the exclusive world. A second lookup has zero informational value at both extremes. It can be valuable under an interior coupling.

An authorized lookup that directly resolves whether either task can use the proof supplies all information required by this decision. It can avoid exposing individual statuses. If its all-in fee is c∨, its savings are π(M−h)−c∨. It wins strictly only when its fee is below

    π(M−h) − max(0, Mπ−h, S₁, S₂).

One mechanism for a real saving would be shared eligibility verification in an already-authorized aggregate lookup. Sending two lookups together does not automatically reduce their work. Fees must include acquisition, identity and scope checks, verification, resource use and any waiting that is counted in the objective. The ordinary comparison includes short-circuiting after a known positive and retaining the ordinary cold fallback.

For independent demand in the running example, θ=1/4 and π=3/4. Each individual lookup costs 1/2. After a negative first result, q=1/2 and the second lookup is worth a gross 1 after comparing with the best stop action. The optimal sequential policy pays expected fees 3/4 and keeps exactly on the union. A joint lookup costing 13/20 keeps the same episodes and costs 1/10 less. Expected total work is 6 for the best blind action, 11/2 for the best single lookup, 21/4 for the optimal sequential lookup, and 103/20 for the joint lookup. If the reports are perfectly coupled instead, the first lookup already resolves the union and the same joint fee loses.

## Robust choices when the coupling was never calibrated

For a fixed scope, every deterministic evidence and action plan in this model has an expected payoff affine in θ. Branch-dependent work is fixed for each of the four joint labels. The optimum that knows θ is the maximum of those affine payoffs. Regret against that optimum is convex in θ for any fixed or randomized plan, so its maximum over the identified interval occurs at an endpoint. A conventional learner can therefore enumerate the two blind actions, two orders of lookup with each available action after a negative result, and the joint lookup, then optimize a mixture against two endpoint regrets. Maintaining after a known positive always dominates discarding because M>h. No unmodeled label-dependent behavior is needed for that enumeration.

With the previous fees and no paired calibration, θ is anywhere in [0,1/2]. At θ=0 the known-law optimum is blind upkeep with savings 2. At θ=1/2 the optimum is one lookup with savings 1/2. In that endpoint order, the joint lookup has regret (13/20,3/20), and blind upkeep has regret (0,5/2). Mixing joint lookup with probability 5/6 and blind upkeep with probability 1/6 equalizes the two endpoint regrets at 13/24. A weighted lower bound certifies optimality. With endpoint weights 47/60 and 13/60, every deterministic plan has weighted regret at least 13/24. The two mixed plans attain the lower bound. Exact endpoint policy enumeration appears in the replay.

That is a regret result with value-aware comparisons within each true world. The ordinary minimax absolute-work policy in this example instead keeps blindly. Its cost is 6 for every θ, and even the calibrated optimum at the certain-demand endpoint costs 6. The one that is preferable depends on the actual objective. No randomized regret rule creates source permissions or permits changing any correct result.

## Verification conditions

A shared decision needs the same authorized result, source revision and proof scope. The lookup acquires modeled information and does not confer a grant. The actual fees must include authorization, verification, execution and any counted waiting. A production comparison needs these measured fees and prospective calibration of the joint demand between equivalent requests.

The standard-library replay enumerates the actual per-outcome fees and decisions of every nondominated sequential or joint plan across 1,800 calibrated models. It also checks all pairings for 203 finite marginal-count profiles through seven cases.

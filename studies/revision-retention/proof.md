# A minimax rule for retaining proofs across verified revisions

The economic question arises when a later version no longer matches the old identity. Cycle 84 derived a way to repair a classical transport bound from a complete, independently established change set. This study asks when to pay for storing the old proof and attempting such repair over several requests.

## Scope and cost model

Every request in the finite horizon still has a current authorized source and admits a cold computation yielding a fresh verified receipt. Costs are fixed before the current compatibility class is revealed. After solving one request the decision is whether to store its exact receipt for the next request and try to use it there. A cold rebuild does not inspect the predecessor's compatibility class. Every successful computation leaves the same canonical type of current proof. If policies can select different receipts or leave proofs with different future utility, the state must include those distinctions.

A retained candidate passes the compatibility check only when the current grant permits it and independently checked evidence covers the current source, every changed quantity relevant to the claim, feasibility and the arithmetic needed for the decision. A same-version hit can use an exact matched identity and scope. A changed version needs an authenticated complete revision receipt, checked quantities and exact proof repair. Unknown compatibility, missing coverage and inconclusive repair use the authorized cold computation. A revoked grant withholds the result, since a cold query would also be unauthorized. The economic fixture uses only eligible requests.

For one step let C be the full cold cost, s the predecessor's storage cost, k the lookup and admission cost, and r the all-in remainder for a certified local reuse or revision. Put f=s+k and g=C−f−r. Relative to cold, trying saves g in a certified successful case and costs f on a rejected lookup followed by cold. In a real ledger f must include all work lost on an incompatible or inconclusive attempt, including revalidation performed before rejection. The fixture detects rejection cheaply and accounts for successful revision evidence separately. If a fixed-version hit has a smaller remainder than a verified sparse revision but both leave the same future state and share the same allowance, use the worst eligible remainder for minimax planning.

A verified contract bounds incompatible or inconclusive steps by b over n eligible requests. This could come from an independently inspected staged itinerary with a known cap on unsupported transitions. It constitutes additional input. A series of previously successful lookups or the shorter tag memory of a passive material supplies no such future bound. The cap only budgets attempts. Each successful reuse still requires a current proof. A detected failure of the contract restores cold planning without allowing an unverified result.

## Exact causal policy

Let V(t,b) be the smallest worst-case excess work over cold rebuilding for the remaining requests. A cold choice has zero excess on this step and leaves b unchanged in the conservative state. An unobserved class cannot reduce the upper bound. Allowances above the number of remaining steps are equivalent to that number. Set V(end,b)=0.

    cold(t,b) = V(t+1,b)
    try(t,0) = -g_t + V(t+1,0)
    try(t,b) = max(-g_t + V(t+1,b), f_t + V(t+1,b-1))  for b > 0
    V(t,b) = min(cold(t,b), try(t,b))

Store and try only when it improves the worst-case value. On a verified hit, retain the current exact proof. On a compatible edit, locally revise it and retain the checked current proof. On failure, discard the inapplicable receipt and reacquire the current proof. The latter incurs cold computation plus the already incurred attempt cost. A cold action also produces a fresh current proof and leaves open the later choice to store it.

The recurrence is exact for deterministic causal policies. An adaptive adversary can choose a remaining class after seeing the probe decision. For a fixed deterministic policy the resulting worst path can also be selected in advance. Randomization cannot lower this value when the adversary observes the realized action. A randomized policy against an oblivious adversary with a finite budget is a separate information pattern.

With uniform f≥0, g>0 and 0≤b≤n, the exact form is

    V(n,b) = min(0, b f − (n−b)g).

For 0<b<n, put D=b f−(n−b)g. Induction makes the cold value min(0,D+g), the compatible branch min(−g,D), and the rejected branch min(f,D). The maximum of the two probe branches is min(f,D), so the cheaper action costs min(0,D). With b=0 every try saves g. With b=n the all-incompatible path makes any positively charged try worse than cold. Trying every step when D<0 and never trying when D≥0 reaches the uniform minimax value. Observed outcomes can still change the realized cost.

Without a justified cap, all steps may be incompatible. A causal policy paying for a try on that path incurs a positive excess, and later tries on the same path also reject. A randomized policy with positive probability of trying has greater expected cost on the same fixed all-incompatible path. Cold attains the minimax value. There is also a separate correctness obstruction to skipping scope verification. In Cycle 84's 2×2 cap example the off-diagonal cap increases from 2/5 to 1. The exact lower payoff falls from +1 to −2 with unchanged margins and support.

## A three-revision fixture with varying costs

The first certificate costs 15 units to every policy. Each later cold rebuild costs 15, decomposed as 7 to acquire the complete source evidence, 5 to solve and build the fresh proof and 3 for independent result and feasibility verification. In the first two revisions local completion uses 3 for checked delta acquisition, 5 for proof repair and 3 for independent verification. In the third it uses one for delta acquisition instead of three. Storage and lookup each cost one for every actual try. This gives successful costs 13, 13 and 11, so gains are 2, 2 and 4. Cheap rejection and cold cost 17.

Assume an independently bounded maximum of one incompatible step. Try the first two revisions. If one fails, try the third because the verified allowance is exhausted. If both succeed, rebuild cold at the third because one incompatibility remains possible.

| Policy | All compatible | Incompatible 1 | Incompatible 2 | Incompatible 3 | Worst cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cold rebuild every time | 60 | 60 | 60 | 60 | 60 |
| Best fixed set of tries, all three | 52 | 56 | 56 | 58 | 58 |
| Optimal causal retention | 56 | 56 | 56 | 56 | 56 |
| Equally informed conventional memoizer | 56 | 56 | 56 | 56 | 56 |

Any strict fixed subset has worst cost at least 60. The causal policy improves worst-case cost here and sacrifices the 52-unit all-compatible path. With no drift cap, the all-incompatible control costs 66 if it tries all three. Cold every time then attains the minimax cost 60. All values are declared work units.

The conditional savings depend on cheaper checked revision and a genuine restriction on what may fail. An ordinary exact memoizer can implement the same recurrence. A warm solver may supply a cheaper fallback in an application. Use that measured cost if its outputs and admission checks are equivalent. An application test would need native provenance for complete sparse changes and current grants, fixed budgets, and equivalent feasibility checks. Measure manifest acquisition, storage, discarded repairs and repeat verification, as well as work avoided on actual subsequent tasks. This fixture establishes a modeled decision rule.

## Replay

The script checks 1,350 uniform cost panels and compares the varying-cost recurrence with exhaustive deterministic policy trees across 256 panels. It enumerates every admitted path and every fixed probe subset in the concrete fixture, then verifies the all-incompatible and hidden cap edit controls.

    python3 -IBS replay.py | diff -u check.txt -
    shasum -a 256 -c record-85.1.sha256  # at the site root

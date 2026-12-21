# Auditing changed margins and caps in a transport receipt

The Cycle 84 support study assumes the old margins and constraints used in the proof remain valid. This audit permits recorded changes to the margins and box bounds. Two exact witnesses show why unchanged labels or support topology alone provide insufficient evidence for a decision.

## Repair of the fixed witness

Let a feasible transport table x have row margins a, column margins b, and box bounds l_e ≤ x_e ≤ u_e. Payoff is Σ c_e x_e − f. Retain row and column potentials p and q, reduced costs r_ij = c_ij − p_i − q_j, and the verified lower bound

    L = p·a + q·b − f + Σ_e [max(r_e,0) l_e + min(r_e,0) u_e].

The additive identity for the payoff proves this bound for every feasible table. If the same objective coefficients and potentials are used on the changed problem, the exact correction to the **bound** is

    ΔL = p·Δa + q·Δb − Δf
       + Σ_edited [max(r_e,0) Δl_e + min(r_e,0) Δu_e].

One can represent a newly enabled or removed cell by treating its earlier or later box as [0,0]. Each edit still needs to belong to the authenticated change set. Otherwise the retained terms may no longer apply. Tightening an interval cannot lower this fixed witness because it raises or preserves the corresponding minimum. Widening a box may lower the witness, including when both old and new caps are positive. Verified endpoint bounds on Δa, Δb, Δl and Δu give a conservative correction by minimizing every signed term over its interval. A correlation or balance constraint can make the independent interval correction conservative. A point estimate of a changed quantity supplies no bound without an appropriate check.

This correction computes the value of the retained dual expression on a revised instance. It can leave the true optimum unresolved. It also relies on the existence of a feasible table. A positive bound over an empty set gives no operating decision. A separately trusted feasible witness, verified physical observations that supply feasibility, or an ordinary feasibility check is required. Equality of global row and column totals alone does not prove feasibility under caps.

## Cap widening with the same support

Take a 2×2 table with each margin 2, and pay +2 on the top cell of the first column and −3 on its bottom cell, with a fee of 1. The other two rewards are zero. Let the top cell of the second column have cap 2/5; all others have cap 2. With x equal to the top-right mass, the payoff is 3−5x. Its exact minimum is +1. The retained potentials p=(5,0) and q=(−3,0) make the reduced cost of that cap −5. Increasing its cap from 2/5 to 1 gives exact payoff minimum −2 without changing either margin or the set of eligible cells.

Now tighten the bottom cell of the first column to cap 1/4, while leaving top-right cap 1. The old repaired witness gives −2. The exact minimum is +7/4 because the two off-diagonal masses agree. Ordinary potentials p=(0,0), q=(2,0) certify +7/4. This is a concrete case where updating the retained optimum, or directly using the new balance condition, can rescue an inconclusive fixed-receipt attempt. It is also possible to get a vacuous positive bound. With column margins (1,3) and top-right cap 1/4, the top row cannot deliver its required mass 2. The unmodified dual formula still returns +19/4.

## Acyclic additions can matter under margin changes

The original Cycle 84 circulation statement uses balance in each old component. Let d_k be the changed row total minus changed column total of old component k. Any eligible cross-component flow must now satisfy outgoing minus incoming flow = d_k. This includes old zero-cap cells opened by the revision. If a gauge g_k is added to row potentials and subtracted from column potentials on that component, the margin correction gains Σ g_k d_k. Reduced cost on a new edge i→j changes by g_j−g_i. These contributions cancel when evaluated on the same flow. With an independently verified total new-edge mass bound T, one may combine the corrected old-edge terms with Σ g_k d_k−λT when all gauged new-edge costs are at least −λ. Exact zero imbalances recover the circulation case.

For a concrete revision, use two 2×2 blocks, each with margins 2, top-right mass fixed at zero and the same first-column rewards as above. Use a single fee of 6 so the old payoff is +2. Add one possible edge from the good row of A to the second column of B. Decrease the first column margin of A by t and increase the second column margin of B by t, leaving row margins fixed. The only cross-component edge must carry t. The directed graph is acyclic and yet the exact payoff is 2−2t for 0≤t≤2. At t=2 the new payoff is −2.

The original local potentials give a margin correction +3t and new-edge reduced cost −5. Using offsets g_A=0 and g_B=5 instead makes that edge's reduced cost zero. The imbalance correction then supplies −5t, leaving the same payoff. Omitting it would incorrectly certify +8 at t=2. A revision can therefore change what material crosses a component boundary without creating a cycle of new paths.

## Verification, acquisition and ordinary warm starts

The exact replay enumerates tables after clearing denominators. Extreme feasible transport tables for integer margins and bounds admit integral entries. If the cells strictly between their bounds contained a cycle, an alternating perturbation would split the table into two feasible tables. On the remaining forest, simple leaf elimination determines integer values from integer remaining margins. Thus integral enumeration checks the continuous optimum of every nonempty panel used here, as well as feasibility. The replay compares 540 combined cap, RHS and fee revisions against direct fixed-potential evaluation. It enumerates 381 feasible panels, with 336 tight fixed witnesses and the other bounds safe. It also verifies nine exact one-way margin revisions, including the falsifier at t=2.

The receipt reduces arithmetic to a few products and additions after the changed quantities are independently established. For a one-cap revision, a declared illustrative ledger has one check for the retained scope, one for a complete change manifest, one for the changed cap value and one to update the bound. The four modeled work units exclude initial certificate construction, feasibility evidence, storage, margin or cap acquisition outside that manifest and any fallback. A full fresh read of four cell records and four margin records would carry eight record checks under the same unit convention, before solving. That is a contract-level illustration. For a larger workload, computing a revised margin can require a full source scan, or it may arrive from an exact maintained counter with a verified source/grant and atomic delta. Verifying a cap such as a data-conditioned exposure limit may require a fresh independent query. These acquisition routes can dominate the few arithmetic operations of receipt repair.

The [Gurobi reoptimization guide](https://support.gurobi.com/hc/en-us/articles/19809472289169-Does-Gurobi-use-warmstarts-after-changing-a-previously-optimized-model) documents ordinary dual-simplex warm starts for changed right-hand sides and variable bounds. The previous optimal basis can retain dual feasibility while the associated solution loses primal feasibility. [HiGHS' C API](https://ergo-code.github.io/HiGHS/dev/interfaces/c_api/) documents supplying a basis through setBasis. Here an ordinary repair can also reuse the very same potentials and arithmetic. When the request only asks for a positive decision and feasibility is independently supported, demanding a fresh optimal solution from the comparator answers a stronger question. When the caller requires an optimizer, an exact value or a jointly feasible allocation and the retained lower certificate does not establish it, a conventional warm solver or an exact updated primal-and-dual witness is the relevant comparator. Neither solver was timed for this audit.

For an application, a retained receipt would need current source identity and grants, independently verified changes and feasibility, and a native measurement of the cost of obtaining the evidence. The panels here certify the mathematical correction for the fixed witness.

    python3 -IBS scope-replay.py | diff -u scope-check.txt -
    shasum -a 256 -c record-84.1.sha256  # at the site root

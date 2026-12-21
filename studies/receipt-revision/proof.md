# Carrying a verified payoff bound through new paths

The Cycle 83 counterexample kept the measured cells and margins fixed while adding possible paths. This cycle asks which verified facts about the new paths are sufficient to carry a previous decision. A transport dual receipt gives a local update under a qualified support change. The new paths can share an edge, so separately charging each edge for its worst effect can discard a decision that remains provable.

## Carry the dual receipt

Let a table have fixed row margins a, column margins b, cell bounds l ≤ x ≤ u, a linear payoff c·x and action fee f. For any row and column potentials p and q, let r_ij = c_ij − p_i − q_j. A verified receipt can carry the bound

    L = p·a + q·b − f + Σ_old min(r_ij l_ij, r_ij u_ij).

The identity c·x = p·a + q·b + Σ r_ij x_ij proves the bound. It holds for every feasible table because each term contributed by an old cell is bounded separately. The receipt binds the old margins, caps, evidence, payoff coefficients and fee to this calculation. The revision check establishes that old constraints used in the receipt still apply, that the payoff and fee are unchanged, and that newly listed edges exhaust the change. For a candidate with new edges and the same margins, the same identity gives

    new net payoff ≥ L + Σ_new r_ij x_ij.

A separately verified aggregate upper bound T on total new-edge mass turns the receipt into a decision. If all eligible new reduced costs are at least −lambda, a strict positive certificate is L − lambda T > 0. A previous decision sign supplies insufficient evidence for this update. The retained numerical witness and an independently established sparse change are needed.

## Why balance changes the bound

Group old rows and columns by their old bipartite support components. In each component the old row and column margin totals balance, because an old feasible table exists. In the changed table, total new flow leaving the component from rows must equal total new flow entering its columns. The nonnegative flow on the directed graph of new edges therefore circulates. An edge inside an old component is represented as a self-loop.

Every nonnegative circulation decomposes into directed cycles. An acyclic new-edge graph forces all added flows to zero. For any weighted new graph, the smallest directed-cycle mean of reduced costs is a lower bound on the average reduced cost of a unit of added flow. The nonnegative loss coefficient lambda is the maximum of zero and the negative of that mean. One can verify a proposed coefficient locally. Add g_k to row potentials in old component k and subtract g_k from its column potentials. Old reduced costs and L stay fixed. A new edge from component i to j has new reduced cost r + g_j − g_i. A certificate checks this is at least −lambda on each new edge. Such offsets exist when every directed cycle has nonnegative weight after shifting each arc cost by lambda, by the ordinary difference-constraints construction. An isolated cap may further tighten the result. This certificate controls changes covered by the verified transport constraints. A margin change that unbalances an old component requires accounting for the imbalance rather than using the circulation bound.

## Exact interacting witness

Use three old 2×2 blocks A, B and C. Every row and column margin is 2. Eligible old cells have upper bound 2 except the good row's second cell in each block. Three reliable audits gave zero for those cells. The old feasible table is diagonal in each block. Acting earns +2 on the good row and −3 on the bad row of each first column. Other columns contribute zero. The fixed fee is 1. The old payoff is 11 in aggregate mass-weighted units. Row potentials (5,0) and column potentials (−3,0) in each block give a dual bound of exactly 11.

Add four edges AB, BA, BC and CA, each with cap 2. AB goes from A's good row to B's second column. BA goes from B's bad row to A's first column. BC goes from B's good row to C's second column. CA goes from C's bad row to A's first column. Their reduced costs in the old gauge are −5, 0, −5 and 0. The two available directed cycles share AB. Write x for the flow around AB–BA and y for AB–BC–CA. The four flows are (x+y,x,y,y), with x,y ≥ 0 and x+y ≤ 2. Total added mass is 2x+3y and net payoff is 11−5x−10y.

Offsets (0,5/3,10/3) on A,B,C give reduced costs (−10/3,−5/3,−10/3,−10/3). Thus the transport receipt certifies 11−(10/3)T. This is exact for every verified budget T in [0,6], since x=0, y=T/3 is feasible and attains it. At T=3 the corrected lower bound is +1. Charging all units the greatest ungauged loss, 5, gives −4 and leaves that decision uncertified. Without an independently verified budget, the feasible point y=2 gives −9 even though every old audit and margin still agrees. A one-way edit adding only AB and BC leaves the old table unchanged.

An extra observation that certifies y ≤ v can resolve a case where the shared bound alone is too weak. For fixed y the greatest adverse pair flow is min(2−y,(T−3y)/2). The corresponding payoff loss grows with y, so take y=min(2,v,T/3). At T=15/4 and v=1/2 the resulting lower bound is +3/8, whereas the shared bound is −3/2. At T=4 with the same cap the exact lower bound is −1/4. Even the more informative check then leaves a positive decision uncertified. A joint bound is useful only when its source and coverage are established independently. A model prediction can rank the next audit while proof remains with the audited bounds.

The exact replay independently enumerates all 15 feasible half-unit tables and checks 833 rational budget/cap pairs against an independent vertex calculation. Payoffs are in aggregate mass-weighted units. The table has timely mass 12 and supplies no offered-population denominator.

## Work and product boundary

For one illustrative ledger, full revalidation of the revised inputs inspects 16 cell records and 12 margin records. At one declared unit per record that costs 28 before solving. A receipt revision can instead spend one unit checking the retained scope, one verifying a complete change manifest, two per new edge for its supplied record and inequality, and one verifying the supplied total-flow bound. That costs 11 once the stored proof and observation source have been qualified. A cycle-specific audit adds its own acquisition and proof work when needed. If this extra audit or the total-flow observation must be reconstructed by scanning the old population, the modeled difference can vanish. Holding records, authenticating the changed version, producing the proof offsets and falling back after a failed lookup enter the overall lifetime comparison. The same directed-cycle certificate is an ordinary exact algorithm. The equally informed conventional incremental baseline can reuse it and reach the same 11 units under these assumptions.

The replay uses modeled work units and exact transport arithmetic. Applying the bound in an application requires authenticated evidence about the old inputs, the complete change set and current permission scope, with costs measured on the actual workload.

    python3 -IBS replay.py | diff -u check.txt -
    shasum -a 256 -c record-84.1.sha256  # at the site root

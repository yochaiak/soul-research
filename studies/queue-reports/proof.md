# The value of a report before upkeep

A controlled writer has a verified subtotal for a fixed source scope. At a commit it can keep the subtotal current by paying upkeep h, or discard it. Recomputing when an authorized query arrives remains available either way. The two routes must produce the same exact answer and check current source, revision and authorization. The queue report affects only the decision to spend speculative work.

## Backward induction

At an eligible query, define warm advantage as the cold cost that a maintained subtotal avoids. At termination without an eligible query, define it as zero. At a prior commit, let Z be the warm advantage at the next observed state, including optimal future upkeep choices. Maintaining today without inspecting yields E[Z] − h relative to discarding. Since discarding is available, the optimum is max(0, E[Z] − h).

An inspection can reveal a status label Y before the writer decides. Its gross value is

    E[max(0, E[Z | Y] − h)] − max(0, E[Z] − h).

Read the report only when its value covers the all-in fee. An equally informed conventional Bayesian policy can implement this rule. A label for a missing report belongs in the posterior. A separate optional-work budget can be made part of the state, deducting the report fee even when the report is missing and rejecting any unaffordable continuation.

## Upper bound on inspection price

Suppose 0 ≤ Z ≤ M. For h ≥ M, inspection cannot justify upkeep. For 0 < h < M and 0 ≤ x ≤ M, max(0, x − h) lies below the chord x(1 − h/M). Taking x to be the posterior mean and averaging gives

    gross value ≤ E[Z](1 − h/M) − max(0, E[Z] − h) ≤ h(1 − h/M).

The second inequality maximizes the two linear pieces at E[Z] = h. A perfectly revealing report on Z ∈ {0,M} with return probability h/M attains equality. When delivery independently erases the report with probability 1 − ρ, the gross value is multiplied by ρ. Correlated erasure changes the posterior and has no such general scaling.

## Concrete two-commit case

Paying the first upkeep costs 4. With probability 1/3, a later commit requires another 4 before an eligible query that can rebuild for 15. Otherwise the process terminates without the later commit or query. At the first commit a report costs 1 and correctly identifies the branch if delivered. The best fixed cutoff costs 5 and simply waits for a query. Maintaining through both commits when they happen costs 16/3.

If the report arrives in three quarters of both branches, check and maintain only when the report confirms a pending query. The expected cost is 1 + (3/4)(1/3)·8 + (1/4)(1/3)·15 = 17/4. Raising the fee to 2 puts the required inspection above the best fixed cutoff, at 21/4 instead of 5. A worst-path reserve of 8 cannot cover both updates and inspection. A reserve of 9 can.

If delivery is one quarter for a pending request and three quarters when it ended, the returned-request probability after silence is 3/5. Then keeping after silence is best, and at fee 1 the expected cost is 13/3. A policy that always equates silence with cancellation fails to exploit this observation.

In a different case a later update costing 11 precedes a guaranteed query whose rebuild costs 10. Upkeep now has no future warm value even at a first-write cost of 2. The report price and upkeep threshold both use the *next useful warm advantage*, after future decisions.

The replay enumerates realized costs under all possible decisions at both commits and checks the result against the backward-induction policy on 17,280 finite cases. All numbers are modeled work, and the needed report probabilities are assumptions in the controls. A production evaluation must measure the reports, grants, inspections and actual changes in elapsed work on equivalent exact answers.

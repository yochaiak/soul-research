# Exact subtotal upkeep with an unknown query horizon

## Exact checkpoint

For one fixed scope and integer money semantics, an authorized writer adds and removes the appropriate contributions to the row count, count with a payment, invoice sum and payment sum. Updating this record and the source rows in the same transaction telescopes all intermediate changes. A committed revision must bind the resulting record to the source and authorization. Rollback leaves both at the previous revision. Subtracting two retained checkpoints gives the exact change in the four statistics. Per-key validation and arbitrary scopes may need other evidence.

The replay uses an in-memory SQLite fixture with a single writer and an indexed record. It uses exact integer arithmetic through a Python scalar for decimal strings, including above 2^53. This verifies the arithmetic and transaction in the fixture. A real implementation must qualify writer coverage, fixed-width bounds or decimal arithmetic, index overhead, authorization and retained history.

## Overlapping scopes from two partitions

Partition a common authorized source by two attributes such as region and status. Treat each active region and status as a vertex of a bipartite graph and connect feasible membership pairs. Every row makes the same four-field contribution at one endpoint of each partition. In each connected component the sum over one partition therefore equals the sum over the other, field by field. Retaining all but one vertex record per component suffices. Reconstruct the omitted record by subtraction using the other vertices of its component. For two regions and three statuses with all pairs possible, four stored records suffice instead of five.

For one scalar statistic, change the sign for the second partition. The resulting signed incidence matrix has rank v − c for v active vertices and c components. A spanning forest gives v − c independent columns, evidenced by stripping a leaf from each nontrivial tree, and the c component sum identities give the upper bound. The replay independently calculates rational matrix rank for all 511 nonempty supports of a three-by-three universe. This is a dimension count over the algebraic model. Authorization and verification still apply to any shared state. Reconstructing a dropped record can require reading all retained records in its component, so the reduction can increase read work.

## Returning query

Let h > 0 be the work of keeping the result current across one committed update and B > 0 the work to compute it afresh. Charge marginal work after a verified total is available. There is one future authorized query, immediately after an unknown positive number n of commits. A deterministic policy has seen only the number of commits, and returns the full exact result upon request. After dropping the total, buying another one before the query can be postponed without affecting correctness or increasing its fixed cost.

A cutoff policy maintains for at most k commits. If n ≤ k it pays nh. If n > k it pays kh + B. A policy that knows n can pay min(nh, B). If n ≤ k, the ratio is max(1, nh/B). If n > k, the worst ratio occurs first at n = k + 1 and equals (kh+B)/min((k+1)h,B). This latter ratio dominates the maximum before the cutoff.

Write s = k + 1. Below B/h the ratio is 1 + (B/h − 1)/s. Above B/h it is 1 + (s − 1)/(B/h). With s ≥ 1, an optimum therefore lies at one of the neighboring integers to B/h, clipped to 1. At h = 3 and B = 15, retaining for four commits produces a worst ratio of 9/5. A predetermined five-commit history already realizes that ratio. This is the deterministic discrete ski-rental comparison with no informative history and a guaranteed eligible return. The advance-knowledge control gets the horizon and nothing about the arithmetic that is hidden from the other policy.

## Absent or revoked query

After any committed prefix the eligible query may never arrive. On that history the optimum with advance knowledge pays zero marginal work. If the online policy has spent any upkeep, it has positive work and cannot satisfy a pure multiplicative bound on all histories. A randomized policy that has positive expected upkeep on a possibly terminal prefix has the same obstruction in expectation. A fixed cutoff caps that sunk expenditure at kh. A previously authorized request with a guaranteed follow-up or a funded maintenance budget changes the decision problem.

At h = 3 and B = 15 the same four paid updates cost 12 if permission is revoked before the query. The comparison's advance-knowledge cost is zero. No past aggregate serves as evidence for a revoked request.

The replay checks the formula over a finite grid and verifies an indexed SQLite counterexample to treating a full scan as the only conventional alternative. The outcome includes no elapsed-time comparison or production deployment result.

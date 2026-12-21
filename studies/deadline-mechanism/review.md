# Independent check of the deadline-mechanism certificate

The replay constructs the hidden-pair mass directly and multiplies by the two channel transition matrices. This yields a 4 by 4 capacity table with denominator 4096. Assigning half of each cell to readiness produces the reference table. To optimize a bought read when the law is known, maximize the signed payoff separately on the miss and each timely branch, sum those nonnegative terms, and deduct the charge. Compare this with immediate action and abstention for each first raw sign. The replay uses this calculation in place of enumerating terminal policies or source tapes.

The reference optimal payoff is 5/4096 per offered episode. In the two-margin witness, subtract 1/4096 from the (good latest state, target raw pair) cell and add it to the (bad latest state, target raw pair) cell, holding the first hidden and raw signs fixed. Make the opposite move in a second raw pair. All four bounds are respected and the original margins hold. The new optimal payoff is exactly zero, even when the entire changed table is known.

The associated general identifiability condition follows from linear algebra. After dropping fixed-at-bound variables, marginal constraints form the incidence matrix of a bipartite support graph, with one side's signs flipped. At a relative interior point, every signed circulation admits a small positive and negative step within the capacity bounds. A linear payoff is therefore identified precisely when its coefficients lie in the row space of the constraints. These are sums of hidden-row and raw-column potentials. A payoff that is not of that form has a nonzero signed sum on at least one alternating cycle. This reasoning requires the feasible relative interior on the active edges. An arbitrary saturated capacity table can suppress a nominal cycle.

## Bounded ready-mass drift

Let D and G be the probabilities of paired drops and gains within the target raw cell, in units per offered episode. Then the target mismatch mass is η = D + G and the net change in target ready mass is d = G − D. In the worst case, all drops would have earned +2 and all gains earn −3. The loss is at most 2D + 3G = (5η + d)/2. A global mismatch bound also bounds η, because the target is a subset of the audit. If ready-mass data establish d ≤ e, then an upper bound for the loss is (5η + min(e, η))/2 for e ≥ 0.

An intermediate example illustrates why exact matching and unknown drift are different. When raw target ready mass can increase by up to 1/4096, the global sufficient mismatch bound is strictly below 9/20480. Dropping 1/10240 from the target cell's good outcomes and adding 7/20480 of bad outcomes attains break-even with that exact drift. This holds even with the unchanged source capacities. Zero mismatches in 6,816 independent offered episodes give the 5% one-sided fixed-sample certificate at this intermediate limit. This count takes the drift bound as supplied. If both drift and mismatch are estimated, their simultaneous uncertainty must be controlled.

The replay independently verifies feasible break-even witnesses for all four original limits. It finds the minimum integer sample size using exact integer comparisons to (1 − ε)^n ≤ 1/20.

| Scope and supplied evidence | Strict mismatch cutoff | Minimum number with zero mismatches |
| --- | ---: | ---: |
| Targeted pairs with matching target ready mass | 1/518 conditional on the target raw cell | 1,551 |
| Global pairs with matching raw counts | 1/2048 | 6,134 |
| Global pairs with both raw and hidden margins fixed | 1/1024 | 3,067 |
| Global pairs with unknown ready-mass drift | 5/12288 | 7,361 |
| Global pairs with target drift at most 1/4096 | 9/20480 | 6,816 |

## A persistent scheduler regime defeats the iid certificate

Consider an audit that first chooses an unobserved regime by a fair coin, independently of all source tapes and reference tickets. The first regime follows the reference ticket in every episode. The second applies double the feasible two-margin switch, using a coupling that changes only the mass required by each cell. The second regime has mismatch probability 1/512. Both regimes preserve both margins. Each individual episode has the same break-even table as the original two-margin witness when averaged over the regime. The source tapes and reference tickets can be fresh and independent.

When every observed pair shares this regime, the probability of observing no mismatches in n pairs is (1 + (1 − 1/512)^n)/2. It exceeds one half for every finite n, even though each pair's marginal mismatch rate is 1/1024. At 3,067 pairs the iid calculation would assign at most 5% probability to that event. The difference comes from the shared regime, so independent inputs alone are insufficient. The usual product bound also follows without iid observations if the null guarantees at least ε conditional probability of a mismatch after every zero-mismatch prefix. The shared-regime example violates that conditional bound.

This control addresses a fixed one-episode decision and its audit. A separate sequential policy could learn the regime from an appropriately designed stream. An operational audit must identify which scheduler version, load and admission regime the certificate covers. It must also independently bind actual and reference readiness to the same initially offered episode. A targeted audit needs the potential second raw sign on missed episodes or a sampling design with an established equivalent distribution. In a global audit, paired readiness alone suffices for the mismatch statistic, though the payoff calculation still requires the stated source-law and fee assumptions. Auditing an independent second invocation instead of the same reference ticket does not establish the coupling. Publishing the reference bit after observing actual readiness does not establish its source independence.

The equal-information conventional policy has the same guarantees and costs. These are model checks, with no runtime latency, label-production expense, energy or user-data measurement.

    python3 -IBS independent.py | diff -u independent.txt -
    shasum -a 256 -c record-82.1.sha256  # at the site root

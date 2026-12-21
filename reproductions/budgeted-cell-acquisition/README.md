# Exact acquisition with a prior-independent audit budget

A bounded cell solver can explain which counts are still ambiguous. This study asks how much additional evidence is necessary and whether experience can choose cheaper questions while retaining an exact worst-case budget. An audit request reveals one approved integer cell count. The feature evidence consists of the same snapshot's permitted support, bounds, exact margins and audit prices.

## A checked lower bound on a real aggregate

On the Desktop holdout of 17,948 public PMC documents, four cells are already fixed by the all-phrases bucket. Each of the remaining twelve actual counts lies strictly between its permitted lower and upper bounds.

After removing the fixed cells, keep the graph of cells whose counts have not been observed. If it contains a cycle, add one and subtract one alternately around that cycle. Every row and column marginal is preserved. At the held integral interior point all resulting counts still satisfy the bounds. This alternative produces the same audited values yet changes the complete table. The same transcript would also drive an adaptive procedure to the same audit choices. Conversely, if the remaining graph is a forest, peeling its leaves with the current signed margins determines every undisclosed edge. Thus at this actual snapshot the cheapest complete audit removes the complement of a maximum-price spanning forest. This is a statement about the interface that reveals one exact count per audit.

The verifier supplies an explicit alternate table for each of the **1,586** audited subsets of size at most five. A forest complement of size **six** suffices. The valid binary document membership construction from the previous holdout applies to these alternative aggregate tables. The normal Desktop worker gets exact counts and citation witnesses from postings. This audit count describes a restricted aggregate-only interface. [Previous document-frequency proof](../document-frequency-holdout/README.md)

## Learn within an exact minimax budget

Small bounded tables need not have an integral interior point. For a three-by-three permutation table, complete identification needs at most three adaptive audits, whereas a fixed forest complement has four cells. The experiment enumerates all feasible integral tables for small authorized margins. When `M` denotes the current set of feasible tables and `M(e,x)` the possible tables after observing cell `e` at value `x`, the exact worst-case remaining budget `U(M)` obeys

```text
U(M) = min_e [price(e) + max_x U(M(e,x))]
U({one table}) = 0
```

Actions that attain the minimum preserve this budget for every possible observation. A learned estimate can choose among those actions. The verifier checks the invariant `spent + U(current) ≤ U(initial)` after every acquisition. Prior shift can affect expected work but cannot break the declared exactness or worst-case cost bound. Computing this full minimax policy enumerates the small candidate set. The proof makes no runtime claim for general large tables.

The source exposes anonymous row and column positions. Receivers reconstruct their semantic roles from distinct sorted sums of the observable audit prices, and an oracle returns values in the receiver's raw coordinates. The true table is used only as an independent acceptance check. All strategies pay for the same 48 complete donor tables per trace, each acquired by multiple verified cell queries. Held source distributions are aligned, shifted, drifting or unstructured. The empirical controls use the same current history window. The learned candidate chooses the minimax-safe action by a one-step expected remaining budget. An exact Bayesian comparator instead optimizes expected total audit cost recursively, with and without the minimax constraint.

## Held evidence and work

Four held seeds in each regime yield 3,072 exact current-table reconstructions per strategy. The audit columns sum paid prices including all donor queries. The time column reports the median of the four per-seed host medians for each empirical planner, in milliseconds. Timed host work includes construction of the finite model, precomputing or visiting its decision states, normalizing current roles, learning from checked answers and issuing the simulator's exact audits. Generation of the hidden ledgers is outside the timed receiver.

| Regime | Uniform minimax | Empirical exact minimax | Empirical unrestricted | Forest complement | Learned one step | Exact / one step host ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Aligned | 5,602 | 5,524 | 5,524 | 5,826 | 5,521 | 5.285 / 2.859 |
| Shift | 6,132 | 5,540 | 5,535 | 6,164 | 5,509 | 5.261 / 2.852 |
| Drift | 5,856 | 5,556 | 5,553 | 5,988 | 5,553 | 5.341 / 2.895 |
| Unstructured | 6,632 | 6,646 | 6,651 | 6,922 | 6,780 | 5.300 / 3.046 |

The learned procedure never exceeds the exact nine-unit per-table budget. The exact unrestricted prior control uses ten on some shifted, drifting and unstructured requests, while still identifying the right table. The one-step method runs in about 54% of the exact empirical planner's host time on the aligned, shifted and drifting cohorts. It also uses more paid units and host time than the simpler uniform policy on unstructured data. The uniform policy takes about 2.05 ms per trace. Against that policy, the extra host work of learning would pay back at about 5 µs per audit price unit in the shifted panel and about 40 µs in the aligned panel. These estimates use the host medians and average audit-unit differences across the four seeds. No field-worker cost per unit is inferred. The counts, exactness budget and costs are specific to the frozen finite model. [Paired host measurements and audit counts](paired-acquisition.json)

## Replay

Run with Python 3.14 from this directory. The stage reports verifier-enforced exactness and paid audit units. Host elapsed time is measured separately from the modeled price units.

```sh
python3.14 -Bs actual.py ../document-frequency-holdout/aggregates.json
python3.14 -Bs learn.py --held 192 --repeats 7
```

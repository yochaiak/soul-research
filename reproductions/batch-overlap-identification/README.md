# Exact overlap identification in a batch

A feasible witness from a ledger's signed margins and bounded cell evidence induces one residual graph. Two graph passes classify every cell whose count is forced by that evidence. This replaces repeated target searches or directed strong-bridge analysis with strongly connected components and ordinary undirected bridges. The construction and its assumptions are in the proof. [Proof](THEOREM.md) · [Previous single-target study](https://github.com/yochaiak/soul-research/pull/19)

The witness is computed from the permitted margins and bounds. It can disagree with the underlying ledger on flexible cells. The benchmark keeps actual counts in a separate grader and checks them for every fixed cell. A fixed cell can return its current witness value. A flexible cell needs more authorized evidence or must stay unresolved. A producer permitted to return actual cell counts directly has a different and often cheaper path.

## Offline correctness

The literal oracle compares every compatible small integer ledger. An independently implemented directed control uses forward and reverse dominators to detect directed strong bridges. All paths agree on 16,430 cell classifications from 70 families and 2,715 feasible witnesses. The check reconstructs a witness for each of 2,435 observable margin vectors and grades every feasible witness for each vector. It also exercises infeasible evidence, pinned cells inside a component, weak cycles across components, one-way cycles, isolates, live revision changes and refusal of stale answers.

```sh
python3.14 -Bs check.py | diff -u expected.txt -
python3.14 -Bs forest_check.py
python3.14 -Bs weighted_check.py
python3.14 -Bs widest_check.py
```

## Batch performance

Three seeds per size create two-lane graphs and separate recoded, randomly connected bipartite graphs. The two-lane shapes retain weak cycles across components. The random supports include independent sizes, variable degree, pinned cells and isolates. The timed arms receive the same exact evidence. The full comparison charges both arms the same conventional integer feasibility solver and includes every cell classification. A repeated target-search control shares SCCs and prunes globally weak bridges. It is included in the raw output.

These are median host times in milliseconds across the three per-seed medians. Each per-seed median uses seven paired samples with randomized order. The directed control implements simple-link Lengauer–Tarjan dominators in both directions. The runs use Apple silicon and Python 3.14.6. The implementation and sizes affect the timing.

| Held shape | Cells | Classification, undirected / directed | Feasibility plus classification, undirected / directed |
| --- | ---: | ---: | ---: |
| Two lanes | 350 | 0.394 / 0.861 | 1.751 / 2.198 |
| Two lanes | 1,406 | 2.122 / 4.254 | 10.869 / 13.168 |
| Two lanes | 5,630 | 8.529 / 18.544 | 65.073 / 78.078 |
| Random support | 138–159 | 0.143 / 0.303 | 0.376 / 0.544 |
| Random support | 2,279–2,328 | 3.112 / 6.341 | 8.300 / 11.602 |

Feasibility plus classification used 12.7%–32.6% less elapsed time than the directed control across all 21 held fixture/seed combinations. This is a comparison against the stated conventional controls on this receipt-only task. The linear classification bound excludes feasibility. A different implementation, a single requested cell, or access to a maintained target counter changes the comparison. The experiments use generated ledger receipts and have no production workload or production latency measurement. [Two-lane pairs](paired-current.json) · [Random-support pairs](paired-random.json)

```sh
python3.14 -Bs benchmark.py --blocks 8 32 128 512 --repeat 7 --search-to 512
python3.14 -Bs benchmark.py --family random --blocks 32 128 512 --repeat 7 --search-to 128 --seeds 59231 79217 83113
```

## Carry exactness across a margin revision

The retained representation contains a feasible synthetic witness, the fixed-cell mask and routes through currently interior cells. An authorized receiver supplies signed margin deltas. A checkable route through interior cells updates the witness without altering residual activity. This preserves the whole mask, including cells that have never been queried. Changed activity causes a checked rebuild. The retained mask assumes the same support, unchanged certified bounds and a complete ordered writer feed for this benchmark.

An arbitrary forest accepted 766 of 1,024 held feasible sign-preserving changes. A forest weighted by symmetric integral reserve accepted 1,008. The widest-path property holds at the acquisition anchor for one source/sink pair. Current reserve is verified before every use. The weighted forest alone repaired 244 cases, the arbitrary forest alone repaired two, and neither repaired 14. Every accepted route matched independent current residual checks. Extra construction, multi-pair routing, uneven directional reserves and changing states affect its value. A conventional exact repair can use the whole retained interior graph, including alternate routes and reverse residual paths.

The paired lifetime test charges initial receipt acquisition, every attempted repair, any rebuilt receipt, and requested answers. It separately checks all current masks and fixed outputs against a cold recomputation and sealed actual counts. Both the weighted forest and cached conventional warm flow reused 101 of 135 current revisions. Across three traces of 45 revisions, cold recomputation took 476.13–515.57 ms, the weighted forest 136.12–158.28 ms, and warm flow 134.74–155.84 ms. The conventional arm is fastest on each trace. The reduction versus cold establishes reuse value in this regime, with no measured learning advantage over that matched warm control. [Revision results](paired-revisions-weighted.json)

```sh
python3.14 -Bs revision_benchmark.py --blocks 128 --revisions 45 --repeat 5
```

A separate admission experiment found a 4.79% ceiling for policy-only gains under that experiment's existing exact service actions. It supplies the motivation for changing the computation itself. [Proof admission](../proof-admission/README.md)

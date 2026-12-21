# Learned membership atoms for exact document-frequency reuse

The current Desktop frequency worker constructs a phrase membership mask for every matched document in each fresh request. It uses those masks for its frequency-by-degree table and for choosing the evidence documents. The order can affect a witness even when all numeric counts stay fixed. This experiment tests a reusable representation acquired from complete authorized phrase postings. It leaves the deployed worker, evidence verifier and application unchanged. [Desktop frequency worker](https://github.com/yochaiak/souldex-public/blob/desktop-v0.73.0/desktop/apps/desktop/scripts/data_frequency.py)

## What is learned and what is checked

Start with the entire declared readable population in one class. Split each class by each newly observed phrase posting into matched and unmatched documents. Empty classes are discarded. Neither the class count nor the realized co-occurrence patterns are specified in advance. No answer for an unobserved phrase is inferred from older aggregates. For the already observed phrases, the final classes represent exact observational equivalence, with one bit pattern per nonempty atom. This is an ordinary empirical contingency-table partition. The query representation and scope checks are engineered, with no SOUL physical contact law or language model in the experiment.

For a requested subset Q, a class with observed bit pattern G contributes its population to histogram bin |G ∩ Q| and to that bin for each phrase in G ∩ Q. The count for a phrase is the sum of its bins. This proves all count and matrix entries by additivity. For a witness of phrase i, only classes containing i with maximal projected degree are eligible. The worker's tie rule selects the first requested phrase that contains an eligible document, then its earliest eligible document in the unchanged posting order. In a membership atom, the first requested phrase that inserts any document in that class is the same for every document there. Retaining the earliest exact posting representative for each atom and potential insertion phrase is therefore sufficient. When qualifying candidates for a requested witness, take the minimum rank among the relevant atoms. The earlier bitmap variant retains the exact union of winning atoms and selects the same witness from that union.

The checker exhausts every three-document, three-phrase membership assignment and every nonempty ordered subset including posting-order reversals. This produces 7,680 exact query comparisons. It refuses stale scope tokens before a warm lookup and checks a different held ID coding and latent distribution by learning anew. Python integer arithmetic gives exact counts and masks at these fixture sizes. Route the scope anew after a rebind. The experiment supplies no source-level proof that acquired receipts remain valid across editing.

## Costs and strong conventional control

The controls are the ordinary ordered posting walk and conventional bitplane addition with popcounts, bounded canonical subset reuse and the same exact witness tie rule. Both representation variants use the identical bitplane cache as fallback. They learn exact partitions from observed postings without supplied latent shape labels. Every arm receives the same postings and the same newly requested phrases, and every query is graded against the ordered posting walk. The bitplane control gives a stronger same-information comparison than the posting walk.

The paired times include all in-memory representation construction, refinement, query evaluation, witness selection and ordinary fallback on a fixed authorized snapshot. Acquisition from FTS is timed separately in the real fixture, with no measured whole-worker time claim. Other broker checks, passage-level union and live citation lookup are outside the timed projections. In particular, document membership alone cannot determine how many separate passages match. In production those still require authorized passage evidence.

The partition caps its refinement at 256 nonempty atoms and 1 MiB of estimated packed bitmaps after a split; it can transiently examine up to twice the previous atom count during that split. The representative path falls back for an expensive unsorted-order case. The memory tables report logical packed payload estimates, outside Python allocator, shared posting inputs and the common ordinal map. They are not resident memory measurements. All observed synthetic and actual positive and fallback cases are retained in raw paired data.

## Local PMC fixture

The optional readonly probe uses the already obtained 17,948-document PMC benchmark, holds its shared acquisition lock and checks that the index identity is unchanged. It compares five results with actual untouched worker computations. It replays original term selection, reversal, smaller subsets and two selections containing new terms. It checks archived totals and complete current histogram and per-phrase bins. It constructs the first matching passage for each proposed witness using the original SQL and citation routine, and compares complete ordered citation objects and refs in memory. No raw posting IDs, phrases or citation objects are published in this artifact.

## Verified results

Eight paired orders cover each arm in each call position. The wide panel has 48 new subsets of 8–15 phrases in the 16-phrase synthetic workloads and 8–11 in the 12-phrase PMC workload. The shared-atom population was generated with 22 undisclosed nonempty shapes and unmatched documents, and the experiment independently learned 23 atoms. The unstructured population has independent membership draws. `paired-wide.json` also retains one-off, disjoint, overlap and permutation cases. This comparison uses Python 3.11 and the archived index uses SQLite 3.53.2. [Raw paired timings and payload estimates](paired-wide.json)

| Held workload | Bitplane memo wall | Bitmap quotient wall | Representative quotient wall | Bitplane / representative payload |
| --- | ---: | ---: | ---: | ---: |
| Synthetic shared atoms, 48 wide subsets | 10.68 ms | 9.52 ms | 10.12 ms | 598,223 / 234,745 bytes |
| Synthetic unstructured, 30 permutations | 4.48 ms | 6.33 ms | 7.13 ms | 107,588 / 311,043 bytes |
| Real PMC, 48 wide subsets | 14.07 ms | 14.52 ms | 14.82 ms | 1,053,256 / 1,036,856 bytes |
| Original PMC phrases, seven overlaps | 6.15 ms | 6.07 ms | 6.15 ms | 47,988 / 48,184 bytes |

The columns report medians of per-arm wall time. On the shared-atom wide workload, the median paired reduction against bitplanes is **9.87%** for bitmap atoms and **3.33%** for representatives. The representative arm reduces the logical payload by **60.76%** in that case. On the unstructured permutation workload, the same representative arm takes **59.41%** more wall time by the paired comparison. The PMC wide workload reaches the cap and falls back on **47 of 48** distinct plans, with **5.90%** paired overhead for representatives. Archive overlaps are effectively tied. The original four phrase posting reads took about 60.74 ms once on the local SQL observation. This common acquisition can dominate the saved computation. The conditional advantage requires few learned atoms across many fresh wide subsets and does not carry over to the observed PMC workload.

Two independent copies can share all authorized receipt invariants while assigning different predictive value to the compressed shape. Performance and availability are checked separately. Bounds on space and exact fallback keep the held output parity on high-entropy and stale-receipt cases. A normal database contingency-table implementation given the same complete postings can acquire this exact partition and produce the same gains.

## Reproduce

```sh
python3 -Bs partition_transfer.py --rounds 8 > synthetic-pairs.json
python3 -Bs check.py
```

The optional real replay additionally takes an authorized local benchmark directory, product checkout and existing Python worker dependency directory. No download is needed.

```sh
python3 -Bs partition_transfer.py --rounds 8 --bench /path/to/SOULDEX-Bench --repo /path/to/souldex --runtime /path/to/worker-dependencies > local-pairs.json
```

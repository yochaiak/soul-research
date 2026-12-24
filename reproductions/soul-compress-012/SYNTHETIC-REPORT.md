# COMPRESS-012 synthetic predictive-state result

The three-state quotient earned a **4,239-byte reduction (15.43%)** against the strongest whole-stream conventional control on eight planted members. Conventional order-zero ranking found it with 16 paid trials per member. The experimental conditional ranking was **3,903 bytes larger** at the same budget, with six losses and two ties. At 64 trials it matched conventional on every member. The shuffled controls favored whole-stream delta plus Zstandard. External development and held-out data remained closed.

## Complete archives

Each column sums eight complete archives. Every amount includes the 25-byte header and source integrity, compressed payload, and any stored model and prefix. Dataset members and comparisons come from the [frozen protocol](PROTOCOL.md).

| Method | Planted sequences | Shuffled increments |
| --- | ---: | ---: |
| Stored i32 | 131,272 B | 131,272 B |
| Raw i32 + Zstandard | 102,428 B | 102,263 B |
| Full-stream delta + Zstandard | 27,468 B | **31,890 B** |
| Fixed split, acquisition off | 29,214 B | 33,668 B |
| Learned single state | 28,626 B | 32,384 B |
| Learned last-sign state | 28,531 B | 33,083 B |
| Order zero, 16 trials | **23,229 B** | 32,384 B |
| Conditional, 16 trials | 27,132 B | 32,384 B |
| Order zero or conditional, 64 trials | **23,229 B** | 32,384 B |
| Direct exhaustive search | **23,229 B** | 32,384 B |

The selected three-state archives sum to **200 header + 88 model + 8,078 coded prefix + 14,863 coded suffix = 23,229 bytes** on the planted cohort. The shuffled cohort chose a single state throughout every search arm and paid **200 + 32 + 9,109 + 23,043 = 32,384 bytes**. The structured winner saved 5,985 B versus acquisition-off (20.49%) and 4,239 B versus full delta plus Zstandard. Those two savings held in every planted member. On the null, the one-state fit saved 1,284 B against split acquisition-off and cost 494 B more than full delta plus Zstandard, with eight losses against that stronger comparator.

The conditional 16-trial result averaged fewer bytes than full delta plus Zstandard in aggregate by 336 B, with two wins and six losses. Its shortlist contained the planted partition for two of eight planted members. The order-zero 16-trial shortlist contained it for all eight, and all eight selected it. Both 64-trial searches and the exhaustive control selected it for all eight.

## What was acquired and what was supplied

The selected three states classify the exact preceding increment as nonpositive, first positive after a nonpositive increment, or second consecutive positive. The learned transition rows under next signs negative, zero, positive were `(0,0,1), (0,0,2), (0,0,2)`. The prefix fit estimated the emissions near **1,200, 2,400, and −1,800**. Across the eight fitted archives those increments were 1,199–1,200, 2,399–2,400, and −1,800 to −1,799. All three states were covered in training and in the subsequent suffix. The wire includes the paid suffix start state, transition table, exact model emission values, and exact residuals. The decoder derives each next state from the sign of the reconstructed value difference.

People supplied the history features, congruence rule, support cutoff, median fitting, integer and entropy encodings, ranks, seeds and trial budgets. The partition and emission choices were fitted using only the prefix. The two rankers each had 152 candidate partitions, the same fit eligibility, exact model cost and score, and matched paid compression budgets. Their different orderings alone determined which candidates got exact codec trials. Against the equally informed order-zero ranking, the conditional ordering saved **zero** at 64 trials and expended **3,903 additional bytes** at 16 on the planted cohort. It tied on every shuffled member at either budget. Removing acquisition restored the fixed split totals in the table. The study used an experimental proposer in SOUL Research and measured no released Engine-specific bytes or new Engine capability.

Computed eligibility ranged from 51–94 candidates per planted member and 68–116 per shuffled member. At 16 trials, order-zero paid 16 Zstandard trials per member instead of the exhaustive eligible counts. Including prefix fit, ranking and paid selection, it was slower than exhaustive on all 16 members, with paired median penalties of 8.54 ms on planted and 9.13 ms on shuffled. At 64 trials, conditional was slower than order-zero on all members despite identical result bytes, with paired median penalties of 10.57 and 15.28 ms. These are local CPython measurements and include the ranking proxy cost. Common, data-independent grammar enumeration took about 17 ms. Primary peak RSS was 34,504,704 bytes and the longest member was 0.480 s. Independent peak RSS was 47,661,056 bytes.

## Independent replay and negative results

An independent implementation regenerated all 16 members, checked full source equality for **176 standalone archives**, re-derived both rank lists and each coded prefix trial cost, reconciled complete ledgers, and verified each selected model. It confirmed **16 expected full-history support refusals**, one for each member, with no unpaid or missing successful archive. There were zero execution, reconstruction or verification failures. The conditional shortlist misses, null losses against whole-stream delta, and the full-history refusals are preserved in the receipts. The synthetic result is a positive control for the learnable representation and a negative result for a conditional-ordering advantage under these tested budgets.

[Independent pre-score approval](https://github.com/yochaiak/soul-research/issues/78#issuecomment-7952080438) · [Independent receipt](receipts/synthetic-independent.json) · [Losslessly compressed primary receipt](receipts/synthetic-primary.json.gz)

## Reproduce

Use CPython 3.11.13 and Zstandard 1.5.7. The gzip receipt expands to the exact primary bytes used by the independent verifier. Timing values vary with the receiver.

```sh
cd reproductions/soul-compress-012
shasum -a 256 -c protocol.sha256
python3.11 -B -m unittest -v test_predictive.py test_wire.py
python3.11 -B independent.py --self-test
frozen=5259b8635340029d1f55085e1d737c4ec4fbb482
scratch="$(mktemp -d)"
python3.11 -B run.py --frozen-commit "$frozen" --scratch "$scratch/archives" \
  --receipt "$scratch/primary.json"
python3.11 -B independent.py --frozen-commit "$frozen" --scratch "$scratch/archives" \
  --primary "$scratch/primary.json" --receipt "$scratch/independent.json"
```

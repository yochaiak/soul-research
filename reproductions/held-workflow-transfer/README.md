# Inquiry after workflow renaming and drift

This offline study measures whether a previously observed discrepancy helps check a renamed workflow. It follows the equal-information tests in [Cycle 55](https://yochaiak.github.io/soul-research/updates.html#cycle-55) and the context limits in [Cycle 57](https://yochaiak.github.io/soul-research/cycle-57.html).

## Run

Run from this directory with Python 3.9 or newer and its standard library.

```sh
python3 -IBS freeze.py | diff -u held.json -
python3 -IBS literal.py | diff -u grade.json -
python3 -IBS verify.py | diff -u check.txt -
```

The source panel and separately implemented literal grade were committed at `8d35f3e` before the strategies ran. The design seed is 551810. An independent random stream with seed 574229 recodes state and command names for each specimen. Each of three repeats at horizons 4, 5, 6 and 7 gives four held receiver pairs for a total of 48. The four classes are equivalent recoding, an aligned single-branch edit, an early edit that the donor misses, and a different interior leaf edit. These are synthetic classes selected to show when transfer helps or hurts. They provide no estimate of how frequently the classes occur in applications.

```text
fbfcd99d415fb45356a3318b4c23374905fc0c4c80d97e4b2a3a01e2eb7cf464  held.json
ecb41163b44154114d1db66bdf908e64dd28e42be920c8f762deb1e6b5bef1c4  grade.json
```

## Allowed evidence and grading

Each pair consists of two deterministic finite workflows with binary responses, a fixed reset and two commands. The generated machine names are opaque. All methods receive the same known correspondence between the two command alphabets, the same horizon and the same access to paired output traces. Each trace starts from reset, sends one length-`h` word to each workflow and returns the ordered responses. There is no snapshot or interior checkpoint operation in this interface. The strategies receive the trace callback and have no access to the state tables, case class or expected answer. Every possible prefix through `h` lies on a length-`h` word. A mismatch refutes equivalence. A positive decision requires complete coverage. On a partial audit without a mismatch, the verifier refuses to decide.

The fixture stores reference edge outputs in breadth-first order. The changed receiver flips the response on a single terminal edge and preserves all other transitions. A terminal command reaches a sink. The literal grader enumerates every word of length 1 through `h`, indexes the encoded outputs directly and retains the first shortest difference with both transcripts. The verifier instead expands the encoded outputs into recoded transition tables and compares observed traces with the committed grade. The grade confirms shortestness for this family. A first discrepancy found during active search in a broader family may have a shorter unobserved witness.

## Comparisons and costs

| Method | Probe order | Evidence charged |
| --- | --- | --- |
| Cold exact incremental scan | Lexical order, stopping at the first refutation | Current probes |
| Transfer from donor | Probe the first discrepancy found by scanning the earlier donor, then the remaining current words | Donor acquisition, one retained word per donor, one retrieval per receiver and current probes |
| Equally informed conventional memoization | Retrieve the same last witnessed key and test it first, then scan remaining current words | The same donor acquisition, retention, retrieval and current probes |

A probe proposes one candidate and compares the two current output traces. It uses two resets and `2h` commands. Budgets per receiver are one probe, half the leaves and all leaves. The report tracks probes, modeled resets, commands and history lookups separately. It performs no wall-clock comparison. The donor cost is paid once per group of four receiver pairs in each budget experiment. Preparation, literal grading, program startup and host runtime are outside the observation ledger.

For an equivalent pair, any unchecked leaf can still have an edit while matching every observed trace. Every exact verifier on this interface therefore needs all `2^h` leaf probes in the equivalent case. The cold scan reaches this bound. Each edited pair has one differing leaf. A uniformly distributed edit makes the mean rank of that leaf `(2^h + 1)/2` for every fixed candidate order. Verifying a correlated donor hint can therefore help some pairs, and an arbitrary hint cannot improve this mean by changing candidate order alone. Conventional memoization implements the same reuse strategy when it has the same historical evidence.

## Measured results

Full budgets resolved all 48 pairs with 12 equivalences and 36 exact shortest refutations in each arm. Transfer reduced current commands from **21,596** to **14,558**, then donor acquisition added **7,402** commands for a total of **21,960**. That is **364 more commands**, plus 48 history lookups and 12 retained words across the full-budget experiment. The conventional method given the same donor histories matched the transfer method exactly.

At half budget, transfer and conventional memoization refuted 29 pairs, and the cold scan refuted 17. The remaining pairs in each arm stayed undecided. On the 12 misleading-donor pairs, prioritization needed 24 probes and the cold scan needed 12. A policy that accepted equivalence after one matching donor-led probe would falsely accept 24 changed pairs. The guarded methods leave them undecided at that budget.

Certification covers outputs from the named reset through the declared horizon. Action matching without the supplied correspondence, nondeterminism, missing observations, side effects and continuations beyond the declared horizon require additional evidence. No external reviewer or device measurement is represented by these runs.

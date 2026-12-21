# Recover exact overlap counts from bounded evidence

An overlap count can remain ambiguous even when every margin is known. Current bounds on other cells can remove that ambiguity. Two cut certificates can then recover a dense cell count without reading any of its rows. This extends the evidence domain used in the public Cycle 94 study. [Cycle 94](https://yochaiak.github.io/soul-research/studies/revision-overlap/index.html)

## Exact interval

Orient each permitted cell from its row category to its column category. Let `x_e` be its nonnegative integer count and `[L_e,U_e]` its allowed current interval. Record column margins with a negative sign. The sum of signed margins over a vertex subset `S` gives

```text
b(S) = sum(outgoing x_e) − sum(incoming x_e).
```

For a target pointing out of `S`, isolate its term and bound all other crossing terms. For a target pointing into `S`, reverse the signs. Intersect these intervals with the target's own range. Every individual bound holds when the permitted support, margins and limits describe the same feasible ledger. All separating cuts together give the exact range.

For sharpness, start with a feasible integer ledger `x` and leave the target out of the residual graph. Every other cell allows an increase of `U_e−x_e` in its forward direction and a decrease of `x_e−L_e` backward. An increase in the target requires a balancing residual flow from its head back to its tail. A decrease requires the opposite flow. Conversely, such an integral compensating flow realizes the target change up to the target's own remaining slack. The two directional max-flow/min-cut bounds are exactly the two tight boundary constraints. An integer flow realizes every whole count between the endpoints. [Max-flow/min-cut](https://doi.org/10.4153/CJM-1956-045-5)

The proof assumes common current evidence and a feasible source. Missing a permitted crossing cell can produce a false singleton. An impossible constraint in another component can leave a plausible target interval. The source verifier must establish complete allowed support, access to each receipt, a consistent snapshot and permission to publish the target.

## Acquire and recheck a certificate

The verifier selects one cut for each tight endpoint from a small donor ledger, preferring smaller individual boundaries. It retains the signed cut descriptors. The receiver supplies its current margins and bounds. The replay applies the descriptors to three held magnitudes, then relaxes the evidence and verifies two literal worlds at each pair of endpoints. A held seven-edge receiver recodes the categories and changes interior support. A supplied category correspondence and a verified complete receiver support let the verifier recheck the retained boundaries. Adding a crossing edge invalidates the proof. A retained subset of cuts can give a wider interval than full current optimization. A non-singleton retained interval requires more evidence or exact fallback.

In a six-edge cycle the two target endpoint cuts allow 0 through 14. The two nonlocal cuts certify 7, and relaxing either bound admits several counts. Independent literal enumeration matches every complete interval on **225,024** feasible observation sets across two support graphs. A separate augmenting-path implementation matched both endpoints on 1,024 seeded sparse cases in internal review. The included replay uses exhaustive cut enumeration on these small fixtures. A larger acquisition can use ordinary residual max flow. A conventional verifier given the retained proof uses the same current records and arithmetic.

## SQLite cost

The benchmark uses a covering index and an in-memory ledger. It compares indexed count, a Python cut verifier, the same cut compiled into ordinary SQLite SQL, and a maintained exact target counter. All paths open the same read transaction, check current permission and recover the same result. The cut reads a packed current receipt with two exact margins and two independently checked one-sided bounds. The benchmark charges receipt construction separately. Static support shape and count arithmetic come from the synthetic fixture.

| Target rows | Covering index steps | Python cut steps | Same cut in SQL steps | Maintained counter steps | Cut receipt acquisition steps | First warm query count that repays acquisition versus index |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 224 | 32 | 39 | 26 | 1,359 | 8 |
| 4,096 | 12,320 | 32 | 39 | 26 | 59,172 | 5 |
| 16,384 | 49,184 | 32 | 39 | 26 | 230,964 | 5 |

On the largest fixture one paired run on Apple silicon measured 301.083 µs for indexed count, 2.673 µs for the Python cut, 2.318 µs for the same cut in SQL and 2.271 µs for the maintained counter. These are warm medians from nine rounds of 128 requests per arm. They include host and SQLite overhead. The separate instruction counts come from SQLite 3.53.2. The maintained counter paid off against indexed count after two queries at every tested size. For a known authorized insert into the target, advancing the cut receipt costs 30 extra VM steps and advancing the counter costs 24, above the shared 50 for source and revision writes. The benchmark tests this one incremental write pattern. Device-level work, concurrent publication and production authorization remain outside the fixture.

Less precise current bounds, stale evidence and changed support use indexed fallback. The support control changes both old cut results to the same wrong answer and checks that the support guard refuses the proof. Revocation of receipt access avoids the receipt read. Target revocation returns no result. Warm execution uses no target rows when a current certificate succeeds. A conventional engine with the same evidence can match that work and the direct counter wins on this stable target workload.

## Reproduce

Use Python 3.14 with its standard SQLite binding. The exact output comparison for VM counts uses SQLite 3.53.2. Other SQLite versions can give different instruction totals while the tests still require exact counts and control decisions.

```sh
python3.14 -IBS verify.py | diff -u expected.txt -
python3.14 -IBS benchmark.py | diff -u expected-sqlite-3.53.2.json -
python3.14 -IBS benchmark.py --wall
```

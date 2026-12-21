# Exact evidence for transferred affine recipes

A current SOULDEX reconciliation can reuse an explicitly learned field recipe only after it revalidates the new source scope and exact keys. Its existing transformed-key path independently compares the complete current domain, even when a candidate matches earlier summary moments. A history of compatible receipts can be useful for proposals, while current exact checks determine eligibility. This experiment tests whether verified earlier executions can teach a compact description of an unknown future recipe under shuffled columns, before the same complete current verification. In scope are six-variable signed integer affine recipes with `[-5, 5]` coefficients and arbitrary integer offsets. Arithmetic uses exact integers. [Desktop source release](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

The private development check bundled the live renderer and used the existing local native collection-worker test binary. Three regular tests passed, covering the rational reverse-key correspondence and same-moment decoy, complete unique overlap and current monetary authorization, and field recipes across changed source versions. The 512-row diagnostic reported six native queries, two SOUL contacts and zero model calls across discovery and two reconciliations. The worker's existing sandbox and the fixture's local-only policy were active. Starting the entire test harness within a second OS sandbox returned `data_unavailable`, so the successful run used the worker's usual native sandbox. This verifies the existing application contract. The proposed multivariate procedure itself runs only in the standalone experiment.

## Held design

The generator chooses four earlier coefficient signatures for each seed and executes them on separate row sets. Each procedure learns only from the earlier exact row observations and complete verifier outcomes. Learned signatures retain neither row values nor authored field labels. Current inputs shuffle coordinates and change integer offsets and row distributions. The five regimes are new compositional signatures, familiar signatures, a change halfway through the stream, unrelated signatures, and snapshots where the final row violates the putative law. A rank-poor first block of five probes also recurs. The affine grammar, bounds, coefficient sorting and composition operations are engineered choices. Candidate signatures are learned from measured observations. No procedure receives the latent signature or scope relation as an input. The experiment invokes neither a physical contact law nor a language model.

The learned-composition procedure retains up to six verified coefficient multisets, enumerates additions and rank-aligned differences of pairs, and admits a candidate only when it alone fits the available observations in that catalogue. Every returned recipe must pass a complete independent evaluation on the current 192 rows. A failed unique candidate or unhelpful catalogue can fall back. The history control receives the same observations, retains the same number of verified multisets and tests their shuffled forms without creating compositions. The bounded control uses an exact meet-in-the-middle matcher on the current probes with integer-elimination fallback. The dense controls fit exact affine formulas directly with fractional and low-overhead integer elimination.

All strategies have the same authority, input and maximum 12 observation rows per snapshot. They use the same whole-table verifier and may withhold. The snapshots are immutable within each request. Evaluation checks returned coefficients and offsets against a sealed generator and requires withholding on malformed affine snapshots. This is an arithmetic test with a known generated target column, not an inference of semantic meaning from a finance ledger.

## Results

Four seeds and five regimes give 360 held requests per arm. All five arms recovered the 312 valid identities and withheld on the 48 late breaks. The composed history admitted 35 verified signatures that the direct history did not hold, even though the candidates used shuffled coordinates. It admitted ten such repairs in the composed regime, ten in the shift regime and fifteen in the broken-regime mixture. No shifted or otherwise unrelated unsafe answer was accepted. Complete verification cost the same 440 passes over 84,480 rows across each arm, including the earlier donor observations.

| Procedure | Observation rows | Observation batches | Complete verification passes | Sum of trace median host times |
| --- | ---: | ---: | ---: | ---: |
| Exact integer elimination | 3,200 | 500 | 440 | 48.5 ms |
| Exact bounded match | 2,051 | 899 | 440 | 1,885.3 ms |
| Direct history | 2,075 | 935 | 440 | 2,330.4 ms |
| Composed history | 2,041 | 892 | 440 | 3,741.3 ms |

The host measurements charge catalogue construction, prior problem solving, every speculative candidate and whole-table checking. Fixture generation and the final outside grading are separate. They are in-process measurements on this Mac with no data bridge, language model or physical-energy instrumentation. The compiled product worker can acquire probe rows in one batch, so a row reduction is not equivalent to a native request reduction.

The exact bounded control beats composed history on all three measured acquisition dimensions in the compositional regime. It uses 384 versus 393 probe rows, 172 versus 181 batches, and less elapsed time. Composed history uses ten fewer probe rows than that control across the entire panel, with an extra 1,856 ms in the sum of trace medians. The integer control is much faster and requires 392 fewer observation batches overall. Ignoring all additional batch costs, the measured incremental overhead against that control would need about 3.19 ms saved per avoided observation row to break even. That is a sensitivity threshold; no field-worker service costs were measured for this candidate.

This demonstrates that a verified prior can express an exact unseen relation without a supplied rule label in this bounded domain. The selected composition catalogue does not pay for itself on this replay. Faster conventional exact fitting is the strongest tested path for the observed costs. The next necessary condition for a product benefit is an authorized receipt path where obtaining each independent observation is expensive, and where fitting and ordinary bounded filtering are quantitatively insufficient. Current whole-source checks remain necessary in that comparison.

## Offline replay

Use a standard Python 3.14 installation. The frozen sample contains three paired timings per trace. The deterministic checker replays all held classifications and logical counts and checks the integer fit against fractional fitting and selected current validations against a separate SQLite aggregation.

```sh
python3.14 -Bs check.py
python3.14 -IBS affine_transfer.py --seeds 4 --held 18 --rows 192 --repeat 3
```

[Paired timings and each held regime](paired-affine-transfer.json)

# Learning when to reuse an exact proof

This extension of [SOUL Research PR 19](https://github.com/yochaiak/soul-research/pull/19) asks whether better admission of a previously acquired conditional cut proof can beat a strong conventional policy after counting failed checks, learning and retention work. It uses the pinned SQLite 3.53.2 instruction results for proof execution, covering-index scans and failed validation. Host operations, migration and memory retention are separately declared sensitivity charges. The experiment measures modeled work on synthetic request streams.

## Protocol

The hashed protocol fixes 12 calibration and 40 held seeds, 900 requests per stream and five demand and evidence regimes. The stable producer cohorts can reverse, pulse, become adverse or temporarily lose their predictive signal. Every policy sees the same four-cohort descriptor, target cost class, current authorization and availability of a receipt. Only attempted proofs reveal whether the receipt certifies the requested answer. Each adaptive arm sees the same independent 1-in-40 canary schedule. The history retains predictions and outcomes, with each exact answer bound to the current distinct request. The main panel assumes an independently available packed current receipt and no existing maintained counter for its fresh exact key.

A cut is valid only after current revision and support checks, and only when the lower and upper count bounds agree. Failed checks take the same exact indexed path, and revoked target permissions deny the answer. Stale and crossing requests supply a deliberately wrong apparent singleton if either gate is removed. Every completed request is compared to its generated literal count or expected denial. The engine timings of PR 19 establish SQLite cost inputs. This experiment simulates traffic and does not rerun SQLite per query.

The conventional selector calibrates six online estimators and always-attempt on separate traffic. The context estimators use the same labels and four cohorts as the candidate. Two use Beta estimates with global or contextual pooling and four use discounted contextual means with different decay. The candidate blends short- and long-memory forecasts by recent paired Brier error. A guarded variant reserves the worst-case cost before running the learner. The clairvoyant diagnostic always picks the cheapest admissible exact action and pays no learning, retention or donor cost. It is a lower bound on total work among these actions.

Each proof policy pays 1,359 units of setup from the small donor receipt and one modeled retention unit per 64 requests. Forecast and update work are reported separately. Retention is a sensitivity input and does not measure physical memory. The initial estimates and forecast mechanics are supplied by the experimenter. The cold-start setup amount excludes inventing a new proof or collateral schema. Both initialization and common information favor the candidate. Files with varying host and migration charges preserve the same generated traffic.

## Held results

At nominal charges of one SQLite-equivalent unit per host operation and 16 per migration, a conventional discounted contextual mean with rate 0.08 won calibration. Across 180,000 held requests per arm, the exact checks passed. These are mean paired savings relative to the calibrated conventional arm. Negative values denote extra work.

| Held regime | Portfolio | Guarded portfolio | Clairvoyant ceiling |
| --- | ---: | ---: | ---: |
| Stable | −2.60% | −11.30% | +4.10% |
| Reversal | −2.17% | −11.06% | +4.68% |
| Pulsed | −1.82% | −8.98% | +4.79% |
| Adverse | −1.54% | −0.82% | +1.40% |
| Hidden drift | −1.82% | −6.62% | +3.21% |

The independent calibration arm beats the portfolio across all nominal regimes. The actual held-panel oracle falls short of 5% in all five regimes. Its best saving is 4.79% in the pulsed regime. Thus changing only the admission policy, even with perfect foreknowledge and zero learning overhead, cannot satisfy the preset gate on this specific panel. This bound assumes the same permitted receipts and exact service actions. Joint receipts, a changed representation, a different acquisition path or a maintained target counter change the feasible comparison.

The guarded variant caps additional cumulative work relative to direct service. After a fixed setup charge \(S\), an initial allowance \(B\) and a per-request allowance \(g\), before each potential attempt it reserves worst-case forecast, update, migration and failure cost. It bypasses when this would exceed \(S+B+tg\). Fixed check and periodic retention cost together never exceed each request's allowance. By induction, the extra work stays below the cap at every prefix, regardless of observed eligibility and failure sequence. The nominal 900-request cap is 3,351 units. The largest observed guarded prefix costs 3,350 extra units in the adverse regime, versus 14,715 for the unguarded portfolio. The guarantee is relative to direct service and costs throughput when early failed probes block useful exploration.

With every host operation and migration set to zero, the portfolio gains only 0.08% in the adverse panel and loses in the other four. At host weights four or sixteen, always attempting is selected by calibration over the adaptive conventional estimators. The adverse case still favors direct service at those costs. Higher costs make estimating the gate a more expensive job than executing it.

For a ready receipt, let \(D\) be indexed work, \(C\) successful cut work, \(F\) the fallback surcharge and \(M\) migration work. Before any policy overhead, the success chance must exceed \((F+M)/(D-C+F)\) to justify attempting. The nominal conservative threshold is 17.16% for 64 rows and 0.285% for 4,096 rows. A newly acquired receipt cannot repay its cost on one request even if it always succeeds. At 64 rows it consumes 1,398 vs 224 instructions and at 4,096 rows 59,211 vs 12,320. Repeated requests with a current maintained exact counter can use its lower warm lookup cost.

## Replay

Run from this directory with Python 3.14. The sibling bounded overlap reproduction supplies the pinned PR 19 cost JSON. The replay verifies its digest before use.

```sh
python3.14 -IBS experiment.py | diff -u nominal.json -
python3.14 -IBS experiment.py --host 0 --migration 0 | diff -u optimistic.json -
```

Each run contains the fixed protocol digest, original cost pin, exact modeled query costs, cost components, refusals by reason, independent arm selection totals and paired bootstrap intervals. The pointwise oracle changes the next scientific target. A bigger margin requires changing which evidence can be acquired, making fallback cheaper or avoiding significant work within the checked proof path.

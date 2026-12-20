# What did SOUL learn?

20 December 2026 · Private follow-up to candidate 01 · [Explore all 256 trials](explore.html) · [Design](protocol.md) · [Complete results](formal/summary.json)

**SOUL learned which interaction sizes occurred in its own observations.** The experiment supplied the language for expressing those interactions, how to recover them, how to combine observations and which donor to trust. Another learner independently recovered the same information and made exactly the same predictions. This is evidence for a specific transfer mechanism. The results give no basis for claiming that it is unique to SOUL.

Try **trial 131** in the replay. The first seven panels show single-switch effects. The eighth reveals pairs. The early profiles withhold all 96 hidden answers. After nine lessons the native receiver gets 96 right. Keep the same packet and select **Switched**. On a fresh triple-effect target, the receiver gets 48 right and 48 wrong. This deliberately chosen contrast illustrates the mechanism. The tables below contain every trial.

## The division of work

| Question | Answer |
| --- | --- |
| What did A observe? | Each lesson is all 128 outputs of a seven-switch panel, in known input order. A gets no formula, family label, target or future seed. |
| What did A infer? | From the light values, A reconstructs the unique multilinear Boolean polynomial in the supplied coordinates. It identifies the sizes of its nonconstant terms and checks exact reconstruction. A keeps the union of observed sizes and a lesson count. |
| What crossed? | Four bytes. The first three say format 1, seven inputs, nine examples. The fourth is a bit mask. In this study 02 means singles, 06 means singles and pairs, 0a means singles and triples. Positions, coefficient values, the constant and raw answers stay behind. |
| What did B infer? | B uses the imported set as a restriction on a fresh polynomial. Under that assumption it solves linear constraints over the two-element field and answers only where all surviving fits agree. It can infer a hidden light without identifying every coefficient. |
| What did we choose? | The panel generator, input encoding, polynomial basis, subset transform, decision to summarize by size, union across lessons, available budgets, fitting and refusal rules, and the donor-to-target relationship. The experiments choose when that relationship holds. |
| What remains unlearned? | Whether an unseen interaction is absent, when a historical restriction is safe to apply, how to invent a better representation, and what to do when a wrong restriction still fits the evidence. No general claim about other SOUL mechanisms follows. |

For example, seeing a term involving switches 2 and 5 contributes the size two. B may now consider a term involving 1 and 7. The old pair and the new pair can have entirely different roles. The step from “I saw only these sizes” to “the next task uses only these sizes” is an assumption. It can be false even when every measurement so far agrees.

See the exact [acquisition](../../artifacts/soul-engine-source.tar.gz), [accumulation and import](../../artifacts/soul-engine-source.tar.gz), [prediction](../../artifacts/soul-engine-source.tar.gz) and [original generator](../../tools/panel_math.py) paths. The active transfer path uses the Boolean transform, an order mask and a linear solver. The broader numerical and reasoning mechanisms elsewhere in the project are outside this experiment.

## Original studies, audited after seeing the outcomes

[Reanalysis code](retrospective/audit.py) · [All results and separate controls](retrospective/results.json) · [Original 64-observation study](../../studies/transfer/report.md) · [Original 32-observation study](../../studies/budget/report.md)

Each original example guaranteed a nonempty set of singleton effects and either nonempty pairs or nonempty triples. Thus the first full example always revealed the final mask. Under that promise, test the zero setting, seven single switches and 21 pairs. The parity of the readings at zero, switch i, switch j and both switches isolates their pair coefficient. Any nonzero pair identifies the pair family. Absence identifies triples only under the promise. This is a diagnostic using 29 selected readings from a saved panel. The Engine itself still requires nine complete panels.

The original recipient always saw the other family. A solver knowing that design could invert the recipient’s class and recover the donor's restriction without a packet. The scheduled trial index would also reveal the family to anyone given that schedule. The native workers received neither shortcut as an instruction. The distinction between the two possible donor profiles carried at most one bit of family information, and zero additional family information conditional on the recipient profile and assignment rule. The target values were generated later.

| Reanalysis | 64 observations, solved / 256 | 32 observations, solved / 256 | Wrong at 32 | Withheld at 32 |
| --- | ---: | ---: | ---: | ---: |
| Imported profile | 255 | 95 | 0 | 12,322 |
| Conventional with same profile | 255 | 95 | 0 | 12,322 |
| One donor panel, or just its 29 readings | 255 | 95 | 0 | 12,322 |
| 29 recipient readings and the assignment rule | 255 | 95 | 0 | 12,322 |
| Both families, require agreement | 255 | 32 | 0 | 19,437 |
| Prefer consistent pairs, else triples | 255 | 95 | 576 | 11,279 |

The first four rows agree on every rank, prediction and refusal across 512 matched trials. At 32 observations, the pair-first policy makes all 576 mistakes on 12 triple panels. The earlier 63-solve gain depends on comparing with a particular conservative policy. Under guaranteed matching, a unanimous prediction across both families must agree with the true-family subset. This nesting already precludes a loss in whole solves against that policy. The original qualification stands under its stated comparisons. It cannot establish that transfer was necessary or that the algorithm is superior.

## New prospective follow-up, independently sampled histories

The [frozen local design and inventory](registration.json) preceded the fresh seeds. In 256 trials the donor, recipient and distractor each drew an independent pair or triple context. They could coincide. A particular lesson contains the higher interaction with probability 1/4. Three source processes learned nine complete examples each. The evaluator committed the imports before drawing the targets. Every history was tested on both a matched target and a fresh switched target. Within each environment all methods saw the same 32 observations. A full solution requires 96 correct hidden lights. Every refusal and wrong answer fails the panel. The two conditions share the same 256 learning histories.

| Lessons | Histories showing a higher order | Complete matched | Correct | Wrong | Withheld |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 69/256 | 22 | 3,269 | 0 | 21,307 |
| 3 | 148/256 | 51 | 7,002 | 0 | 17,574 |
| 9 | 230/256 | 81 | 11,135 | 0 | 13,441 |

The first and third rows use ordinary interpolation on actual intermediate native masks. The API permits real export only at nine. The same readout reproduced the nine-lesson native prediction and ranks in every case. There were 59 gains, no losses and 197 ties in whole solves versus the first mask. All 81 successes involved pairs, 81/126. No triple panel was solved, 0/130. The pair space has 29 independent coefficients including the intercept. The triple space has 43, so 32 equations cannot determine that entire space. Batches produced 25/128 and 56/128 complete panels, with 49 and 77 pair targets respectively.

**The entire developmental benefit has a simple explanation.** A later lesson can be the first to exhibit the higher order. The chance of seeing it by lesson k is 1 − (3/4)^k. Across 161 histories the mask changed after the first lesson. In the other 95 it stayed fixed, including 26 with no revealing lesson. The first revealing example alone suffices for the final order set whenever one appears. Repetition after disclosure has no effect on that set. Order, frequency, uncertainty and negative evidence do not accumulate in this representation.

| Method | Matched solved | Correct | Wrong | Withheld | Switched solved | Correct | Wrong | Withheld |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Native receiver, donor and conventional learned profile, each | 81 | 11,135 | 0 | 13,441 | 0 | 702 | 642 | 23,232 |
| Recipient's own history | 48 | 6,680 | 411 | 17,485 | 49 | 6,376 | 375 | 17,825 |
| Invert recipient, else both | 34 | 5,765 | 415 | 18,396 | 45 | 6,570 | 330 | 17,676 |
| C with independent donor | 44 | 6,202 | 245 | 18,129 | 46 | 5,981 | 354 | 18,241 |
| Cold unrestricted | 0 | 0 | 0 | 24,576 | 0 | 0 | 0 | 24,576 |
| Both families by consensus | 21 | 4,590 | 0 | 19,986 | 36 | 5,707 | 0 | 18,869 |
| Consensus with nonempty effects enforced | 21 | 4,591 | 0 | 19,985 | 36 | 5,707 | 0 | 18,869 |
| Pair-first | 87 | 12,445 | 524 | 11,607 | 100 | 13,115 | 400 | 11,061 |
| Most likely family, then consensus | 87 | 12,391 | 531 | 11,654 | 100 | 13,073 | 364 | 11,139 |
| Fall back to both if A saw only singles | 83 | 11,587 | 0 | 12,989 | 4 | 1,231 | 642 | 22,703 |
| Evaluator supplies correct family | 87 | 12,067 | 0 | 12,509 | 100 | 12,751 | 0 | 11,825 |

The [conventional learner](comparators.py) independently used only the 64 source readings of weight at most three per lesson, exploiting the generator’s degree limit. It recovered all donor prefixes and matched the native recipient in **all 65,536 output positions** across both conditions, including observed settings. It did not receive SOUL’s packet. The two distribution-aware target baselines counted solutions after excluding empty required groups. The likelihood policy normalized counts by the possible number of panels in each family. Neither saw source tables or conditioned on cross-table duplicate rejection. No target redraw was needed.

The matched native receiver had 37 gains, four losses and 215 ties versus its own history. It had 62 gains and two losses versus public consensus. On switched targets its 642 errors were concentrated on 69 panels. Zero observed matched errors is a sample result. The native solver can treat an unseen order as absent. There is no unconditional safety guarantee.

## Scientific position

The concrete result is an auditable demonstration of a small, transferable constraint. A separate process uses it for new coefficients, and a conventional implementation independently recovers it. This isolates the source of the benefit. The transfer test, error accounting, interventions and replay artifacts may be useful as an experimental contribution.

The underlying operations have precedents. Boolean truth-table conversion is standard. [Barbier, Cheballah and Le Bars](https://arxiv.org/abs/2004.11146). Learning a hypothesis space from related tasks has a substantial history. [Baxter](https://arxiv.org/abs/1106.0245). Prior work also studies reuse across polynomial learning problems with explicit feature costs. [Balcan, Blum and Nagarajan](https://proceedings.mlr.press/v76/balcan17a.html). Withholding predictions outside the agreement region is a known selective classification strategy. [El-Yaniv and Wiener](https://www.jmlr.org/papers/volume11/el-yaniv10a/el-yaniv10a.pdf).

This focused comparison is insufficient for a priority claim. The experiments establish neither a new learning law nor an efficiency advantage. A stronger scientific question is whether the system can decide which abstraction to trust when context changes. If a pair and a triple explanation fit all observed values but disagree on a hidden light, no method given only those values can guarantee that answer. An additional discriminating observation, a reliable context measurement or abstention is required. A useful next comparison would charge adaptive methods equally for those observations and compare coverage at equal risk on held-out shifts. This is a subsequent research question under the founder’s existing launch criteria.

## Cost and reproducibility

A single trained source consumed 1,152 labels per trial. B also had its own history, so A plus B cost 2,304. Including the independent source for C yields 884,736 across the study. The separate conventional scan read 576 per donor, 147,456 overall. Native prediction used 81,920 contacts including the restored control. Each active prediction received 32 target inputs. A packet is four logical bytes. Two logical transfers per trial total 2,048 bytes, 4,096 including reinstatement for the second condition. The CLI hex encoding and framing add transport overhead. A stores two acquisition bytes inside 4,224 bytes of bounded Engine state. Source inputs, evaluator archives and worker process memory are separate.

The formal evaluation took 15.586 seconds on the local host, 8.806 seconds of evaluator CPU and 3.424 seconds of child CPU. Evaluator peak RSS was 30,015,488 bytes. The largest single worker peak was 1,622,016 bytes. Per-method timing, operation counts, all strata and paired results are in the [summary](formal/summary.json). The native [second execution](replay/summary.json) took 17.039 seconds. Separate independent regrading and retrospective analysis add work beyond these times. There is no energy measurement. The small set of possible singleton-only panels produced 4,966 repeated source tables beyond first occurrences across all 6,912 draws. All 512 targets were distinct. None repeated a source in its trial, even under relabeling.

[Native study](study.py) · [Pre-draw and pre-grade records](formal/journal.jsonl) · [All trial inputs and decisions](formal/trials.jsonl) · [Independent verifier](independent.py) · [Development only](dev/summary.json)

Run from this directory with the same Python 3.14.6 used for the study. The standalone verifier needs only the recorded cases and Python 3.10 or later. A downloaded single trial also works with the verifier and the option `--expected 1`.

```sh
python3.11 -B independent.py formal/trials.jsonl
python3.11 -B independent.py replay/trials.jsonl
python3.11 -B check_comparators.py
python3.11 -B retrospective/audit.py --check
# The native archive used the original directory layout. See README.md.
```

The [historical native driver](repeat.py) assumes the [original layout and executable](README.md). Use the standalone grader in a fresh checkout. The standalone grader reconstructs coefficients, profiles and all 15 sets of 128 decisions for each target using a separate column-space implementation. The full native replay also matched each worker’s transcript digest, regenerated sources, targets, queries, ranks and decisions. The inventory check needs the unchanged paired research and engine directories. The records are local and unsigned. There has been no external replication. The original candidate trees and ZIP remain frozen. Nothing in this follow-up authorizes publication.

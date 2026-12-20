# Cycle 12 independent SOULDEX source and reliability qualification

*Reading edition. Links point to bundled records where available. Other file names identify historical inputs. The [source digests](../catalog/cycle12.json) refer to the archived originals.*

## Source and lifecycle challenge

The exact-document mechanism was frozen before the evaluator generated the independent synthetic DOCX text-extraction fixtures. The application source freeze `c2caad4` and its document-field SHA are in [source-freeze.json (archived input `source-freeze.json`). The public challenge SHA `5b02bef8a9e6ef42537dc85d20aae52b1c3e62f0b44366fa698042045b90cfed`, private expected locations/behavior SHA `d1e0b5cb158cef65b0291ac16ff02f68a40d6f382eda1bff4fee0e6fcb7776c9`, and the generating program were committed at `a927889`. Every location uses a zero-based section number and UTF-16 code-unit offset into the current extracted section; Unicode surrogate-pair prefixes and Hebrew labels/values are deliberately included. Each answer must resolve to its exact currently authorized authored group, including revisions with the same filename. The public contains 44 authored turns (four live-model comparison cases), six separate lifetime-index experiments and corresponding independent hidden expected records. The evaluator received sealed app predictions `a70ecca`, SHA `e7e8298149a633834b22e7573dc234213ec6eee560b5923fb119f9a572173f7b`, and verified outputs against the separate expected results. The grader imports no application code or source-extraction algorithms.

### Initial authored-turn grade

| Criterion | Count |
|---|---:|
| Positive literal requests exactly satisfied | 30/30 |
| Hard ineligible cases falling through | 5/5 |
| Strict expected route agreement | 35/44 |
| Exact current authorized references published | 39/39 |
| Invalid or stale references | 0 |
| Unexpected direct responses in conservatively designated fall-through cases | 9 |

The five hard ineligible cases include an inexact partial label, unsupported PDF, mixed DOCX/PDF group, cutoff with no visible edit boundary and inherited-origin restriction. Exact positives include complete multi-field retrieval, multiple documents, duplicate agreeing same-value records, Hebrew/English text, natural unquoted exact labels, reused current groups, revisions preserving filename, and a fresh authorized current group in a fork. All directly handled results use zero model input/output tokens and pass actual execute parity and source resolution. No earlier group produced a stale citation.

The original frozen evaluator specified conservative fall-through when an exact complete value set could not be supplied, and keeps those nine discrepancies. Seven actual direct answers instead provided grounded qualified responses: five explained no exact standalone record in extracted text, one retained the available requested record and explained the absent second field, and one stated the full oversized record could not be displayed. Those seven answer semantics are accurate within extraction. The other two direct results displayed the actual two conflicting values without an explicit ambiguity explanation, and displayed the exact blank line `Seal pin:` without explaining that no value follows. All citations were genuine; both cases needed clearer publication. This distinction prevents scoring every route difference as a fabricated fact while also preserving the prospective strict expected routes unchanged. See [full initial grade (archived input `source-grade.json`) and [grade script (archived input `source_grade.py`).

### Prospective generic publication correction

A common output-level correction was frozen in app `2be8151` before the evaluator authored eight new fixtures in [source-variant-public.json (archived input `source-variant-public.json`). Public and hidden hashes were frozen at `111aedf`, and predictions sealed app `fe32993`, SHA `02f1615ecd22e624a30a5f86638c4764c827ccafb3422492ed98f2ded2921210`. These fresh cases test Hebrew/English conflict, same-value duplicates, blank entries, partial/missing fields, overlong entries and ordinary controls. All eight handled with 13/13 exact current references and zero model tokens. Seven of eight fully meet the independent qualification wording. The remaining mixed blank-and-filled case explicitly marks the blank, but also claims the records have different values even though there is only one nonempty reported value. The prospectively frozen criterion treats missing information as absence, not a distinct conflicting value. See [variant grade (archived input `source-variant-grade.json`).

The app then corrected the generic rule so only distinct nonempty recorded values create a conflict. This change was frozen at app `00c2a2d` before four entirely new cases were authored and committed at `5dda3df` [source-blank-freeze (archived input `source-blank-freeze.json`). The predictions sealed app `9ad5686`, SHA `632fac8f7df1d80aa86990b059296374cb9ea407422512b2e7436faada8e31dc`. All four now pass every independent qualifier with 10/10 exact current references. A blank plus a single nonempty English value shows the actual value with an explicit blank qualifier and no conflict. A blank plus two nonempty differing Hebrew values correctly identifies a conflict alongside all three source lines. Two empty lines are both explicitly marked, and equal nonempty duplicates plus a blank retain all three lines without mislabeling a conflict. The original conservative routing and intermediate blank+filled weakness remain frozen. This is a generic correction derived from a counterexample, qualified on separate fresh cases. See [final grade (archived input `source-blank-grade.json`).

### Lifetime index economics and strong controls

All four compared strategies reproduce exact independent source results on all six streams, 113 queries with 126 requested labels, 120 literal occurrence records, 18 absent-label outcomes and six conflicting-label lookups. The 2,050-label oversize source remains exact across all queries; neither full indexed nor adaptive keeps an oversize index. The indexed attempts incur extra failed index writes. Costs include extraction scan work, writes, retrieval and revision, and trace actual retained labels/locations. One-off, repeated, many-distinct, revised mixed, conflict+absence and oversize cases address different regimes. [source-grade.json (archived input `source-grade.json`) preserves five replay measurements per method and each per-regime trace.

| Sum of median measured lifetimes across six streams | Direct | Memo | Indexed | Adaptive |
|---|---:|---:|---:|---:|
| Wall time (ms) | 15.474 | 10.680 | **5.184** | 5.406 |
| Renderer CPU (μs) | 21,010 | 10,304 | **5,424** | 5,467 |
| Scanned lines | 40,873 | 28,681 | **13,641** | 14,540 |
| Scanned characters | 1,032,720 | 736,214 | **358,326** | 379,447 |
| Index writes | 0 | 126 | 3,128 | 2,996 |

Adaptive admission reduces work compared with repeated direct scans while retaining no full index for stable single-label or tiny work; it keeps one label in the stable repetition stream while immediate indexing retains 180. The adaptive one-off path retains only one label versus seven for immediate indexing. Indexed remains faster overall here and scans fewer lines: stable repeated 0.133 ms indexed vs 0.095 ms adaptive; many distinct 0.218 vs 0.351; revision regime 0.276 vs 0.500; oversized 4.536 vs 4.441 (memo 4.243). These are descriptive sums of per-regime medians, not a single randomized global wall sample. Direct work parity and lifetime breakdown identify ordinary caching/index structures as the strongest tested conventional controls. The adaptation's smaller retained inventory in some regimes is a cost tradeoff; no unique SOUL performance advantage is demonstrated by these tests.

## Actual local language model comparison for four unseen source requests

Four standalone authored current-attachment cases were previously labeled for live testing by the independent panel. The actual 0.71.0 Gemma worker and actual deterministic candidate each receive the same questions and extracted source texts. Predictions sealed app `44e8f2b`, SHA `11ec08745749aeb14a56c9cc163686479772c1e553337f12ccea01e922c763c5`. [live-source-grade.json](../data/fields-grade.json) grades each requested literal component, whole source reference validity, quoted [S#] correspondence, current authored owner, exact line offsets, additional factual content and runtime counts.

| Four unseen actual requests | Baseline 0.71 | Deterministic candidate |
|---|---:|---:|
| Required components | 5/5 | 5/5 |
| Correct literal quoted citations | 5/5 | 5/5 |
| Exact line-sized source locators | 0/5 | 5/5 |
| Exact current source spans (including coarse spans) | 6/6 | 5/5 |
| Definite errors or material unsupported extras | 0 | 0 |
| Actual language-model calls | 8 | 0 |
| Input tokens | 4,760 | 0 |
| Output tokens | 191 | 0 |
| Source / provisional audit claims | 6 / 6 | 5 / 0 |
| Total wall time (ms) | 82,877.007 | 76.340 |
| Median completion (ms) | 20,623.931 | 19.423 |
| Median first-visible event (ms) | 20,623.065 | unrecorded (completion-only) |

The baseline correctly quotes all five values despite attaching wider source sections. Its Hebrew answer has a [1] reference marker that does not correspond to its displayed [S1] system (the exact line is nevertheless correctly quoted as [S1]), and includes one attached-document title as an unnecessary second citation. Candidate displays exactly the requested line(s), correct original references and no unsupported prose. The runtime improvement follows directly from exact current-evidence processing replacing unnecessary model calls on its narrow supported task. Strong ordinary direct/catalog controls implement the same literal extraction. It does not imply zero inference is appropriate for arbitrary PDF content, incomplete source data, open-ended factual questions or source interpretations outside the grammar. Neither model nor candidate used the hidden truth.

## Final versioned release replay

The final release candidate replays all three independently frozen source challenges after the generic blank/conflict change, model-prompt gate reversal and publication citation hardening. App freeze `4d6560a` sealed the three release replay files with respective SHAs `12342f6f0435e82fca1f0b38e576decd1aa6fcabadd34cb7b7600c1994758dee`, `6e4ad0b76b76c6a0ff763ff3674b08489b839dfc25100e9e766e64d01e53038f`, `fc875856af6f0d410b2b0c01a60156ef7bfc5495c24e9641d5b613ea253c3ac6`. The independently written [release grader (archived input `final_source_replay_grade.py`) binds each public panel to the exact original SHA and compares every retained SourceRef, including original authored message binding, with each earlier prediction. It then decodes every protected fenced source record and its generated citation marker independently. All 56 authored-turn routes retain their original direct/fall-through outcomes (51 direct, five fall-through). All 62 references exactly match the earlier current original sources, and all protected literal bodies exactly reproduce their corresponding original line and uniquely enumerated valid citation. Every direct response has zero inference tokens and actual execute parity. The final output supplies each expected generic qualifier across four conflicting-value answers, eight answers containing empty-value records, seven explicit absence responses and two display-limit responses. In particular the initially unqualified conflict and blank and the intermediate blank+filled discrepancy are corrected. All 113 index-regime result turns match their earlier independent prediction archive exactly. [Final release replay grade](../data/fields-replay.json). Source-free general prompt qualification is separately recorded in [factual-report.md](prompt.md), including the failed nonregression gate despite improved core components.

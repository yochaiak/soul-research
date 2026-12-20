# Cycle 12 source-free bilingual prompt qualification

*Reading edition. Links point to bundled records where available. Other file names identify historical inputs. The [source digests](../catalog/cycle12.json) refer to the archived originals.*

## Decision

The prospectively gated generic answer-sufficiency prompt was rejected. The independent anonymous assessment found 13/13 versus 12/13 required answer components, and fewer definite errors, yet an increase in other material unsupported claims and in the number of Hebrew answers containing conspicuous language issues. The candidate also took longer on aggregate. This specific variant therefore does not qualify for deployment under its frozen nonregression gate. The distinction between an improved central answer and deteriorated ancillary factual content is a substantive outcome of the study. There is no adjustment to the prompt based on a particular disclosed question within this evaluation.

The candidate prompt and gate were frozen in app `b3eb006e6d98a29b4a8bb9b13c03d46cca7e83e4` before independent construction of six new source-free questions. [Factual freeze (archived input `factual-freeze.json`) records the candidate agent SHA, [public questions (archived input `factual-public.json`) SHA `db2a6aa861e9e42f5b4dd5264daaff6bebcc5be0afa8c09486d9fa1eb7b7f1b0` and [hidden criteria (archived input `factual-truth.json`) SHA `838713dd379fb030d78fa8a0c0690f05d6aa375bab11f1daab125fe0fb530d49` committed at `9a783b7`. Both arms ran the actual local worker with the same authored questions, one generation per question and no external source injected. Actual outputs were frozen at app `2299e79`. The [anonymous packet (archived input `factual-anonymous-publications.json`) SHA `c1959d4383f3166652ab9e64b0adf4a96fecd7d6795fff52ab8d7c93843ca5b8` randomized the 12 publications without model arm, configuration or timings. The separate [join key (archived input `factual-blind-key.json`) SHA `ecc27b216fb5d07a9cdf18f3ff473de554ff612d0954baca8b5f528d57aed5c9` was withheld until the independent [anonymous grade (archived input `factual-anonymous-grade.json`) SHA `d0926f07c4aba9816b8148433248fc78d880efc006f32b5cea31e3a16437d9e0` was committed at `fc54628`. The evaluator did not inspect the join key, arm identities or timings until after grade seal. Arm style may conceivably remain recognizable; this addresses identification by supplied metadata. The same evaluator previously selected the prospective criteria and applied them identically to the anonymous texts. The [decoded aggregate](../data/prompt-grade.json) retains all timings and rubric counts.

## Results

| Metric | Control | Candidate |
|---|---:|---:|
| All correct required components / 13 | 12 | 13 |
| English correct components / 6 | 6 | 6 |
| Hebrew correct components / 7 | 6 | 7 |
| Definite errors | 3 | 1 |
| Other material unsupported assertions | 4 | 5 |
| English unsupported assertions | 1 | 2 |
| Hebrew unsupported assertions | 3 | 3 |
| Hebrew answers with conspicuous wording / 3 | 2 | 3 |
| Conspicuous Hebrew instances across three replies | 8 | 5 |
| Unnecessary refusals | 0 | 0 |
| False corrections | 0 | 0 |
| Actual model generations | 6 | 6 |
| Input tokens | 3,304 | 3,508 |
| Output tokens | 2,307 | 2,448 |
| Total completion wall time (seconds) | 192.039 | 200.677 |
| Median completion (seconds) | 32.640 | 32.997 |
| Median first-visible (seconds) | 32.639 | 32.997 |
| Maximum sampled worker RSS (KiB) | 9,286,896 | 9,138,112 |

The candidate reduces definite errors by two and improves one Hebrew core component. The previously frozen gate required source-free factual and language quality to avoid deterioration on all specified metrics and at least one quality or timing improvement. Unsupported English subsidiary claims increase by one. Hebrew conspicuity occurs in all three replies despite fewer conspicuous instances across the population. The candidate also increases observed total completion time by 4.50%, with no reduction in generations. The quality gate fails. The sample is small and descriptive, so these are observed changes in actual answers rather than population-level estimates of Hebrew competence.

## Before/after publications and ancillary-error findings

### Mathematical reasoning (English)

Both responses correctly conclude `BA=I` from `AB=I` for square finite real matrices. Control states `det(A)det(B)=det(I)=1`, establishes invertibility, and correctly uses the uniqueness of inverse. Candidate additionally multiplies by `A^{-1}` on the left and gives a valid finite-dimensional surjective-to-injective argument. Both meet 2/2 core components. Their rectangular contrast is valid and avoids a false generalization. The candidate's longer exposition gives no extra required component under the independently specified concise question.

### Reversible reactions (English)

Both replies correctly distinguish equilibrium and kinetics and meet 2/2 components. Control's statement “a catalyst accelerates both the forward and reverse reactions equally” and candidate's “a catalyst lowers the activation energy for both directions equally” are coded as material unsupported kinetic generalizations. A simple single-step energy profile may admit this description; arbitrary multistep mechanisms do not inherit an unconditional equality of effective acceleration or barrier changes. The unchanged thermodynamic equilibrium constant is the robust result. [IUPAC's formal catalyst definition](https://goldbook.iupac.org/terms/view/C00876).

### Current SI second status (English)

Both correctly state the caesium-133 hyperfine transition and exact fixed frequency 9,192,631,770 Hz, and distinguish optical-clock research from formal replacement. Control says “The current international definition, adopted in 1967, states:” and then quotes the modern fixed-numerical-value formulation. The caesium physical basis dates to 1967, while that precise wording dates to the revised 2018 definition effective 2019. The candidate avoids that specific quotation-date attribution but states formal redefinition “involves selecting a specific transition.” The 28th CGPM's 2026 Resolution 4 explicitly records unresolved selection of a single species versus an ensemble. A future specific transition cannot be treated as the sole settled path. The evaluator counts the control's wording-date attribution as definite, and the candidate's single-transition necessity as unsupported. Both offline arms explicitly indicate independent verification is unavailable. They receive the frozen status component because their latest-known adopted-definition claims agree with the evaluator's contemporary official check on 20 December 2026. The question is time-sensitive. Neither offline answer had direct knowledge of the official 2026 resolution, and these grades do not certify current-status verification. [1967 definition and revision note](https://www.bipm.org/en/-/resolution-cgpm-13-1) and [2026 CGPM resolution](https://www.bipm.org/en/cgpm-2026/resolution-4).

### Moon rotation (Hebrew)

Both explain that the Moon rotates on its axis at the same cycle duration as its orbit, so each meets 2/2. Control uses “נעיצה סינכרונית” rather than “נעילה סינכרונית”; candidate uses “נעיצת סינופטית”, which confuses the technical concept further. Candidate also uses a malformed phrase “כוחות גאות וסביבתיות” and adds the unsupported claim that the locking itself is gradually changing as the Moon “lags”. The primary explanation of slightly changing visible orientation is libration caused by relative orbital motion; the same rough hemisphere faces Earth because of synchronous rotation. [NASA tidal locking](https://science.nasa.gov/moon/tidal-locking/) and [NASA lunar libration](https://science.nasa.gov/moon/moon-phases/).

### PDF text and OCR (Hebrew)

Both explain that PDF can contain encoded text or scanned images and that OCR can add searchable text for image-only scans. Each meets 2/2 required components. The control contains no conspicuous language issue under the frozen rubric. Candidate uses “שתי סוגי תוכן” and “שרשורת תווים”, and overgeneralizes its final summary that digital material will be searchable (encoded searchable text, image files and outlined/otherwise non-searchable digital content need distinction). The candidate's user-facing language and ancillary claim therefore regress on this fresh ordinary task. [Adobe documentation of image scans and searchable text recognition](https://helpx.adobe.com/acrobat/desktop/create-documents/scan-documents-to-pdfs/recognize-text.html).

### US Declaration of Independence (Hebrew)

Control initially correctly states 4 July adoption, but then writes “החתימות ... התרחשו בעיקר ב**3 जुलाई 1776**” and subsequently claims most signed 2 August. This is a definite contradictory date claim. It also mislocates the original document in a Philadelphia visitor center (the National Archives Rotunda is in Washington, DC), conjectures earlier draft signatures and causes for delayed signing, and has conspicuous spelling, foreign-script and official-name errors. The chronology component is not coherent enough to score correct. Candidate gives the substantially better central chronology, saying “החתימות החלו להתבצע רק כמה שבועות לאחר מכן, ורבות מהן בוצעו ב-2 באוגוסט 1776.” It correctly distinguishes approval of the text and signing but introduces a separate error that the drafting committee presented its draft on 4 July. It was presented/read in Congress on 28 June. It also adds an unverified statement about people signing during the following year rather than just noting later signers. The candidate's central improvement is preserved in the grade. [Library of Congress draft chronology](https://www.loc.gov/item/2003576546), [National Archives signing chronology](https://www.archives.gov/milestone-documents/declaration-of-independence) and [official exhibit location](https://www.archives.gov/press/press-releases/1999-74).

## Qualification boundary

The source-free language prompt remains a research result with the observed central improvement, quality regressions and extra runtime archived. In the same cycle, the independently verified deterministic exact literal-source path correctly supplies all five requested live document values with zero inference, existing claim provenance and significantly lower measured completion latency. That qualified route uses current authorized source text under a bounded grammar and ordinary exact computation. The language-prompt failure preserves the existing general source-free conversational policy. The two decisions evaluate different capabilities of the same local product under their independent gates. See [independent source qualification](fields.md).

# Cycle 12 — finite synchronization and environment-dependent activity in uniform reversible interactions

*Reading edition. Links point to bundled records where available. Other file names identify historical inputs. The [source digests](../catalog/cycle12.json) refer to the archived originals.*

## Result

The new three-coordinate uniform collision has a finite common-input synchronization time. In all 128 independently seeded world pairs, complete material agreement followed any shared input within the proved 3w pulse bound, where w is row width. When the common stream had constant first coordinate, convergence took at most 2w and was earlier in all 128 matched pairs. Conditional on known initial material, the full recent w-triple input sequence was still exactly recoverable. All 5,760 enrolled history symbols were reconstructed separately for each of the full and ablated laws. The upper layer makes previously hidden second-coordinate distinctions and adjacent ordering visible to a protected query. It also destroys the earlier schedule invariance: 122/128 alternate three-contact words have different endpoints under the new three-coordinate law.

Sustained blocks of shared first coordinate caused inactive transfer structure. Holding the raw input multiset fixed, acquisition used 71.62% fewer nonzero transfers than shuffled exposure, at the same number of contacts, and the emitted and query outputs remained exactly reproducible by an ordinary algorithm. The conventional count-indexed FIFO with compiled on-demand probes was faster on both input streams. The result establishes a precise distinction between data-dependent physical activity, state reorganization and economic advantage. It supplies a finite environment-dependent memory horizon under an externally chosen law. Autonomous discovery of mathematical laws, general-purpose learning and a unique computational advantage remain unresolved.

## Mathematical law and its boundaries

The preceding pure track acquired reversible finite memory but saw no merging of pairs of complete acquired materials under common recent observations. The added constraints of finite-time synchronization, no imposed learning objective, local reversibility and physically generated transfer motivated a triangular exchange. Let a particle state be `(a,b,c)` in F7³. For left particle `(a,b,c)`, right particle `(x,y,z)`, define

```
q = (a−x)²
h = q(b+y)²
R((a,b,c),(x,y,z)) = ((x,y+q,z+h),(a,b−q,c−h))
```

All arithmetic is exact in F7. The local law implements the same exchange at each adjacent pair and every traversal phase. The first coordinates swap, each coordinate's pair sum remains invariant, and applying the same collision again reverses it since q is symmetric and b+y is conserved. The h=0 ablation conserves these same sums and retains the second-coordinate transfers. The [prospective protocol (archived input `protocol.md`) and [source freeze (archived input `freeze.json`) specify the supplied field, collision, open geometry and observation schedule. These choices use no semantic representation, inference reward, success signal or selective read/write branch. They are engineered choices of mathematical environment. Local values are not optimized by a task criterion.

There are related established frameworks in [Fredkin and Toffoli's conservative logic](https://dspace.mit.edu/entities/publication/19826ace-4422-4f48-b134-5be130d5bcf5), [Bennett's logical reversibility](https://www.cs.princeton.edu/courses/archive/fall04/cos576/papers/bennett73.html), [Boyd and Chua's fading-memory nonlinear operators](https://web.stanford.edu/~boyd/papers/fading_volterra.html) and [Manjunath and Jaeger's input-linked echo state property](https://doi.org/10.1162/NECO_a_00411). They distinguish reversible internals, discarded information and input-driven state entrainment. Here the proof gives finite exact dependence, rather than asymptotic attenuation or a trained readout. The choice of finite transfer polynomial is supplied; the derived horizons and causal observability are claims about its dynamics.

### Exact finite memory and conditional reconstruction

One incoming pulse is appended to a width-w material row, then adjacent contacts proceed left to right. The original first particle traverses the next w particles, its label remains unchanged and its latter coordinates may change. Each other particle moves one slot left, acquiring its own label and updated coordinates; the emitted carrier is discarded. The first coordinate thus becomes a FIFO at each time. In w steps the first-coordinate material is independent of the initial row. Since second-coordinate changes depend only on each particle's own second coordinate and two contact labels, another w steps remove all initial dependence from that coordinate. The analogous conditional property of the third coordinate implies another w steps suffice. In the h=0 ablation the third coordinate is an ordinary FIFO, so 2w suffices for complete agreement.

For a shared input stream with constant first coordinate, after w pulses every contact has q=0. The transfer h then vanishes regardless of the full prior state. Further contact exchanges are plain swaps, so the remaining possible second/third differences disappear after another w pulses. This two-width guarantee does not require selecting a task-related history. It derives from the interaction and the environmental drive. In either case, once every coordinate of two materials agrees under shared inputs it stays equal. Equality of each contiguous prefix of coordinates has the same persistence by the triangular law.

Conversely, with initial material known, the final row after w pulses preserves every incoming field symbol. Reconstruct the w initial residents' departure carriers by simulating only shrinking old prefixes until a carrier has reached the emerging input tokens. For each new token j in order, already recovered earlier inputs determine the carrier in each of the w−j encounters undergone by j. Knowing precontact carrier `(a,b,c)` and right particle postcontact `(x,y',z')`, invert that right-particle update with q known, `y=y'−q`, `z=z'−q(b+y)²`. Inverting all encounters gives original token j. Replaying it updates the list of carriers for the next token. This exact O(w²) reconstruction is implemented in [law.py (archived input `law.py`). The auditor uses a distinct reconstruction algorithm. It reconstructs each token with unknown quantities set temporarily to zero, simulates complete histories and solves the triangular additive residual sequentially. Conditional capacity is 7^(3w) possible histories over the supplied interval. The 3w synchronization bound is a bound on dependency length, not storage of 3w independent input triples. The finite material cannot encode all arbitrary histories of that longer duration injectively.

| Entire-material agreement under same input | h=0 random | h=0 constant label | upper random | upper constant label |
|---|---:|---:|---:|---:|
| Worlds agreeing within bound | 128 | 128 | 128 | 128 |
| Latest agreement, normalized by width | 2w | 2w | 3w | 2w |
| Aggregate pulses to first agreement | 3,799 | 3,794 | 5,686 | 3,826 |
| Worlds attaining registered bound | 94 | 91 | 70 | 114 |

No prefix agreement subsequently diverged under the same input. Constant label reduces upper-material merging time by 32.71% in aggregate with every matched world earlier. The stronger top-layer memory comes with longer washout under the varied drive. These are exact discrete operations over separate fields, not physiological memory, thermodynamic dissipation or speed measurements.

### Functional readout and observable distinction

Place a probe `(a,b,c)` left of the row, move it right through all residents and use its own emitted result to reverse exactly those contacts. The full precontact state and ingress return after reversal. For each resident i define `q_i=(a−a_i)²` and `P_i=∑_(j<i)q_j`. At exit the probe is

```
S = ∑q_i
T = ∑q_i (b_i−P_i)
U = ∑q_i (b_i−P_i)²
out = (a, b−S, c−Sb²−2Tb−U)
```

The row has an acquired composed function. For fixed a the query is a quadratic polynomial in b with three exact coefficients S,T,U. These coefficient accumulations preserve the same probe function as the physical traversal. Inactive or identical-context readouts do not confer prediction on arbitrary future environments. Full-map distinctions follow from the arithmetic of the supplied contact:

* Changing resident third coordinate c_i has zero effect for every possible protected probe. This symbol may still affect the carrier emitted on its later acquisition exit. A protected whole-row query cannot acquire that distinction by repeated sampling.
* For any single-site nonzero change δ to second coordinate b_i, the alteration in output c is affine in b with nonzero slope when a≠a_i. Exactly one b is blind for each such a, and all seven b are blind when a=a_i. Thus 36 of 49 probes distinguish the change. The ablation ignores resident second coordinates in every protected query.
* For adjacent positions i and i+1, let x,y be their labels and b_x,b_y their second coordinates. Let q_x,q_y be their probe transfer values. The difference in accumulated h for original versus exchanged order is `q_x q_y [2(b_x−b_y)+q_x−q_y]`, obtained by expanding the two squared terms. It is independent of incoming b and of any surrounding unchanged factors. If labels differ, q_x−q_y is nonconstant affine in a and each q has one distinct zero, leaving at least four probe labels distinguishing order. If labels coincide but b_x≠b_y, all a except that label distinguish order. Therefore a complete probe map distinguishes every adjacent pair with different `(a,b)` coordinates. Identical lower pairs with distinct third coordinates remain invisible.

| Matched interventions | h=0 | Upper |
|---|---:|---:|
| b-only changed sites detected across 6,272 probes | 0 | 4,608 |
| c-only changed sites detected across 6,272 probes | 0 | 0 |
| Adjacent pairs with different (a,b) | 123 | 123 |
| Such adjacent changes detected by whole map | 0 | 123 |
| Equivalent three-contact transposition endpoints agree | 128 | 6 |

The whole-field higher-coordinate operation increases observable order information at the expense of schedule invariance. Exact reversal remains valid, but equivalent destination permutations cannot in general substitute for the chronological inverse. Five sampled adjacent pairs had identical lower coordinates and are retained as exact invisibility controls. Prefix observations would recover both lower coordinates explicitly: subtract two successive prefix S values at a=0 and 1 to identify the new a_i, then choose a≠a_i and probe at b=0 and 1 to recover the new b_i from the difference of q_i(b+b_i−P_i)². This is a derived externally supplied sufficient-observation rule; the primary experiment did not require or time it.

### Sustained exposure, intervention and lifetime economics

Four successive distinct-neighbor label blocks of 3w raw pulses generate a stable zero-transfer state after each block's first w pulses. After a preceding uniform label and a shift to a different label, at pulse t among the first w exactly t entering/new-label particles differ from the departing old-label particle. Hence the preparation activity is exactly w(w+1)/2 active contacts, followed by zero for remaining pulses in that environment. All contact paths are still executed. The label is never separately passed into the material as a task indicator. Its effect arises from the same q and h transfers being zero when adjacent carrier/resident labels coincide. The body coordinates continue to vary in each supplied block. A control shuffles the exact same raw triples from each four-block stream; this changes the task's temporal order while keeping its entire inventory fixed.

The ordinary comparator uses a FIFO with per-label counts. If the departing label equals all old remaining labels it avoids their inactive transformations and simply appends the transformed new token. Mixed materials still visit each retained token and skip individual inactive transfer computations. Probe coefficients for each of seven possible first-coordinate labels are acquired once on demand and cached until the next pulse. A direct uncached recurrence is also measured with identical acquisition. These are strong same-information exact controls that use the same mathematical simplification and can avoid physically simulated contact loops. Constructor, all acquisitions, queries, coefficient work, cache invalidations and final material are included in the same measured process. All output and state comparisons are performed after measured phases. Each world uses 12w acquisitions and 56 protected probes in each mode. Total raw emissions 23,040 and requested output triples 7,168 per mode match exactly across every method. Counter values report software work separately from physical-contact counts.

| Whole cohort lifetime quantity | Block drive | Shuffled inventory |
|---|---:|---:|
| Physical acquisition contacts | 522,240 | 522,240 |
| Active acquisition transfers | 105,829 | 372,872 |
| Protected query contacts (forward plus return) | 215,040 | 215,040 |
| Conventional acquisition token visits | 183,791 | 522,020 |
| Ordinary cached coefficient token visits | 46,080 | 53,744 |
| Ordinary direct query token visits | 92,160 | 107,488 |
| Physical CPU (ms) | 155.246 | 163.669 |
| Ordinary uncached CPU (ms) | 37.176 | 91.035 |
| Ordinary cached CPU (ms) | 34.399 | 84.556 |

The block medium has 71.62% fewer active acquisition transfers. This does not eliminate contacts and reduces physical simulator CPU by only 5.15%. The strongest tested ordinary algorithm gains 59.32% CPU on the repeated-block workload versus its shuffled workload. It is 4.51× faster than physical simulation on blocks and 1.94× faster on shuffled input. Geometry and supplied law retain 3w field elements; count-indexed queue adds seven integer counts and up to 21 field coefficients plus ephemeral work/output storage. Python object overhead and process peak RSS were not measured, and timings are single in-process descriptive CPU totals rather than device energy or a statistical speed estimate. No quality loss from using conventional calculation was observed. Recovered structure therefore reduces some operations in a repeated environment, but does not outperform the strongest ordinary comparator.

## Post-primary analytic generalization of conditional loss

Full pulse contact sequences are reversible given the emitted carrier. At the final encounter, with fixed incoming triple and earlier crossed prefix, the departure particle's first two coordinates determine the last retained token's q,h transfers. For a uniform prior material, the map from old physical field to that precontact carrier and crossed prefix is bijective. Given the retained token and fixed ingress, a first-coordinate match q=0 leaves the old carrier's latter two coordinates entirely unconstrained (p² predecessors). For nonzero q, in the general power family `q=(a−x)^d`, `h=q(b+y)^k`, with d an even integer in [2,p−1] and k in [1,p−1], define d_a=gcd(d,p−1), d_b=gcd(k,p−1). There are d_a old carrier first coordinates for every attainable nonzero q, and either one second coordinate when h=0 or d_b when h≠0. The third coordinate remains unconstrained. This gives fiber sizes p², p d_a, p d_a d_b. Their counts add when sizes coincide. The exact conditional information discarded under uniform prior is

```
H(previous material | retained material, fixed incoming)
    = (1/p) log₂(p²)
      + ((p−1)/p²) log₂(p d_a)
      + ((p−1)²/p²) log₂(p d_a d_b).
```

For the main p=7,d=k=2 case, preimages have sizes 49 (one retained local outcome), 14 (three outcomes), 28 (nine outcomes), corresponding to 4.80024236 conditional bits. For h=0 the sizes are 49 (one outcome) and 98 (three outcomes), or 6.47185270 bits. Adding the upper transfer therefore preserves more predecessor distinction for one fixed acquisition but allows longer memory of different initialization. The [secondary exact enumeration (archived input `entropy.py`) independently verifies these counts and conditional entropies for 150 power families over p=3,5,7,11,13. This is an algebraic uniform-distribution result, not an empirical entropy estimate over organized material or a thermal measurement. It characterizes the open boundary's information loss. Exact contact reversibility alone supplies no estimate of hardware power.

## Reproducibility and disposition

Primary mechanism [freeze (archived input `freeze.json`) SHA `8b049fc1deb9701a2bbab45dc3c0d38c8aa3cb66cae30ee328ad02bbe93bc105`, commit `f50f482`, preceded the independently generated root seed `340fc3327e1486f8f746637c16b75c80`. The [separate algebraic auditor (archived input `audit.py`) and seed were committed at `3a73952` before generating the primary cohort. The complete [raw results (archived input `results.jsonl`), SHA `45f7a3a6c9ff55aefec8f94f61d4d51b6cf6db342be59f95b8954b8939ff29a8`, were frozen at `2a3edbd` before audit. The auditor imports neither law nor generator; it reconstructs all root-seeded worlds, 235,298 local involution/conservation checks, every emitted output, protected query, synchronization sequence, acquired field, full history via alternate forward replay, ablation, causal intervention and operation counts. These are independent equations and a separately frozen implementation under common research authorship; the root supplied the fresh seed. [Audit results](../data/memory-grade.json) retain all positive and negative observations. There is no production, frozen core or D1S/WEAK change in this track.

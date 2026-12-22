# Learning when to try exact computational prerequisites

The nonlinear and affine studies establish reusable representations and exact certificates for individual tasks. Here a sequence of tasks can match one of three acquired response templates, match none of them, or appear to match a template until its independent certificate fails. The experiment learns which previously acquired template to try, in what order, and when to stop trying and use full interpolation.

## Verified actions and routing

The learner first acquires three injective cubic response templates from 363 exact observations, using the preceding equal-response coordinate learner. Their target coordinates may be changed by unknown invertible affine maps. A template attempt performs inverse-response and adaptive rank-one acquisition. It returns a predictor only after matching the stable authority on all 28 points of the degree-six identity certificate. Every unmatched or rejected task computes ordinary degree-six interpolation on the same cached grid. No losing attempt causes the authority to recompute a previously observed point. The complete certificate continues to require 28 points per task, and the route selection never supplies evidence of correctness.

For three mutually exclusive possible template successes, let `p_i` be the current estimated success probability conditional on the templates still remaining, `c_i⁺` the cost of succeeding with template `i`, `c_i⁻` the cost of rejecting it, and `D` the direct cost. For a subset `S` the small dynamic program compares direct work with:

    V(S) = min(D, min_i[p_i c_i⁺ + (1−p_i)(c_i⁻ + V(S without i))]).

After a rejection the remaining probabilities are renormalized. This is exact for the declared exclusive-outcome and constant-cost model. The implementation checks the dynamic program against exhaustive ordered-subset enumeration over 64 independently generated cost vectors. A separate example has direct cost 100, both individual attempt costs 103.2, and the optimal two-attempt cost 98.6. It shows why rejecting both actions based on isolated cost can miss a profitable sequence. It makes no claim about estimated probabilities under unobserved changes.

The portfolio estimates relevance from verified prior attempts by context using discounted counts. Each context uses an opaque local workload label, not an identity of the correct law. Prior estimates are censored because untried templates contribute no successes and their raw ratios need a normalization for mutually exclusive outcomes. The predictor refreshes the small route every five context visits. It quantizes probability estimates downward and caches the optimal route for that bin. The ordinary comparisons use the same learned templates and current observations. They comprise an unconditional fixed-order attempt, a contextual frequency selector with one candidate, and a contextual cost-aware policy that conditions on rejections but decides one step at a time. Direct interpolation uses a precomputed exact grid compiled before the timing.

The primary adaptive arms force a rotating exploratory trial every seven context visits. Additional frequency and portfolio variants double that interval after failed probes, capped at 28 visits, and shorten it again after misses. Querying, eligibility checks, retrieval, policy compilation, rejection, exact fallback, held output evaluation, and feedback updates all occur inside the elapsed interval. For the cold totals, all template arms carry the 0.706 ms source acquisition cost. The two cost-aware planners and the backoff portfolio also carry the full 3.518 ms cost and 1,524 authority observations of a separate equal-access calibration. The common 1.726 ms compiled-grid setup is shared and reported separately. The 363 source observations come from earlier solved tasks and are counted as available experience. No latency is attributed to an unspecified external authority.

## Held workload and economics

The short panels run 432 tasks per seed. The coherent panel has a stable context-template association with 96% compatible tasks. The stationary panel includes both useful and often irrelevant contexts. The drifting panel changes their associations across six phases. The distractor panel has 92% unrelated or deliberately aliasing targets. The held long panel uses new seeds and 2,160 coherent tasks per seed. Seven rotated repetitions cover each panel. Every method matches all 186,624 held evaluations per repetition across the two short seeds and two long seeds. All methods spend 28 distinct authority calls per task.

| Short panel | Seed | Compiled direct | Context frequency | Context myopic | Portfolio | Portfolio with probe backoff |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Coherent | 189731 | 27.017 ms | 23.641 ms | 23.837 ms | 23.558 ms | 23.674 ms |
| Coherent | 294781 | 26.364 ms | 23.191 ms | 23.408 ms | 23.130 ms | 23.500 ms |
| Stationary | 189731 | 23.857 ms | 23.807 ms | 24.658 ms | 24.320 ms | 24.503 ms |
| Stationary | 294781 | 22.584 ms | 23.202 ms | 23.810 ms | 23.402 ms | 23.433 ms |
| Drifting | 189731 | 24.419 ms | 25.207 ms | 25.659 ms | 25.971 ms | 25.917 ms |
| Drifting | 294781 | 24.014 ms | 24.393 ms | 24.708 ms | 24.978 ms | 25.178 ms |
| Distractors | 189731 | 22.550 ms | 23.233 ms | 23.781 ms | 24.081 ms | 24.259 ms |
| Distractors | 294781 | 22.815 ms | 23.400 ms | 24.183 ms | 24.083 ms | 24.906 ms |

Short-panel medians are warm and include feedback. Neither coherent portfolio result repays its source acquisition and calibration in 432 tasks. On the distractor panel, trying all learned prerequisites unconditionally costs 32.133–32.927 ms versus 22.550–22.815 ms direct, despite the shared observations. Probe backoff does not establish a stable speed advantage over its matched variant.

| New coherent seed | Compiled direct | Fixed template order | Context frequency | Context myopic | Portfolio |
| --- | ---: | ---: | ---: | ---: | ---: |
| 282768 | 131.541 ms | 119.695 ms | 116.322 ms | 120.220 ms | 120.474 ms |
| 387818 | 132.448 ms | 119.273 ms | 114.802 ms | 120.445 ms | 119.337 ms |

These long-panel totals include exclusive cold expenses. The portfolio is behind at the recorded 360-task checkpoint in all 14 pairs, ahead in 12 of 14 pairs at 720, and ahead in all 14 at 1,080 and later. Contextual frequency is already ahead at 360 in all 14 pairs and finishes ahead of the portfolio on both seeds. The data establish an amortization point on coherent generated streams, while failing to show an advantage over the strongest conventional adaptive policy. Exactness survives all drift here because the observed scope is immutable for the duration of each degree-six certificate.

## Scope on the actual WEAK contact law

A separate control links the public Desktop 0.73.0 portable runtime and observes its first contact at the same exact scaled inputs used by the application adapter. The learned narrow law `3(d−a)/4` is exact on the linear branch. In 1,536 generated narrow contacts all 1,536 satisfy its exact slip guard. In 1,536 wide contacts, only 920 do. The remaining 616 use the conventional exact law. Using the linear rule without its guard makes all 616 wrong. The stock direct branch already computes that same boundary, so this control gives no reason to add a learned dispatch to the live contact. The pulse streams are generated and the application routing policy and language model are outside this run. [Native control](native-results.json)

## Offline replay

Keep the packet beside the previously published `nonlinear-coordinate` and `affine-coordinate` reproductions. Run `python3.11 -B evaluate.py --repeats 7 > local-results.json`. For the optional stock test, run the published nonlinear-coordinate native observer against the Desktop 0.73.0 vendor as documented there. Pass its observation file to `python3.11 -B native_control.py observations.txt` and compare with the recorded receipt. Geometry, decisions for fixed calibration, certificate counts, and exact outcomes are independently inspectable. Calibration and elapsed software measurements naturally vary with the machine. [Raw paired records](results.json)

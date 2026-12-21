# Independent review of the readiness decision

The review uses the declared unconditional joint masses, exact ready mass in each raw cell, and arbitrary readiness selection within those caps. A missed read acts on the first hidden state, and a timely read acts on the latest hidden state. The acquisition charge is fixed and is due on every bought read. This is an exact result for a two-state decision model.

## A deterministic optimum and its computation

Write `d_m` for the probability of action on a miss and `d_b` for action on timely cell `b`. Allow distinct action payoffs in each branch. When each branch orders its two relevant states from bad to good, the selected atoms with `(first good, latest bad)` and `(first bad, latest good)` have the smallest and largest readiness coefficients. The difference between the two middle coefficients is

```text
d_b (timely good payoff − timely bad payoff)
  − d_m (missed good payoff − missed bad payoff).
```

When the two positive payoff spans agree, the two middle coefficients exchange order only at `d_b=d_m`. Arbitrary payoff offsets have no effect on these orders. For each timely cell, thresholding all probabilities at one shared threshold preserves the order of its coefficients up to ties. A single cheapest readiness allocation for that cell therefore also minimizes the payoff of every thresholded deterministic policy. The worst payoff of the randomized policy equals the integral of worst payoffs of those deterministic policies. One of them attains at least this value. Because the immediate payoff is known, combining it with a buy strategy cannot exceed their larger guarantee.

This proof also applies to any finite number `k` of timely observation cells with independently constrained readiness. The deterministic decision need not enumerate `2^(k+1)` terminal policies. Fix the missed action bit, optimize the timely action bit separately in each cell, and add the results. Repeating with the other missed bit requires at most `4k` local payoff evaluations. Compare with immediate action and abstention. This is an equally informed conventional rule.

For a cell, let `p_GG, p_GB, p_BG, p_BB` be its caps, `P` their sum, `o` its ready mass, `g` the common positive payoff span, and `l_m, l_b` the bad-state payoffs on a miss and timely arrival. Put `B = l_m P + g(p_GG + p_GB)`. The following gross payoffs are exact, before deducting the acquisition charge:

| Miss action | Timely action | Worst gross payoff |
| --- | --- | --- |
| Abstain | Abstain | `0` |
| Abstain | Act | `l_b o + g max(0, o − p_GB − p_BB)` |
| Act | Abstain | `B − l_m o − g min(o, p_GG + p_GB)` |
| Act | Act | `B + (l_b − l_m)o + g[max(0, o − P + p_BG) − min(o, p_GB)]` |

These expressions exhaust bad or good class capacities as needed. In the last row the preference is to allocate readiness to `GB`, then to the diagonal, then to `BG`. No sorting is required. In the replay, small integral cells are checked by enumerating all feasible integral allocations and evaluating the full paid or missed reward directly. Their minimum is exact over the continuous box slice, whose extreme points are integral because any extreme point fixes all but at most one coordinate at a bound. The replay covers 30,375 cell, payoff and policy combinations, including payoff offsets and quarter-step randomized policies.

## Where randomization helps

Consider one raw cell of total mass one and ready mass `1/2`. Only the two diagonal hidden atoms occur, with cap `1/2` each. The missed and immediate payoffs are `+1/−1`, and the timely payoffs are `+3/−1`. A bought read costs `1/8`. The two extreme completion laws make either all good episodes or all bad episodes arrive on time. Their gross row payoffs are `(3d_b−d_m)/2` and `(d_m−d_b)/2`. Any law between them is a mixture.

All deterministic buy policies guarantee at most `−1/8` after the fee. Immediate action and abstention guarantee zero. When `d_m=1` and `d_b=1/2`, both completion laws give gross `1/4` and net `1/8`. The weighted average of the gross extreme payoffs with weights `1/4, 3/4` is `d_m/4`, bounding the worst gross payoff by `1/4`. The randomized policy therefore reaches the exact optimum. Different payoff spans matter even with just two hidden states.

## Independent witness and the cost of its labels

For the Cycle 80 witness with supplied reversal hazard and emission correlations `1/8` and price `1/128`, the closed-form gate confirms a worst guaranteed value of zero without labels. Keeping all ready raw counts fixed, the independently reconstructed baseline has nominal value `5/4096`, and changing the latest good-state share among timely raw `(−,−)` episodes to `11/20` gives nominal value zero even at zero price. An exact latest good-state aggregate in that cell certifies a value `5/4096` in the baseline. Its ready mass is `259/2048`. The required latest good-state mass is strictly above `314/4096`, while the baseline mass is `315/4096`. Complete latest-state labels on all timely cells still leave the missed payoff after a first raw negative in `[−13/64, 7/64]`.

Suppose the only new evidence is a fixed sample of iid trusted latest-state labels from the targeted timely cell. All other caps and ready counts are known exactly. There are feasible laws with label rates `p0=314/518` at break-even and `p1=315/518` in the baseline. To distinguish these two laws with both classification errors at most 5%, the log-sum inequality applied to the test decision gives

```text
N · KL(Bernoulli(p1) || Bernoulli(p0)) ≥ KL(Bernoulli(0.95) || Bernoulli(0.05)).
```

The left side is the total label divergence under iid sampling. The right side follows because the event that claims a positive payoff must have probability at least 0.95 under `p1` and at most 0.05 under `p0`. The exact ratio is strictly between 339,300 and 339,301. The replay certifies the rounding with rational enclosures of the logarithms. Thus at least **339,301 targeted labels** are necessary for this fixed-sample, label-only test. This is a lower bound for the stated pair of laws and error targets. Alternative verified structural evidence, other observation types and acquisition time are outside that count.

```sh
python3 -IBS independent.py | diff -u independent.txt -
shasum -a 256 -c record-81.1.sha256  # at the site root
```

The result does not establish an operational saving in an application. The model specifies the timing branches, label quality, and fee in reward units. Product qualification would require an actual timed operation, legally authorized labels, measured verification expense and comparison with the direct conventional gate.

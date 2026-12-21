# Robust deadline bounds with unknown readiness dependence

The hidden source flips at each contact with marginal probability `h`. Given a hidden sign, its raw sign has correlation `ρ=1/8` with independent observation noise. Acting on the latest negative state earns `+2` when correct and `−3` otherwise. A first sign is supplied. A requested second read comes before the deadline with measured probability `q`. The charge `c≥0` is paid on an attempted read, including a failed attempt. When the read fails, the decision is graded against the first state. Policies can abstain at any stage and see whether a requested read arrived. The probabilities in this analysis are exact inputs. A sample estimate of a completion rate requires its own uncertainty accounting.

## Readiness may depend on the reversal indicator

Let `r` be `P(ready and reversal)`. Knowing only `h` and `q` restricts `r` to the exact interval

```text
[max(0,h+q−1), min(h,q)].
```

The reversal draw is independent of the first hidden state, so readiness conditional solely on that draw leaves the first-state posterior unchanged. When `q>0`, conditioning on timely arrival changes the reversal probability for the second contact to `h′=r/q` and leaves the first state unbiased before its read. In particular `k′=1−2r/q` is persistence **among timely contacts**, while `k=1−2h` uses all potential contacts. The first-state decision has negative expected payoff on either sign and abstains, including after a missed read.

For timely observations `a,b∈{−1,+1}`, conditional on arrival the signed joint contribution from acting is

```text
−[1+(ab k′)/64 + (5/8)(k′a+b)]/8.
```

After a first negative, a timely positive has a strictly negative contribution, and the two-negative cell is `(39k′−24)/512`. Multiplying by `q` and conditioning on the equally likely first negative gives gross benefit `(15q−78r)_+/256`. The least-favorable `r` is `min(h,q)`. The decision maker can use one ordinary action rule throughout this uncertainty set: attempt only if the least-favorable gross benefit exceeds the charge, and act only on a timely second negative. Thus its robust conditional net value after a first negative is exactly

```text
[(15q−78h)_+/256 − c]_+.
```

If `q≤h` the proposed positive part is zero, just as it is when retaining `min(h,q)` explicitly. If `q=0`, there is no arrival branch and no gross value. At `h=0`, the conditional gross benefit is `15q/256`. At `q=1`, `r=h` is known. At `h=1/2` no action is guaranteed to pay from either first sign. For `h>1/2` the useful first sign may instead be positive and its symmetrical gross bound is `(15q−78(1−h))_+/256`, obtained by reflecting the first latent and raw signs. In particular at `h=1` the positive first sign gives `15q/256`.

The wait policy can be compared ex ante. After a first positive, the only timely cell that can pay is `+-`, with contribution `(-39k′−24)/512`. A timely hazard in `[5/26,21/26]` makes every cell unprofitable. For `0≤h≤1/2`, either the feasible interval of timely hazards intersects this neutral interval, giving zero guaranteed overall value, or its maximum is below `5/26`. In the latter case that maximum is feasible, makes the first positive unprofitable, and yields exactly half the optimum conditional net value because the first negative occurs with probability `1/2`. The symmetric reasoning covers `h>1/2`. An equally informed conventional threshold policy attains the bound. A learned module or physical information channel is unnecessary in this comparison.

## State-dependent readiness can defeat the bound

This comparison permits readiness to depend on the first hidden state as well as reversal. Equal observed completion rates conditional on the first raw sign do not rule it out. At `h=1/8`, `q=3/4`, take the following completion rule.

| First hidden state | Ready on reversal | Ready on persistence |
| --- | ---: | ---: |
| Negative | `1` | `5/7` |
| Positive | `0` | `6/7` |

Both rows give completion probability `3/4`. Thus the first raw signs have the same completion rates and the first-state posterior is unchanged by any readiness flag. The phase-timed joint payoff cells conditional on arrival, in the order `--`, `-+`, `+-`, `++`, are `−87/1024`, `−249/1024`, `−217/1024`, `−1157/3072`. All four actions lose. Even free reads and a free perfect readiness flag earn zero. At `c=1/256`, the reversal-only guarantee would have given `1/1024` per episode. The measured flip rate among timely cases is just `1/12`. That rate alone does not recover a conditional symmetric source because timely selection biases the second state.

In fact, within this enlarged model, equal completion rates given both first raw signs imply equal completion rates given the two first hidden signs. This follows because the binary emission matrix has full rank at `ρ=1/8`. Define `r_−` and `r_+` as the probabilities of timely reversal given the negative or positive first hidden sign. Both range independently over the same interval `[lo,hi]=[max(0,h+q−1),min(h,q)]`. Increasing `r_−` decreases every timely payoff cell because it replaces a positive reward by a negative one; increasing `r_+` increases every cell. The same adverse choice `r_−=hi`, `r_+=lo` therefore minimizes every cell. For `h≤1/2` the only possibly profitable cell in this worst model is `--`. Its conditional gross bound is `(15q−351hi+273lo)_+/256`. Subtract the prepaid charge and take the positive part for the optimal conditional net value. These guarantees apply to the stated source and observation model and describe stochastic decision reward, with no measured software or physical timing cost.

```sh
python3 -IBS replay.py | diff -u check.txt -
```

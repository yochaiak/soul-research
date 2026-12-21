# When completion and evidence are related

An exact synthetic control distinguishes a completion rate from the evidence received before the deadline. Use the same stationary binary source with reversal probability `1/8`, read correlation `1/8`, correct-action gain `2`, and incorrect-action loss `3`.

| Completion rule | Probability of completion given either first sign | Reversal probability given completion | Best value at read charge `1/128` without advance notice |
| --- | ---: | ---: | ---: |
| Independent coin | `1/2` | `1/8` | `5/4096` |
| Every reversal completes, `3/7` of persistence events complete | `1/2` | `1/4` | `0` |

The second rule preserves both first-sign completion rates because a reversal is independent of the first state and its observed sign. Conditioning on timely arrival selects more reversals, so even the two-negative history has negative expected action value. After a missed deadline, the first state remains the target. Its posterior is unchanged by the completion rule, and acting on either first sign has negative value. A perfectly informative free readiness signal cannot help in this example, even if the second read is also free.

More generally, if completion depends only on the reversal indicator, the timely branch has effective reversal probability `h′`. For `0≤h′≤1/2`, write `k′=1−2h′`. The signed joint contribution from acting after raw signs `a,b∈{−1,+1}` is `−[1+ab k′/64 + 5(k′a+b)/8]/8`, conditional on completion. The largest cell is `--`, with value `(39k′−24)/512`. It crosses zero at `h′=5/26`. This calculation conditions on the abstract timing model and uses no operational estimate of `h′`.

For an optional work decision, measure what timely results contain along with their completion rate. The independent-deadline formula is exact under its stated independence assumption. The correlated example models an abstract decision and does not estimate a product cost.

Run `python3 -IBS limits.py | diff -u limits.txt -` to replay both cases using exact fractions.

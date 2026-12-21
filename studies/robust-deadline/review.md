# Independent check of the readiness guarantees

The verifier reconstructs the joint experiment from the two hidden signs, the two noisy signs and the ready event. Every policy can act or abstain immediately, or buy the second read and independently choose its actions after a miss, a timely negative and a timely positive. With ten choices after each first sign, the replay checks 100 deterministic policies per model. It covers 360 exact hazard, completion and price panels.

For reversal-only readiness, the reachable timely reversal mass is the interval `[max(0,h+q−1),min(h,q)]`. A fixed policy's value is affine in that mass. The closest feasible point to `q/2` gives a common upper bound and the sign-specific minimax decision attains it. At `h≤1/2` the gross bound after a first negative is `(15q−78h)_+/256`; for `h≥1/2` the reflected expression uses `1−h` and a first positive. Subtract the attempt fee, take the positive part and multiply by one half for value per episode. At zero arrival one skips. At zero hazard the gross bound is `15q/256` for a first negative; at unit hazard the reflected branch has that bound.

For readiness that depends on the first hidden state and reversal, assume it is conditionally independent of raw observations given those hidden variables. Equal arrival rates after both first signs then imply equal rates after both initial hidden states because the emission matrix is invertible. Within that class the two timely-reversal masses vary over the same interval independently. Taking the negative-first-state mass to its upper endpoint and the positive-first-state mass to its lower endpoint reduces every timely act contribution, and leaves the missed and immediate-act values unchanged. This one feasible law bounds randomized policies too. Exact replay checks its maximum and the corresponding attained policy, including degenerate endpoints.

## A separate boundary when readiness can see the raw sign

Take `h=1/64`, `q=1/2`, and prepaid charge `c=1/512`. Make readiness independent of reversal given the first hidden and raw signs, with the following probabilities.

| First raw sign | Ready if first hidden sign is negative | Ready if first hidden sign is positive |
| --- | ---: | ---: |
| Negative | 17/36 | 15/28 |
| Positive | 1/2 | 1/2 |

Both first raw signs still have completion probability one half. After a first negative, a miss makes the first state's negative posterior `19/32`, below the action threshold `3/5`. After arrival, the first-state negative posterior is `17/32`; the reversal step makes the second state's pre-read posterior `543/1024`. This is below the pre-read threshold `7/13` for a second negative to justify acting. The best timely posterior is only `4887/8254`. After a first positive, neither a miss nor either timely observation justifies acting. Even a free read earns zero.

At these same marginals and price, reversal-only readiness gives `185/16384` per episode and the state/reversal class gives `97/32768`. Conditional independence from the raw sign is therefore substantive. A measured completion rate split by first raw sign does not establish it. The example uses a two-contact model and exact hypothetical payoffs.

Run `python3 -IBS independent.py | diff -u independent.txt -` for the replay.

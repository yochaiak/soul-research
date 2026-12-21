# Independent Cycle 80 checks

## Which counts identify a payoff

The verifier enumerates the hidden signs, both raw signs and their readiness. Direct two-by-two solves invert the known binary channel within groups. For a timely payoff, group by the observed first sign and invert the latest channel for the hidden second sign. This works at zero first-channel correlation if the latest channel retains its known law conditional on its hidden state, the first raw sign and timely arrival. Inverting the first channel separately identifies the full timely hidden pair under conditionally independent emissions. A missed decision is instead evaluated on the first hidden state. Its payoff needs a calibrated first channel conditional on a miss, or other first-state evidence.

When readiness uses only the two raw signs and the full unconditional joint law is known, the observed timely mass divided by the unconditional raw cell mass gives the readiness rate in that cell. Timely payoffs use the unconditional hidden posterior given both raw signs. For missed payoffs, sum the unconditional first-state reward weighted by each unobserved second raw sign and by that cell's inferred miss probability. This identifies both payoff sets, including cells of zero mass, which contribute zero without any ratio. The nonidentification witness leaves this narrower model by allowing readiness to also depend on the latest hidden sign.

The exact witness reproduces optimal value `5/4096` versus zero at charge `1/128`. Each of the four timely observation masses and both missed masses agree. The altered readiness changes the sign of the useful timely action while keeping all missed actions unfavorable. It therefore also invalidates a full decision based only on the matched observation masses under this broader selection mechanism.

## Necessary sample counts for the two specific contrasts

The two-law experiments start with independent fair hidden signs, timely probability `q=1/2` and observation correlations `rho0=rho1=1/8`. A readiness tilt of magnitude `1/2` toward either sign of the hidden interaction yields an observed timely tilt of magnitude `z=1/128`. Tilting only the latest hidden sign instead gives `z=1/16`. The four timely masses occur in pairs of `q(1+z)/4` and `q(1-z)/4`, with values exchanged across the laws. The missed outcomes have identical masses under both laws.

Distinguishing both laws with at least 75% probability of correct selection requires total variation at least `1/2`. For `n` independent episodes the KL divergence is `n q z log((1+z)/(1-z))`. Pinsker's inequality and a rational upper bound on the logarithm give necessary counts of **8,192 for the interaction pair and 128 for the latest-bias pair**.

The same witnesses admit a stronger affinity bound. The per-episode affinity is `A = 1-q+q sqrt(1-z²)`. Cauchy–Schwarz gives total variation at most `sqrt(1-A^(2n))` for the product experiments. Hence `A^(2n) ≤ 3/4`, or `n ≥ log(4/3) / (-2 log A)`. The verifier bounds the square root below using rational reciprocal bounds tightened by an arithmetic mean. The first three positive terms of `2 atanh(1/7)` bound `log(4/3)` below. Writing `A ≥ 1-v`, the series gives `-log A ≤ v + v²/(2(1-v))`. The resulting integer necessary counts are **9,427 for the interaction pair and 148 for the latest-bias pair**. These bounds concern discrimination of the specified pairs with independent episodes. They give neither sufficient sample sizes nor a bound on the cost of arbitrary application decisions.

```sh
python3 -IBS independent.py | diff -u independent.txt -
shasum -a 256 -c SHA256SUMS
```

# Timing and the price of a second contact

An uncertain deadline creates two separate costs for the Cycle 76 two-contact decision. A conditional second read can pay for itself at a price that an unconditional second read cannot. An untagged one-bit decision loses the entire gross advantage unless a second read arrives more than 64/71 of the time, even when the reads are free. Both results are reproducible by conventional policies given the same information.

## Model

The unbiased hidden sign is stationary and reverses with probability 1/8 per contact. A raw sign has mean 1/8 times the contemporaneous hidden sign, with independent emission noise. Acting on the current negative regime pays +2 if correct and −3 if incorrect. Abstaining pays zero. One initial sign is provided. A second sign is available before publication with probability `q`, independently of the hidden state and raw signs. If the second contact cannot arrive, the outcome is graded against the first contact's state. A separate deadline draw is not itself evidence of either hidden sign.

There are two experiments. In the first, a request is optional, and the controller can tell whether the requested read completed. In the second, free observations arrive automatically and the endpoint decoder cannot tell whether it just received the bit from one contact or two. Only the updated bit reaches that decoder. The experiments distinguish information from the primitive clock, and charge a read only in the priced experiment.

The exact first-contact joint payoff contribution from acting after a raw negative is `−3/32`. A raw positive gives `−13/32`. The exact terminal joint payoff contributions after two raw signs are

| First sign | Second sign | Contribution from acting |
| --- | --- | ---: |
| − | − | 21/2048 |
| − | + | −293/2048 |
| + | − | −213/2048 |
| + | + | −539/2048 |

These contributions already include each history's probability. All first-contact decisions abstain. Given a first negative, only a second negative can justify acting, and the conditional gross value of a successful second read is `B=21/1024`. Given a first positive, the value is zero.

## A charged read and a charged availability check

A second-read attempt incurs total nonrefundable modeled charge `c`, regardless of completion. Conditioned on the first negative, attempting has value `qB−c`; otherwise it is uneconomical. With a known success probability and no advance notice of whether a particular attempt will complete, the exact optimum is

```text
Sequential gate          V = max(0, qB−c)/2
Best fixed count         V = max(0, qB/2−c)
```

The first negative has probability 1/2. The fixed plan commits before that sign and can still choose the optimal action after the second observation. In the strict window `qB/2<c<qB` the ordinary conditional stopping rule earns a gain while the strongest fixed-count plan abstains. The conditional result comes from a conventional two-stage Bayesian decision and is attainable without a learned or material state rule.

Suppose a separate perfectly informative readiness check costs `d` up front. This check reports whether a requested read could arrive on the current path. It can be bought after the first sign but delays no action and provides no source information. Given the first negative, the three options have value

```text
abstain    0
try blind  qB−c
ask        q·max(0,B−c)−d
```

All processing cost for the readiness check is included in `d`. It offers strict incremental benefit over the best blind choice precisely when `d<min((1−q)c,q(B−c))` within `0<c<B`. A ready contact and a blind attempt use the same read charge. If a deployment charges only completed reads, the blind branch pays `qc`; this particular readiness check cannot improve net value because it saves no cost or delay. If the initial sign also needs purchase at a cost (c_0), subtract (c_0) from the total value and take the maximum with zero. A single purchased sign cannot authorize the modeled act.

At `q=3/4`, `c=3/256` and `d=1/512`, the fully optimized tagged approach earns `19/8192` modeled units. Removing advance notice while retaining the observed result of any attempted read earns `15/8192`. The best fixed count earns zero. These gains already include failed second-read charges and all specified readiness costs.

## Removing the publication phase tag

Now let the two raw observations arrive automatically, with probability `q` of the deadline falling after the second one, and charge nothing. A single-bit decoder does not see any phase marker. It uses the same map from its updated bit to act or abstain at either possible deadline. The two updates may use different kernels, but their only memory of the first raw sign is that bit. Even this stronger class than a time-homogeneous update has optimum

```text
free and tagged     q·21/2048
free and untagged   max(0,(213q−192)/2048)
```

Proof. It suffices to consider a deterministic decoder, since for any updater the expected terminal payoff is linear in the decoder's act probabilities. Always acting has negative value and always withholding has zero. Relabel the state on which the decoder acts as active. Let `r_−,r_+` be the probabilities of ending the first contact active on negative and positive signs. Let `v,u` be the probabilities of ending the second contact active after a raw negative, starting from active and inactive respectively. Contributions from second positive signs are nonpositive. In units of 1/2048, the late payoff is therefore at most

```text
v(21r_−−213r_+) + u[21(1−r_−)−213(1−r_+)].
```

The first term is at most `21r_−`. The second is at most `21r_+`, using `21(1−r_−)−213(1−r_+)≤21r_+`. The late payoff is also bounded by the complete-information optimum 21. The early payoff is `−192r_−−832r_+`, bounded by `−192(r_−+r_+)`. With `x=r_−+r_+`, optimize `21q·min(1,x)−192(1−q)x` over `0≤x≤2`. At `x=0`, abstention attains zero. At `x=1`, keeping active only if every observed sign was negative attains the other branch. This map is time homogeneous and starts in the active state. The only beneficial two-contact decision is therefore overwhelmed by the early error when `q≤64/71`. The ordinary tagged decoder can abstain after one sample and act only on two negatives, so its gross benefit is positive whenever `q>0`.

The verification enumerates all 64 vertex controllers of the untagged relaxation. Given a deterministic terminal decoder, the payoff is multilinear in the two first-contact and four second-contact transition probabilities, so a maximum occurs at a vertex. This confirms the analytic bound at 89 deadline settings. A separate enumeration checks all legal first-contact request modes and terminal actions for 84 priced tagged panels.

## Relationship to application work

In the archived seven-question SOULDEX catalog fixture, verified exact metadata reuse avoided six fresh schema worker launches after reopening. The measured catalog route checks the current grant, source version and cancellation before returning a cache receipt. If it cannot obtain a valid receipt, worker admission and a fresh authorized inspection remain distinct operations. These are real occasions where the availability and cost of more evidence depend on a completion event.

The binary stochastic model is a decision about optional work and abstention. It provides no permission to skip any checks, use an expired proof, or judge current authorization from a prior. The measured archive does not record an independent Bernoulli deadline, calibrated read payoffs, or a paid readiness oracle. An application follow-up would require timing actual completed and cancelled optional work, the cost and accuracy of any availability check, the direct ordinary fallback, and publication correctness under the same exact verification. No estimate from this model is a product latency, memory, energy or financial saving. Neither a learned SOUL law nor a language model was involved.

```sh
python3 -IBS verify.py | diff -u check.txt -
```

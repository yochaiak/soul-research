# Exact task observability from retained state

A retained difference can survive indefinitely while remaining invisible to
every permitted read. When sensing is selective, choosing the next read after
seeing the previous result can reduce worst-case read cost without changing the
exact answer. The [frozen protocol](PROTOCOL.md) specifies the model and controls.
This study isolates a question suggested by two earlier SOUL replays. Material
persistence survived a read in the selected D1S archive pairs. In the
changing-scope replay, multiple bindings sometimes remained consistent with the
entire visible window. [D1S receipt](https://github.com/yochaiak/soul-research/issues/49) ·
[Changing-scope receipt](https://github.com/yochaiak/soul-research/issues/48)

## Model and proof

The finite state space is \(X\) with identity evolution within the agreed
epoch. A finite catalog of readouts \(q_i:X\to O_i\) is jointly available.
Each readout is deterministic, has a fixed positive cost \(c_i\), and leaves
the state unchanged. A transcript induces the set
\(S\subseteq X\) of consistent states. The target is a declared function
\(f:X\to Y\), evaluated at the end of that epoch. The state family, readouts,
target, transition and costs are supplied. The only unknown is the current
state.

An exact response is available at a particular nonempty transcript exactly
when \(f\) is constant on \(S\). An empty transcript support is inconsistent.
Across all states, some policy always returns the exact target if and only if
every pair with unequal targets differs on at least one available readout.
If a pair agrees on all readouts, every adaptive policy sees the same transcript
on that pair by induction. In the other direction, reading all columns
partitions the states into target-constant blocks. This argument assumes the
readouts can all be applied in the same epoch.

For nonempty \(S\) with more than one target value, the optimal worst-case
remaining cost is
`C(S) = min_i [c_i + max_o C({x in S : q_i(x) = o})]`.
The minimum considers only reads that split \(S\). The maximum ranges over
nonempty branches. Cost is zero on target-constant sets and infinity when no
splitting continuation succeeds. Every first read incurs its cost and must
handle its worst reachable outcome. Conversely, choosing the minimizing first
read and optimal continuations attains that bound. Every recursive branch
strictly reduces the candidate set. A fixed readout set suffices exactly when
it separates all pairs with different targets.

## Separating and adverse examples

Let the persistent state contain an address \(a\) of \(b\) bits and an
independent value bit \(z_j\) for each of \(2^b\) addresses. The target is
\(z_a\). The allowed reads are the individual coordinates. Passive views
always display the same value. The adaptive observer reads the address and
then the selected bit, costing \(b+1\). Along a transcript on which all
observed data bits are zero, a policy that read \(j\) address bits must still
have read all \(2^{b-j}\) candidate data bits before claiming zero. Otherwise
a candidate can point to an unseen one. Since \(j+2^{b-j}\ge b+1\), the
adaptive strategy attains the worst-case minimum. Every data bit and address
bit can change the target when flipped alone for an appropriate state.
A fixed reader therefore needs all \(b+2^b\) coordinates.

Removing a selected data sensor leaves reachable opposite-target states with
identical read histories. Repeated passive views never resolve the pair.
Parity of five independent bits requires all five reads in either strategy.
An extra control suggested during independent review starts with address zero,
then changes the state to address one with data values zero and one. Reading
the old address followed by the current zero value yields a coherent
stationary transcript predicting zero. The actual new target is one. A valid
epoch is an external requirement for an exact guarantee.

Four-state exhaustive enumeration matched the recurrence and literal partition
refinement in all 2,048 cases, including 290 with no exact policy, 1,734 ties
and 24 strict adaptive improvements. Address sizes 1, 2 and 3 cost 2 vs 3,
3 vs 6, and 4 vs 11 adaptive vs fixed reads. The independent SOUL physics
reviewer used separate shallow tree templates over ordered Boolean readout
tables. Its four-state, three-readout class had 65,536 instances with 20,944
refusals, 43,440 ties and 1,152 improvements. The two censuses use different
enumerations.

## Replay

Run in this directory with Python 3.9 or newer. Both programs use the standard
library and print deterministic receipts.

```sh
python3 -IBS replay.py | diff -u check.txt -
python3 -IBS independent.py | diff -u independent.txt -
```

## Scope and follow-up

The exact cost recurrence belongs to conventional discrete function evaluation.
The SOUL contribution here is a scoped test connecting retained state, available
observations and refusal. A conventional observer with equal evidence attains
the same bound. The read count excludes planning, preparation, time, memory and
sensing costs. The examples are designed finite systems. They establish no
advantage over equally informed methods and provide no measurements on native
D1S, naturally occurring systems or a product. [Discrete function evaluation](https://proceedings.mlr.press/v32/cicalese14.html) ·
[Earlier SOUL cell acquisition](../budgeted-cell-acquisition/) ·
[Earlier SOUL active identification](../soul-active-identification/)

A receiver can reuse a prediction only while the current source and authorized
readout scope support the same target result. Revocation may remove the sole
distinguishing readout. Before proposing an Engine interface, test exact
witnesses inside a verified epoch on a held, independently observed system
and charge all costs against a conventional observer. [Held follow-up](https://github.com/yochaiak/soul-research/issues/85)

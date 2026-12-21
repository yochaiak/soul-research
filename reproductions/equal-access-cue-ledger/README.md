# Equal observation and idle costs for a local cue

Run the finite model offline with Python 3.9 or later from this directory.

```sh
python3 -IBS replay.py | diff -u expected.txt -
```

This synthetic regrade uses Cycle 56's public eight-bit bank, one retained bit and 64-hop one-way distance. The matched replacement follows Cycle 54's distinction between unchanged marginals and changed joint predictions. The calculation concerns the fixture documented here. The source for both summaries is the public journal revision `082f297a7c85487b8f709f20df37948de50a52a2`. [Cycle 54](https://yochaiak.github.io/soul-research/updates.html#cycle-54) · [Cycle 56](https://yochaiak.github.io/soul-research/updates.html#cycle-56) · [Pinned journal](https://github.com/yochaiak/soul-research/blob/082f297a7c85487b8f709f20df37948de50a52a2/updates.html)

## Trial and permitted observations

Initialize the far bank with eight fair independent bits. The bank stays fixed for the trial. A local slot can receive one bit before the query address is known. Send a request for address 0 down the 64-hop corridor and send its response back. Prepare an independent fair reference sign in all prepared arms. Write the retrieved value in the cue arm and the reference sign in the replacement arm. The transport, source read and local write are common to both. Assume the corridor is the only route to the current source. Each outbound request and inbound response uses the full corridor.

Wait four ticks. The clean hold uses an identity interaction at each tick. The noisy hold applies a local bit flip with independent probability 1/4 each tick. For a fixed environment history each operation is reversible. The hidden-noise arm withholds the environment history. A separate audited arm admits one flag reporting whether the cue had zero flips during the entire interval. Both observers in that arm receive the same flag, and both cue and replacement controls pay for its maintenance.

Now draw one address uniformly, independently of the bank and hold history. The exact local decision uses only the address, current cue and, in the audited arm, the flag. The fixture and mode are public. The observer gets no remote values, source label, previously recorded bank, or idle history. If the same allowed record can arise with either target value, the observer takes an authorized round trip and reads the requested bit. The conventional comparison checks the possible targets for each allowed record by literal enumeration. The cue rule uses a fixed local implication and takes exactly the same decision on every record. An ordinary implementation can use that same implication directly.

The fresh comparison stays idle through the preparation window and the four-tick hold, then makes one round trip at the same query time. This comparison receives no cue because it pays no cue preparation or hold cost. Its one-query end-to-end cost provides a practical baseline alongside the two observers with identical current records.

## Exact calculation

The replay enumerates all 256 source banks, both reference signs, all eight query addresses and all 16 flip schedules for the noisy hold, using integer weights. It grades the cue rule against the support of each observed record before the remote read. Exact accuracy is 1 in every arm. The complete allowed-record distribution is identical for the matched cue and replacement runs, even with the audit flag. The deliberately unchecked shortcut in the output always trusts the local cue at address 0. It exposes the cost of answering without evidence of current validity.

| Transfer and hold | Exact answers without a query round trip | Mean query hops | Mean hops including preparation |
| --- | ---: | ---: | ---: |
| Clean cue | 1/8 | 112 | 240 |
| Clean fair replacement | 0 | 128 | 256 |
| Hidden noise, cue or fair replacement | 0 | 128 | 256 |
| Audited noise, cue | 81/2048 | 1967/16 | 4015/16 |
| Audited noise, fair replacement | 0 | 128 | 256 |
| Fresh execution with no prefetch | 0 | 128 | 128 |

The 112-hop clean result is optimal after preparation in this information model. Let X be the independent bank bits and C any one-bit retained record. The sum of the individual mutual informations I(Xᵢ; C) is at most I(X; C), which is at most 1 bit. A coordinate can be certified for a particular cue value only if its conditional entropy is zero there. Accordingly, its certification probability is at most I(Xᵢ; C). The uniform address has exact local coverage at most 1/8, attained by retaining address 0. Multiplying the remaining 7/8 by 128 gives 112 expected hops.

Under four noisy hidden ticks the cue still agrees with its source with probability `(1 + (1 - 2/4)^4) / 2 = 17/32`. Fair independent replacement preserves the two sign marginals and reduces agreement to 1/2. As soon as both flip parities have positive probability and remain hidden, every possible cue can arise from either source bit. Exact local coverage drops to zero, even for arbitrarily small positive noise. The unchecked shortcut scores only 241/256 across the eight addresses in the specified noisy arm. With the extra trusted flag, the original bit is certified on the untouched event, with probability `(3/4)^4 = 81/256`. The probability of both an untouched cue and address 0 is 81/2048. With at least two noisy ticks, a reported touch can still correspond to either parity.

## Operation ledger and limits

| Operation | Each prepared arm | Fresh without prefetch |
| --- | --- | --- |
| Initialize far-source bits | 8 | 8 |
| Prepare fair reference bit | 1 | 0 |
| Prefetch round trips and source reads | 1 each | 0 |
| Local cue writes, reads and terminal clears | 1 each | 0 |
| Elapsed idle ticks | 4 | 4 |
| Scheduled resident hold steps | 4 | 0 |
| Expected flip events, with noisy hold | 1 | 0 |
| Extra audit flag initialization, read and clear | 1 each in audited arms | 0 |
| Extra audit flag updates | 4 in audited arms | 0 |
| Address records read and answers emitted | 1 each | 1 each |
| Query round trips and source reads | 1 each on fallback | 1 each |

The declared observation snapshot charges one local cue read in each prepared trial. An address-first implementation can skip that read on the other seven addresses in both exact observers. The output keeps hops and source reads separate. A flip event is a subtype of a hold step. Each source read occurs during its corresponding round trip and has its own count. Circuit work for random source generation, controller execution, signal coupling, detector readout, and audit instrumentation is unpriced. The units are modeled link traversals, logical reads and stipulated local state operations. The experiment has no measurement of device latency, power, energy, or physical memory. The 240-hop clean result therefore describes the one-query model including prefetch. A source prepared elsewhere for free, a query address supplied early, or an authorized resident already retained for another task changes the bound's application to total work.

The fixture is newly written synthetic research material. It contains no production records and needs no model runtime. The replay uses AGPL-3.0-only. [Project rights](../../RIGHTS.md)

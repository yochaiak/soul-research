# A late timing choice separates four-state replay from passive memory

A stationary three-bit material needs six hidden states to match a four-read protocol when the future timing choice arrives after a common cut and earlier timings must be retained in the modeled state. If the scoring apparatus supplies the old timing back to the model for free, four stored pair labels suffice. A five-read protocol uses a fixed past schedule and still needs six hidden states, even if the full past timetable is freely available. Both conclusions cover time- and schedule-dependent controllers under the stated input boundary.

## Material and observation

The three bits are a memory bit `m` and two identical sensor bits. Each offer independently selects one coordinate uniformly. A sensor copies a bath bit that is 1 with probability 3/4. The memory copies the same kind of bath bit with probability 1/8 for an agreeing sensor pair and 7/8 for a disagreeing pair, otherwise holding its previous value. The initial state is sampled from the product equilibrium. In spin notation the fixed-field energy is `−J(m+a+b)` with the three variables interpreted as spins and `βJ=(ln 3)/2`. The sensor-dependent barrier is a supplied kinetic rule. The experiment reads only the memory bit. The same specified kernel advances every trajectory independently of the scorer's reads and timing marks.

| Protocol | Past memory reads | Future memory reads |
| --- | --- | --- |
| Four reads, crossed timing | `2−L` and `2`, with fair `L` in `{1,2}` | `2+K` and `3+K` |
| Five reads, fixed past timing | `0,1,2` | `2+K` and `3+K` |

The cut is just after the read at offer count 2. Draw fair `K` in `{1,2}` only at that cut, independently of all earlier variables and of the comparator. Both models receive the same clock and reveal of `K`. A comparator may know `L` on the left of the four-read cut and adapt its entire behavior to it. After the cut it retains `L` only through its state unless using the explicit external-memory control. Both experiments keep past outputs in the scoring record without feeding them back through an uncounted log. State count includes every persistent register, seed or other trial-dependent information that can affect predictions across the cut.

## Common-cut certificate

Let `B[(L,x),(K,y)]` be the joint probability of past word `x` and future word `y`, conditional on the two timing choices. In the fixed-past experiment the left index is just `x`. Every model with `r` internal states `S` at the cut factors this table as an `8×r` matrix of prefix-and-state probabilities times an `r×8` matrix of suffix probabilities, conditioned on `S` and `K`. The first factor can depend on the entire supplied past timetable and all earlier behavior. It is independent of the fresh `K`. The inputs to the second factor are the retained state, the chosen future timetable and the common clock. This includes time- and phase-dependent transition and emission rules. The fixed three-read prefix removes any dependence of this bound on whether the old timetable is stored, since that timetable is the same across all rows.

Both measured matrices have rank six. For each, rows `[0,1,2,3,4,5]` and columns `[0,1,2,3,4,6]` give an exact nonsingular block, using zero-based indices, timing choices ordered first and binary words in ordinary lexicographic order. With no future choice, or no past choice in the four-read experiment, the respective slices have rank four.

| Protocol | Determinant of the displayed six-state witness | Lower bound on marked TV for at most five states |
| --- | --- | --- |
| Four reads | `−94041/18889465931478580854784` | `3483/8043875584` |
| Five reads | `18212607/19807040628566084398385987584` | `224847/949637447680` |

The exact error bound uses the inverse of the selected block `M`. If an alternative gives singular `N` on the same indices, then `1 ≤ ‖M⁻¹‖∞‖M−N‖∞`. If `c` is the number of equally likely timing combinations, the full table contains conditional probabilities, giving `‖M−N‖∞ ≤ 2c·TV` for the marked observations. Here `c=4` or `2`. These are exact finite-model bounds. A detectable laboratory effect at finite sample size has not been established.

In this timing-only experiment, one binary observation on either side of the cut gives rank at most four, even with many possible observation times. The transition operator preserves the constant functions and the three-dimensional subspace `(m−p)g(n)`, where `p` is the bath bias and `n` the count of positive sensors. This follows because sensor updates are independent of `m` and memory refresh multiplies the centered memory expectation by the retention probability for `n`. A single memory emission lies in their sum. Detailed balance gives the same span for the stationary, one-read prefix densities. Thus two observations per side are necessary for a rank-six certificate of this type. The crossed protocol reaches this minimum and explicitly charges for retention of the previous timing choice.

## Ordinary controls and what the experiment isolates

- An ordinary register storing the memory bit and the number of positive sensors has six states and matches both complete protocols exactly. One kernel derives its transition probabilities directly, independently of the enumerated local material update. Forward material propagation and backward register propagation agree on all 384 tested entries, including the two negative controls. The unbiased coupled bath has rank four for both protocols. Removing the coupling in the biased bath gives rank two.
- Give the four-state controller free access to the old random `L` after the cut. It can sample and hold a prefix pair using the `L`-specific prefix distribution. At the cut it reads back `L`, sees new `K`, and samples its replacement pair from the exact conditional table for its current pair and those two timings. Both phases emit the appropriate bit from the stored pair. The replay independently checks this construction for all 64 marked-conditional probabilities. Late `K` alone would therefore leave the old four-state explanation in place if the old schedule were available as external memory.
- In the five-read experiment the past is always three consecutive reads. The causal constraint comes from requiring one retained state representation to support both independently chosen future schedules. Known past timing, phase-dependent control, and prior knowledge of every fixed population probability are compatible with the six-state bound. A caller-provided copy of the observed past would change the state accounting.

The result isolates passive predictive state under supplied local physics and an externally chosen observation protocol. The strongest ordinary register matches that state exactly. Spontaneous acquisition of new capabilities and laboratory performance remain separate research questions.

## Replay

```sh
python3.11 -IBS replay.py | diff -u evidence.json -
shasum -a 256 -c SHA256SUMS
```

The verification uses only the Python standard library. A second run under Python 3.14 produced identical evidence. [Exact matrices and certificates](evidence.json)

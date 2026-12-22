# Frozen protocol for task observability

The state is an unknown element of a supplied finite set. Its transition is
the identity. Each readout is a supplied Boolean function of the state.
Readouts are noiseless, non-destructive, stationary and each costs one call.
The target is a supplied Boolean function, evaluated at the unchanged state.
Each observer receives the same set of readouts and the same target table.
No observer can read the underlying state except via the supplied columns.
The passive observation is constant for the explicit persistent examples.

Compare three costs: the minimum worst-case adaptive reads, the smallest fixed
readout subset determining the target, and the literal minimum depth obtained
by enumerating simultaneous refinements of all unresolved transcript blocks.
These are read-call counts. Planning, storage, time, physical sensing cost and
cost under noisy or changing observations are outside the comparison.

The frozen small census uses exactly four states, every Boolean target and
every subset of the seven nonconstant binary partitions. Removing complements
and repeated tests preserves the unit-cost deterministic problem. Only an
identical prediction or an explicit refusal may be returned for each consistent
transcript. Reject inconsistent transcripts. Verify that every census instance
agrees between the adaptive recurrence and literal partition enumeration.

The explicit model has an address of b bits and independently arbitrary values
at 2^b addresses, for b in {1, 2, 3}. Observations read one supplied coordinate
and the target is the value at the retained address. Expect worst-case adaptive
cost b+1 and fixed cost b+2^b. The negative controls are constant passive reads,
removing one selected value sensor, and parity of five independent bits (expect
five adaptive and five fixed reads). The target and coordinate readouts are
designed by the researcher. This construction tests an exact mathematical
bound and supplies no empirical evidence of emergence or SOUL attribution.

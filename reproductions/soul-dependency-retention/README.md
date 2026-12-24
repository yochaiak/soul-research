# SOUL retains certified tensor slices across sparse edits

The current tensor program records a base value, horizontal-only terms A, vertical-only terms B and interaction terms C over integer hinges h_i(x)=max(0,x−i). A horizontal slice at x has an offset U(x) and a vertical program V_j(x).

    U(x) = origin + sum_i A_i h_i(x)
    V_j(x) = B_j + sum_i C_ij h_i(x)
    F_x(y) = U(x) + sum_j V_j(x) h_j(y)

The retained computation is this vertical program, acquired from the currently admitted tensor coefficients when a demanded slice is missing. Its accuracy after an edit follows from projecting the exact committed coefficient delta through the same equations. The offset and each vertical coefficient form a unique basis on the declared integer slice. Therefore a slice survives in full exactly when its projected offset delta and every projected vertical delta are zero. The predicate accounts for distinct active terms that cancel and for edits whose hinges are zero at x. If only the offset changes, the vertical shape remains valid. When a component changes, SOUL patches the certified slice with that component's exact sparse projection.

## Transactional evidence and bounded retention

The underlying shape authority and scope contract come from the published SOUL interaction study. Its trigger-maintained coefficients feed a new keyed journal. Each coefficient insertion, update or deletion contributes its signed change to the journal, including changes pruned to zero. The signed contributions telescope from the original state to the final state. An owned write transaction clears pre-existing scratch evidence, obtains its own net delta, stages the packed cache and clears the journal before committing. Newly staged state becomes visible after the commit. The isolated harness independently reconstructs the before and after tensors from all raw points and verifies every returned owned journal delta. Each resident slice is independently evaluated at every vertical coordinate after modifications.

The learner keeps eight packed slices in 1,712 bytes and a 33-byte demand ledger. Recorded hits, exact survival and recency determine retention within this bound. The allocation for those persistent Python objects is estimated at 2,255 bytes. A write can prepare one additional 1,712-byte bank before commit. A read can hold transient slice programs for its at most 33 distinct horizontal coordinates. Demand, recency and survival select records when the bank is full. A sustained shift fills it with the newly requested slices. Journal occupancy is bounded by the finite set of 824 possible tensor coefficient coordinates.

Each cached use is inside a pinned SQLite WAL read after checking same-connection freshness and file identity. A same-handle owned commit carries exact delta evidence. A foreign commit preserves an already pinned old read. The next read clears affected lease state and uses exact current point authority until independent requalification. Incomplete scope clears resident leases and refuses absent points. Different database files own separate banks. Reopen qualifies raw data and persisted coefficients and starts with an empty bank. The transaction rollback control leaves the previously certified cache eligible after the failed edits are rolled back.

## Standalone measurement

The three sequences exercise 390 read requests for 18,840 values. All 18,787 available values are exact. The 53 refusals correspond to absent raw points. The 318 certified requests account for 15,060 outputs, including 10,152 outputs produced from resident slices. SOUL observes 3,444 requested horizontal slices counted across requests, serves 1,872 resident hits, and compiles 1,572 demanded slices. All 36 repeated reads immediately after hidden changes use resident programs without fetching a full coefficient catalog. Bounded authority supplies the other 3,780 requests for individual raw values.

Among 1,440 exact resident-slice dependency checks, 1,260 whole slices survive and 180 are patched. There are 684 preserved slices whose nonzero projected contributions cancel. The vertical component survives in 1,332 checks and the offset in 1,332. Every hidden tensor bump changes the requested value at its center by 84 while preserving the original axis samples and earlier interaction witness. The one affected resident column is repaired from the edit journal. Sustained shifts evict 24 records across the three bounded banks. The next repeated demand stays resident. The test also verifies 36 pinned concurrent commits, their exact foreign-authority follow-ups, three rolled-back write failures, independent file leases and three handle reopens.

The full measured ledger covers 9,378 committed raw point mutations in 258 owned transactions across the main and isolated stores. It records 15,816 occupied journal-row observations, of which 13,986 have a net zero coefficient delta. There are 816 catalog rows and 120 origin point reads during slice acquisition. The 45 explicit audits read 32,175 raw rows. Foreground writes, anchored reads, acquisition projection, patch projection, final vertical arithmetic, audits and timed overlap of foreign writers are recorded in JSON. The main stores each allocate 13 logical SQLite pages of 4,096 bytes. The journal occupies one allocated page at inspection, and each live WAL is 1,783,992 bytes in the measured run. These are local storage, arithmetic and wall measurements. The proof depends on the current canonical database, trusted producer, exact journal and pinned SQLite transaction semantics.

## Reproduce

Obtain the published interaction-scope implementation and use its interaction.py as the supplied authority module. The driver extends its bootstrap and authorizer inside the replay process. It creates isolated temporary WAL databases in the working directory. Python 3.11 and SQLite with STRICT table and WAL support are required. [Published interaction scope](https://github.com/yochaiak/soul-research/tree/d2cca4003585f33ccc33e8e96f6a80d62052fce9/reproductions/soul-interaction-scope)

```sh
python3.11 -B retention.py --scope-source /path/to/interaction.py > local.json
```

The report includes primary traces, isolated file leases, reopen costs, per-phase reads and writes, and file allocation. Complete independent grading runs outside timed program execution.

# Incremental evidence for SOUL scope renewal

SOUL renews its current shape inside a pinned SQLite WAL read. The exact raw terrain is an integer series at coordinates 0 through 512. A breakpoint at x is determined by the value y[x−1] + y[x+1] − 2y[x]. A write at p can affect only the centers p−1, p and p+1. For each completed raw point write, SQLite removes any old entries at those centers and recreates the current nonzero entries from raw neighbors. Deleting a point removes centers whose triples lose that point. Inserting the point restores the relevant triples. The raw write, breakpoint updates and current cardinalities commit together.

A shape catalog records only the nonzero second differences. The learner sees the current cardinalities, ordered catalog and raw values at both endpoints and every breakpoint. Between consecutive breakpoints the adjacent first differences are equal. Integer interpolation between the witnessed endpoints determines each current value. An authorized normal read needs at most one profile row, k catalog rows and k+2 raw value lookups for k current breakpoints, plus the snapshot and same-connection freshness checks. The code records independent complete-input audits separately from normal acquisition.

## Admission and recovery

At opening, the owned handle pins a read, compares the expected table and trigger definitions, and independently recalculates the entire breakpoint set from raw points. Both cardinalities and every nonzero second difference must match. This admits the current handle. The same checked SQLite connection performs the subsequent producer writes and reader acquisitions. Its authorizer permits the trigger-defined updates and prevents direct metadata changes and schema edits through that handle. Supported multi-point changes run in one SQLite write transaction. A primary key, fixed coordinate bounds and exact row cardinality establish a complete trace. A value magnitude limit that is enforced by SQLite prevents arithmetic overflow in the second differences.

Each read pins its snapshot before examining the handle's SQLite data version and current table identity. The retained SQLite connection's own writes preserve that observation. A commit by another connection leaves an already pinned old snapshot coherent and changes the value at the next pin. The next read then withholds learned inference. Exact point authority can still supply bounded, present queries from the canonical raw table. A complete independent audit is needed to renew the handle after a foreign commit. Even when a foreign writer updates the raw data through intact triggers, its commit still requires requalification. Incomplete geometry and a catalog above the fixed read budget likewise route to exact point authority.

Reader admission applies to SQLite's normal transaction and file ownership semantics. An ability to rewrite open database files outside SQLite, reconfigure the trusted process, or supply a replaced file identity is outside that contract. The complete opening audit is necessary because a data-version value has meaning only on its own live connection. No persistent metadata field claims an epoch or establishes its own validity.

## Standalone run

The three sequences make 294 requests for 20,556 values. The independent grader checks every coordinate on every certified trace. It verifies 20,515 exact results and 41 missing-point refusals. The 219 certified reads account for 15,318 requested values, 801 catalog row reads and 1,239 current raw value lookups. The remaining requests use 5,238 bounded point authority lookups. All 36 ordinary insert/delete/restore sequences, 36 hidden interior updates, 36 commits during an already pinned read, 36 subsequent freshness refusals and 36 exact requalifications pass. Three traces with dense curvature exceed the read budget and return exact requested points. The next request after each restoration re-establishes a certified shape.

The write ledger includes 5,517 owned point mutations in 189 transactions, including 72 multi-row SQL statements, and at most 16,425 candidate center positions across the triggered refreshes. The separate full audits read 18,468 raw rows and 144 catalog rows. The reader reports zero domain-wide curvature scans on the certified acquisition path. Foreign commits overlap the timing of their reader tests. The report records elapsed setup, qualification, typed writes and reader execution separately and keeps SQLite VM callback counts as instrumented interpreter activity.

The separate fault exercise checks seven more reads, with 29 exact values. Child processes exit while their transaction is unfinished or after its durable commit. After reopening, exact audits recover the state corresponding to each transaction outcome. Direct metadata changes, deleting the metadata table and removing a maintenance trigger on foreign handles are rejected for learned inference. They remain rejected after reopen when applicable. Exact raw authority remains available. Three mutations attempted through the owned handle are denied, and an unresolved handle refuses new trusted writes.

## Reproduce

```sh
python3.11 -B ledger.py > local.json
```

The program uses the Python standard library and SQLite with WAL and STRICT table support. It creates its own temporary datasets and crash-test subprocesses in the working directory. Its JSON includes the triggered range-query plan and the full normal and exceptional work receipts.

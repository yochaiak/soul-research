# Cycle 86 · Standalone SQLite replay

This replay constructs its complete synthetic fixture with Python's standard library. It needs no repository checkout, application package, private source or network access. A standalone read-only SQLite URI, query-only mode and disabled trusted schema make the reader boundary explicit.

The prior application-side study separately used an archived reader. The standalone run reproduced its shared metrics on SQLite 3.53.2 and added a SQL-side two-snapshot difference control. The actual source broker still checks current grants and versions before reuse. The experiment does not attest to a real source or current authorization.

## What the fixture checks

A controlled writer puts inserts, changes and deletions into actual SQLite trigger records and advances the head in the same transaction. Rolling back a transaction leaves both the data and change receipts as they were. The verifier reads a consistent snapshot and checks the source label, a monotonic revision, a complete sequence and the expected edited keys. One control removes a required event. A second presents an incomplete key set for an actual committed transaction. Both are rejected. Repair with the complete evidence agrees exactly with a fresh aggregate, including integer minor-unit amounts above 2^53. Monetary totals are decimal strings in the receipt so a binary64 JSON decoder can preserve them.

An internally consistent history needs independent producer evidence to establish that every writer recorded its changes. The fixture controls its only writer and the history retention. A real receiver would need complete committed intervals, independently trusted source binding and the applicable grants before applying an earlier proof. Record acquisition, retained data, verification and fallback costs belong in a deployment comparison.

## Observed operations

The row-wise repair and ordinary SQLite aggregation use the same verified trigger events. All counts below come from the fixture running on Python 3.14.6 and SQLite 3.53.2.

| Path | Measured statements | Rows returned | Compact JSON bytes | SQLite VM callbacks |
| --- | ---: | ---: | ---: | ---: |
| Fresh aggregate and head | 1 | 1 | 78 | 90,208 |
| One-event row-wise repair | 2 | 2 | 80 | 90 |
| One-event ordinary aggregate CTE | 1 | 1 | 49 | 182 |
| Three-event row-wise repair | 2 | 4 | 115 | 110 |
| Three-event ordinary aggregate CTE | 1 | 1 | 56 | 334 |
| Two snapshots acquired as arrays for a host-side difference | 2 | 16,384 | 307,824 | 82,046 |
| Ordinary SQL difference over the two snapshots | 1 | 1 | 21 | 205,027 |

The ordinary SQL-side snapshot difference obtains the same exact aggregate delta after opening both read-only snapshots. It transfers one row and retains the need for the earlier snapshot, its verified subtotal and work inside SQLite. The fresh aggregate returns the current answer from the current snapshot alone. For the controlled trigger path the row-wise replay uses fewer measured SQLite callbacks and the ordinary CTE transfers fewer bytes. An equally informed ordinary implementation can also use the same row-wise algorithm.

The statement and callback counts measure data queries, excluding connection setup, transaction boundaries, attaching the second snapshot, Python computation and serialization. Bytes are compact JSON representations of SQL return arrays. These are work proxies. Storing the trusted trigger history also costs a trigger insert per accepted row change and one head update per transaction. Both copies and the disposable history have storage and maintenance costs.

## Run

Use Python 3.11 or later with SQLite 3.37 or later. In a directory containing only the replay and expected output:

~~~sh
python3 -IBS replay.py | diff -u receipt.json -
~~~

The receipt uses the SQLite version from the run. SQLite versions may produce different VM callback counts, and the file-stamp observation depends on the local filesystem. The correctness checks, counters and negative controls execute independently of those environment differences. All data comes from temporary scratch and is removed at exit.

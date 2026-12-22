# Native acquisition of exact PDF posting sets

The earlier packed projection spent much of its time moving ordered FTS row IDs out of SQLite, decoding them in Python, and mapping them into document and passage bitsets. The native acquisition prototype streams those same row IDs from a read-only SQLite connection and fills both sets directly. The higher-level projection, citation cache and receipt builder still produce the same ordered output.

The native path checks the snapshot stamp, increasing row order, document membership, passage ordinals and valid phrase positions. The caller holds the read-only snapshot and verifies the generation before returning. Each phrase allocates one document set and one passage set. In the 12-phrase archive panel these sets occupy about 0.55 MiB before the Python view is constructed. Sparse document IDs use a dense order-preserving coordinate supplied by the pinned scope.

Two additional controls issue a single disjunction and obtain the matching phrase positions through SQLite's public FTS5 API. The per-phrase native scan was faster than both controls in every measured panel. A single application-level SQL query can cost more when the engine has to decode the phrase and position information on each union row.

## Real indexed PDF comparison

The replay uses an already built SQLite snapshot containing 17,948 public PubMed Central PDFs and 361,703 indexed passages. It includes connection and snapshot work, FTS acquisition, optional compiled-process transfer, construction of exact passage and document sets, match-cardinality projection, ordered citation lookup and full receipt verification. All methods use one reader and SQLite 3.53.2. The native library was loaded into the research process before timing. The library's per-batch calls, SQLite connection work and buffer transfer are inside the timer. Native application grant validation, cold indexing and WebView rendering remain separate measurements.

| Requests | Best previous median | Native per-phrase median | Paired saving | Wins |
| --- | ---: | ---: | ---: | ---: |
| 8 reordered | 57.29 ms | 38.42 ms | 32.95% | 9/9 |
| 8 overlapping | 145.95 ms | 54.91 ms | 62.10% | 9/9 |
| 8 lower reuse | 101.88 ms | 51.20 ms | 49.61% | 9/9 |
| 32 varied sets sharing phrases | 172.83 ms | 82.22 ms | 52.43% | 9/9 |
| 8 independently selected multilingual phrases | 43.22 ms | 37.43 ms | 11.63% | 9/9 |
| 4 independently selected disjoint sets | 27.27 ms | 25.88 ms | 5.88% | 8/9 |

All seven methods returned the same 612 ordered receipts per method. Nine runs per panel shuffled method order. Previous alternatives include ordinary execution, both Python packed projections and the strongest compiled reference with the same citation memo. In the 32-request replay the new native acquisition call takes a median of 21.87 ms. The 32-request panel exceeds Desktop's eight-request envelope. The eight-request overlapping test measures an application-sized workload at the fixed-index boundary.

Across 21 fresh Python processes with SQLite already imported, importing `ctypes`, loading the library and checking the SQLite version took a median of 2.02 ms in total. Library loading and version checking alone took 0.26 ms. The first-use total exceeds the 1.39 ms difference of the two disjoint-panel medians and leaves the wider overlapping-workload gain intact. [Fresh-process loading timings](cold-load.json)

The prototype is an engineering improvement in posting acquisition. The next application gate is qualifying the helper under the normal signed Desktop runtime, its resource budgets and the native grant lifecycle. [All paired timings](paired.json)

## Protected Desktop worker bridge

A follow-up exercised the optional provider inside the Desktop Python worker using the candidate's existing deny-by-default sandbox profile and nine generated PDFs. The first uncached member opens the provider only after warm-index admission. The provider compares the exact SQLite source identifier and the worker checks the index generation and an independent SQLite reader's `data_version`. The existing worker builds and validates each receipt, including partly indexed OCR coverage and citation order.

Eight independent phrase plans matched ordinary execution in 16 grouped comparisons. The compiled provider ran once per uncached group. A group with all answers cached skipped it. Removing the provider returned the same 16 receipts through the ordinary path. A separate scope control committed a change to the generated index during acquisition while keeping the same manifest stamp. The worker withheld the entire group and saved zero answer files. The isolated profile also refused a generated sibling-file read and loopback socket operations. Signing and the relocated native application replay are the remaining integration gates. [Protected worker bridge controls](protected-worker-bridge.json)

## Signed packaging candidate

The private Desktop candidate prepares and signs the optional library before compiling the broker. The broker embeds the signed SHA-256, validates the fixed bundle path and passes a provider descriptor to the protected worker only for grouped PDF frequency. The worker checks the actual library digest, ABI and SQLite source ID before using the provider. The miniature signed bundle preserved the exact pre-Cargo digest in its post-seal file manifest. A separately signed miniature bundle ran the compiled broker's resource resolver from a relocated path and opened the provider with the embedded pin. Its provider requires macOS 26.0 because that is the floor of the arm64 SQLite dependency tested here. The main app's minimum remains 13.0 with the ordinary worker available.

Six packaging tests and four broker resource tests passed. A compiled broker fixture contained the expected signed digest. Protected-worker trials matched 96 grouped receipts across six cases. Only the pinned provider ran native acquisition. A changed descriptor digest, absent descriptor, different SQLite ID, different ABI and altered provider bytes all used ordinary execution. The committed same-stamp write still withheld the whole group and saved zero answer files. The fixture qualifies the signed bytes, pin handoff and protected worker behavior. The full application seal, relocation, native dispatch and authentic archive runs still require the ordinary disk reserve. [Packaging, broker and protected worker records](package-qualification.json)

## Offline independent checks

Use the same SQLite library as Python's `sqlite3` module. On the measured macOS configuration, the following commands compile the small local library and run the independent synthetic oracle.

```sh
SQLITE_PREFIX=/opt/homebrew/opt/sqlite
clang -std=c17 -O3 -Wall -Wextra -Werror -dynamiclib \
  -I"$SQLITE_PREFIX/include" -L"$SQLITE_PREFIX/lib" -Wl,-rpath,"$SQLITE_PREFIX/lib" \
  collect.c -lsqlite3 -o native-postings.dylib
python3.11 -B verify.py
```

The oracle compares 384 exact incidence matrices against independent SQLite lookups on generated content. It covers sparse IDs, a document with no passages, repeated phrase instances, equivalent tokenizations, accents and Hebrew. Nine scope and layout controls confirm refusal on a changed snapshot stamp, unknown document ID or invalid passage range. The native source registers only its own FTS auxiliary through SQLite's C API. It opens the database read-only and enables no external SQL extension loading.

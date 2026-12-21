# Group exact worker calls under one frozen manifest

The Desktop broker currently starts one sandboxed Python process per request. In framed mode it sends the complete manifest only if the worker requests it. This experiment asks how much that lifecycle costs when several independent, already authorized frequency queries use the same immutable source scope. It compares serial executions of the existing framed Python entrypoint against one worker process that validates and evaluates every plan using the existing worker code. The grouped path transfers a requested manifest once and presents an identical stream to each worker call. The ordinary corpus synchronization, result cache, SQL, citation construction and per-plan validation still run.

The grouping wrapper limits a group to eight frequency plans. It materializes no result for the caller until the entire group has succeeded. The supervisor checks that the disposable fixture still has its original content version before accepting the answers. A malformed manifest, a mixed unsupported group and a synthetic source change before publication are refused. The scope check in this experiment applies to the disposable fixture. It does not stand in for the native Rust broker's current source-grant and cancellation checks.

## Paired results

All complete result and ordered witness values match the separate-worker baseline after excluding the ephemeral elapsed, RSS and index-write counters. The experiment uses two synthetic TXT collections. The worker index is prepared equivalently before measuring both arms. Distinct plans start with cold answer entries on a warm index. Repeated answers use the existing whole-answer cache in both paths. For fresh plans the grouped calls share only the process and manifest transport. They do not skip scans based on approximate similarity.

| Documents | Independently ready plans | Separate-worker median | Group median | Paired reduction |
| ---: | ---: | ---: | ---: | ---: |
| 512 | 1 fresh | 73.46 ms | 75.16 ms | −1.9% |
| 512 | 2 fresh | 148.56 ms | 74.83 ms | 49.6% |
| 512 | 4 fresh | 290.58 ms | 76.28 ms | 73.5% |
| 512 | 8 fresh | 590.96 ms | 84.38 ms | 85.7% |
| 2,048 | 2 fresh | 155.98 ms | 83.08 ms | 47.5% |
| 2,048 | 4 fresh | 309.38 ms | 89.59 ms | 71.0% |
| 2,048 | 8 fresh | 629.88 ms | 105.83 ms | 83.2% |

The measured interval is the time until every answer in the group is available. It includes worker sandbox startup, Python initialization, framed input, index and query work, and processing the output. It excludes fixture creation and the shared supervisor identity scans outside the timing boundary. The wrapper publishes atomically, so it waits for the whole group before delivering the first answer. Eight already cached plans also reduce completion time by about 87%, without requesting a manifest in either arm. The Native Desktop interface still accepts one plan per job. Deploying a group requires a current native authorization boundary for an independently ready group, closed result caps and equivalent per-answer verification. Sequential conversational follow-ups cannot be assumed to form such a group. [512-document pairs](paired-512.json) · [2,048-document pairs](paired-2048.json)

The 512-document replay was also paired with the [lazy-import candidate](../document-worker-startup/README.md) on both arms. The grouped worker still reduces time to all results by 49.7%, 74.1% and 85.5% for two, four and eight fresh independent plans. Each arm uses the faster startup path and retains the live validation and evidence work. [Faster-startup control](paired-512-lazy.json)

An instrumented Desktop test now measures the corresponding approval and source checks around the native path. All 90 paired groups return the same complete receipts and citations as serial native queries. [Native follow-up and timing pairs](native.md) · [Existing workbook and inventory controls](stock-controls.md) · [Scheduling an already-ready group](../closed-group-scheduling/)

Sharing ordered postings inside that native group reduced its broker-inclusive time by a further 17.1% for eight heavily overlapping plans on the deepest synthetic fixture. A separate compiler studies exact numeric projection on complete document and passage postings. The real workbook renderer shows why the faster stock overview cannot stand in for independent query receipts. [Shared-posting comparison](shared-postings.md) · [Exact subset transform](../subset-frequency-transform/) · [Renderer receipt contract](renderer-receipts.md)

The next worksheet prototype shares one native worker and releases each individually verified receipt before admitting the next. For eight ready worksheet counts, the headless renderer with disposable checkpoint storage takes 410 ms versus 1,280 ms through serial native calls. [Receipt-by-receipt prototype and timing pairs](worksheet-prefix.md)

The active-job candidate connects those credits to ordinary native cancellation and the real SQLite conversation journal. The eight-sheet result remains about three times faster at the headless turn boundary. A separate native frequency test measures packed document projection against exact canonical passage-count reuse. [Active-job and journal qualification](worksheet-active-jobs.md) · [Native packed frequency comparison](native-packed-frequency.md) · [Anonymous native timing pairs](native-packed-frequency-pairs.json)

Two packaged WKWebView launches verify actual worksheet IPC and journal resume. A separate warm-index PDF proof preserves ordered citations and checks the cold-index fallback and authority fences. [Packaged worksheet qualification](worksheet-webview.md) · [Warm PDF frequency groups](warm-pdf-frequency.md) · [Paired PDF measurements](warm-pdf-frequency-pairs.json)

A Desktop application job now batches explicit PDF frequency clauses on a complete authorized warm snapshot. The candidate uses the original scalar receipts and a typed fallback to ordinary queries. [Application job timings and controls](pdf-application-job.md)

## Replay

Use macOS, Python 3.11 and the currently installed worker dependencies. The runner generates a new fixture under your chosen private work directory. It uses the passed Desktop source, runs each child with network access denied and publishes only aggregate timings.

```sh
python3.11 -IBS replay.py --repo /path/to/souldex --runtime /path/to/worker/dependencies --work /path/to/scratch --docs 512 --pairs 8
python3.11 -IBS replay.py --repo /path/to/souldex --runtime /path/to/worker/dependencies --work /path/to/scratch --docs 2048 --pairs 4
```

# Closed groups at the native Desktop boundary

The earlier worker-only result now has a native Desktop follow-up. One test-only Rust entry accepts two to eight independent, already-ready frequency plans under the same owner, ordered grants, exact versions and worker budget. It uses one source preflight, one reserved worker with the existing sandbox and framing, and one source and workspace recheck before returning the group. Members still execute the ordinary frequency algorithm with per-plan cache identities. A warm group whose answers are already cached needs no manifest.

All 90 paired trials agreed with separate native calls on complete semantic receipts, including ordered citations, and agreed with an independent synthetic count oracle. Every measured pair finished faster with grouping. A separate authority suite tested both inline and framed manifests, group shape limits, grant order, exact version checks and missing or mixed versions. Replacing a source, revoking a grant, changing the workspace or cancelling after the worker finished prevented the group from returning answers.

| Documents | Application cache before dispatch | 2 requests | 4 requests | 8 requests |
| ---: | --- | ---: | ---: | ---: |
| 512 | Empty index | 34.7% | 62.3% | 78.0% |
| 512 | Prepared index | 50.6% | 74.3% | 86.6% |
| 512 | Exact answers cached | 50.3% | 76.4% | 87.6% |
| 2,048 | Empty index | 23.7% | 53.3% | 68.8% |
| 2,048 | Prepared index | 50.3% | 73.5% | 85.7% |
| 2,048 | Exact answers cached | 49.3% | 74.9% | 87.6% |

The cells show paired median wall-time reductions against serial native calls on Apple M4 Pro, macOS 26.2. There were six alternating pairs per cell at 512 documents and four at 2,048. For eight prepared-index requests at 2,048 documents the medians were 1,557.1 ms and 220.0 ms. From an empty index they were 2,079.4 ms and 657.7 ms, including index and result-cache writes. Median peak worker RSS differed by less than 0.4 MiB across the measured cells. This measures time until every answer is ready. The group publishes atomically, so the first answer can arrive later than the first sequential answer. OS page cache state is outside the application cache definitions. [90 numeric timing pairs](native-pairs.json)

The test uses two synthetic plain-text corpora from one fixture generator. The group shares one original worker output limit, which can reject an otherwise valid set of individual answers. Successful per-plan cache writes may persist after a later member or group postflight fails and require ordinary reauthorization for reuse. The Rust entry exists in the local test build. The independent public artifact linked above contains timing pairs, and the [worker-only reproduction](README.md) covers the earlier timing boundary. A single worker with a shared posting index is the next conventional comparator.

## Why a broad query cannot substitute for ordered requests

Take two populations with one passage per document. One has phrase sets `ABCD, AB, CD`. The other has `ABCD, AC, BD`. A frequency receipt for all four phrases reports two documents per phrase and the same full-union histogram, by-cardinality counts and preferred witnesses. Each phrase prefers the document with all four. For a request containing only A and B the first population gives histogram `[1, 0, 2]` and the second gives `[0, 2, 1]`. A shared-posting implementation must retain enough evidence to calculate each original request, including passage coverage and request-specific witness order.

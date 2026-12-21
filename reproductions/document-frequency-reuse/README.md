# Exact reuse across overlapping document-frequency requests

This offline shadow replay uses the existing 17,948-document public PMC benchmark snapshot. The Desktop benchmark procedure selects non-retracted PDF/XML pairs whose metadata declares CC BY or CC0. The selected snapshot has zero exclusions, 361,703 indexed passages and 236,170 sections. Its archived independent reference scans extracted passages without using FTS. [Desktop worker](https://github.com/yochaiak/souldex-public/blob/desktop-v0.73.0/desktop/apps/desktop/scripts/data_frequency.py) · [PMC Open Access](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/)

The worker function continues to validate the frequency plan, construct document masks in the request's phrase order, calculate histogram and phrase-by-degree counts, and retrieve the first qualifying passage for each chosen citation. In a witness tie the first document in posting order still wins. The checker compares every response field produced by the worker kernel, including ordered citation objects and their text in memory. It also checks the archived reference's phrase counts, matrix, histogram, total matched passages and corpus coverage. No response objects, snippets, file identities, source stamps, or archived phrases are written in the report.

## Controls

The replay compares three policies on identical ordered requests under the same local owner and source epoch.

- **Whole answer** uses the shipped exact-ordered-plan cache behavior and the ordinary FTS union and postings on each miss. It is a same-process model of the worker's file-backed full-answer cache, so timings do not charge that file cache's I/O.
- **Ordered document IDs** keeps the same exact answer cache and a byte-bounded LRU of ordered document postings. It leaves the union and every witness lookup live. Misses use the worker's SQL and parallel posting reader.
- **Passage bitsets** adds an exact packed passage set and document set to each ordered posting vector. It gets both union counts by bitwise OR and popcount. A byte-bounded LRU stores the packed entries. Packed entries rely on the verified consecutive passage layout of this snapshot. Every selected witness still comes from the live FTS query and citation read. Packing uses the same FTS phrase predicate and may parallelize multiple misses independent of the worker's normal reader threshold. The displayed reader field remains the expected field from the original distribution kernel, rather than a measurement of started readers in the shadow arm.

Each experiment counts cache construction, retained payload, live phrase, union and witness MATCH calls, and host CPU and wall time inside the existing query logic. Four workloads test overlap, disjoint phrases, exact repeats with changed phrase order and an epoch rebind. All six arm orders are used equally often. The four-reader report contains twelve trials per workload; the one-reader check uses six. Timing excludes starting a real worker process, broker manifest transfer, re-indexing, and persistent-cache I/O. The reported memory approximates in-process retained Python payloads; it excludes SQLite buffers, interpreter stacks and transient allocations.

The index was opened read-only with network and file writes denied. The benchmark acquisition lock was held shared and index identity checked before and after each run. The shadow cache checks owner, non-revoked policy, current epoch and source identity before a whole-answer or per-phrase lookup. A separate built fixture switches between two genuinely different SQLite sources. The old grant and stale source refuse before any cache use, and fresh authority re-runs all three arms with the changed counts and witnesses. These controls validate the shadow policy. The native broker remains responsible for real source grants and current snapshot validation.

The previous aggregate-only holdout inferred four trivial all-phrase counts and could not infer the other twelve. These experiments reuse a different commodity. Exact postings have already been acquired and remain locally scoped; the reduction comes from repeated computation on those receipts. [Aggregate-only holdout](https://github.com/yochaiak/soul-research/tree/main/reproductions/document-frequency-holdout)

## Results

All three arms returned identical worker responses across 612 scored requests per arm. The synthetic replacement source changed phrase totals from 2 and 3 to 3 and 1 and changed the witness. All three arms returned the same new result. On this control each arm denied the stale source and expired epoch before cache access.

The table gives median wall time for the four-reader runs. The percentage is the median of the within-trial relative changes against whole-answer reuse. Each workload has 12 balanced trials. Positive savings mean less measured time. Phrase-disjoint requests can still match the same document.

| Workload | Requests per trial | Whole answer | Ordered document IDs | Passage bitsets |
| --- | ---: | ---: | ---: | ---: |
| Partial overlap | 12 | 312.9 ms | 252.2 ms, 18.7% less | 233.0 ms, 24.9% less |
| Phrase-disjoint | 8 | 104.4 ms | 105.8 ms, 1.3% more | 195.1 ms, 86.4% more |
| Repeats and permutations | 8 | 76.0 ms | 70.1 ms, 7.9% less | 127.8 ms, 68.1% more |
| Source-epoch reset | 6 | 178.5 ms | 153.7 ms, 13.6% less | 265.4 ms, 49.1% more |

On the overlap workload both posting caches reduce phrase MATCHes from 30 to 4. Packed postings also remove 10 union MATCHes. All arms still make 30 live witness MATCHes and return the same citation evidence. The peak retained posting payload is approximately 206 kB for ordered document IDs and 491 kB for passage bitsets. On the phrase-disjoint workload the respective payloads are 366 kB and 1.26 MB. Complete answer payloads remain common to all arms, and these figures exclude temporary JSON and SQLite buffers.

The one-reader sensitivity gives overlap savings of 26.4% and 32.4%, respectively. Phrase-disjoint overhead is 1.0% and 92.4%, respectively. The high cold construction cost makes the packed arm a candidate only for substantial repeated reuse. The smaller ordered-document cache is the stronger measured default across these four traces. A deployed worker would additionally need to account for process lifetime, safe receipt persistence or session reuse, and all native grant validation costs. [Four-reader pairs](paired-four.json) · [One-reader pairs](paired-one.json)

## Separate-process confirmation

The index-local prototype retains ordered document IDs across fresh worker subprocesses. Including worker startup and persistent reads and writes, six prewarmed pairs save a median 3.00% on overlapping requests, add 2.19% on permutations and add 0.58% on disjoint requests. All ordered citations still match. The ordinary Python entrypoint also rejects stale data through the index refresh and handles same-stamp OCR rebuilds. Native broker orchestration and full app latency are outside the measurement. [Persistent-worker comparison](persistent/README.md)

## Replay command

From this directory run the following against an already installed Python 3.11 Worker dependency bundle and the local benchmark snapshot. Fixture creation writes only the new named directory. The measured replay denies filesystem writes and network access within the worker process. Shell redirection records only aggregate measurements.

~~~sh
export SOULDEX_REPO=/absolute/path/to/souldex
export WORKER_DEPS=/absolute/path/to/installed/worker/dependencies
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  /opt/homebrew/bin/python3.11 -IBS make_fixture.py local-fixtures \
  --repo "$SOULDEX_REPO" --runtime "$WORKER_DEPS"
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)(deny file-write*)' \
  /opt/homebrew/bin/python3.11 -IBS replay.py --repo "$SOULDEX_REPO" \
  --runtime "$WORKER_DEPS" --rounds 12 --fixtures local-fixtures > paired-four.json
~~~

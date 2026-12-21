# Persistent phrase-posting replay

This experiment checks whether retaining exact ordered document postings across short-lived Desktop workers makes overlapping frequency requests faster. The prototype stores bounded numeric postings under derived keys inside the existing collection index. The normal FTS union and live citation queries still run. The replay uses a disposable clone of a completed, locally indexed public PMC benchmark of 17,948 documents. The original corpus and its index were not modified. [Desktop worker source](https://github.com/yochaiak/souldex-public/blob/desktop-v0.73.0/desktop/apps/desktop/scripts/data_frequency.py)

Each fresh request pays for a new Python subprocess, network-denied sandbox startup, SQLite open and initialization, frequency calculation and output assembly. The prototype also pays its persistent cache reads and writes. Identical complete plans are reused in both arms, outside the subprocess. These are warmed-index pairs, measured with four index readers available, where order alternated across six pairs per workload. The replay calls the production Python frequency routine; it does not measure the native broker’s grant enumeration, frontend rendering, corpus ingestion or installed app startup. Counts, frequency tables and full ordered witness and citation objects matched for every paired query. [Aggregate pairs](paired-persistent.json)

| Workload | Original median | Persistent postings median | Median paired change | Fresh phrase FTS calls |
| --- | ---: | ---: | ---: | ---: |
| Overlapping queries | 1,099.67 ms | 1,059.24 ms | −3.00% | 30 → 4 |
| Whole-answer reuse and permutations | 235.23 ms | 236.77 ms | +2.19% | 8 → 4 |
| Disjoint queries | 734.31 ms | 737.21 ms | +0.58% | 16 → 16 |

Overlapping queries reused 26 out of 30 phrase postings. Their cached posting payload was 205,472 bytes. The disjoint workload reused no postings and wrote 379,532 bytes of payload. The observed process-level benefit was small despite eliminating most phrase FTS calls. A faster same-process kernel is insufficient evidence to deploy a persistent cache in this worker.

Separate tests exercised the normal Python worker entrypoint in fresh subprocesses on a disposable miniature corpus. Reordered and partially overlapping queries reproduced exact outputs and witnesses. Replacing one source reused its numeric document ID while invalidating old postings. A simulated stale OCR receipt forced refresh even when the same manifest stamp was published again. Old-worker snapshot deletion, malformed cache payloads and the bounded cache limit were also exercised. The native broker preflight, postflight, owner checks and grant revocation code were untouched and were outside this prototype’s test scope.

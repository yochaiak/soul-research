# Desktop document-frequency holdout

A saved SOULDEX Desktop benchmark on 17,948 documents provides a real aggregate-only test for the bounded-cell solver. The source corpus consists of articles from the PMC Open Access bucket. The benchmark procedure restricts acquisition to eligible non-retracted CC BY and CC0 articles with PDF and XML data. [PMC Open Access on AWS](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/)

`aggregates.json` contains the population, match-degree histogram, four anonymous phrase totals and a four-by-four held table. The original reference was complete with zero reported exclusions. A separately saved aggregate-only reference has the same source revision, ordered phrase selection, histogram and phrase totals, with the cell table omitted. The original files, phrase strings, document identifiers, citations and source text remain outside this package. The sanitized fixture SHA-256 is `935c5e5dcb35e109e91322eac4f1a42d601f9a5b28ad89c7d8bb859b66f7c2d3`.

The permitted evidence consists of the histogram and phrase totals. If `h[d]` documents contain exactly `d` of the four phrases, column `d` has total `d × h[d]`, each cell in that column lies between zero and `h[d]`, and each row sums to the corresponding phrase total. The held table is reserved for grading. Every query in this replay uses the same current snapshot and all four phrases. Document membership and posting lists are outside the aggregate input.

## Exact test

The standard-library checker first constructs an integral bounded matrix from the permitted evidence alone. For each cell it separately asks whether any admissible matrix can raise or lower its value. It compares fixed cells to the held matrix. For each flexible cell it independently changes the held value with a unit alternating cycle that preserves all margins and bounds.

Each alternative admits actual binary memberships. Within a degree bucket, the checker assigns each phrase consecutive positions on a shared cyclic list of abstract documents. Each run covers at most one circuit because its length is bounded by the bucket size. The combined runs make exactly `d` circuits, so every document holds exactly `d` distinct phrases. The checker constructs these anonymous bit masks and recounts the degree, cell counts and phrase totals. The alternate matrices therefore establish ambiguity in a valid document population, including under the binary membership constraints of the actual worker.

```sh
python3 -IBS check.py
```

```text
17,948 documents and 16 held phrase-by-degree cells
4/16 fixed from margins and bounds
12/16 flexible with explicit alternate binary memberships
0 additional exact cells beyond the saturated all-phrases bucket
```

## Desktop comparison

SOULDEX benchmark instructions in `docs/DATA-BENCHMARK.md` document the corpus and four-phrase test. The benchmark reference derives its exact subset populations from compressed passages without consulting full-text postings or production counts. The production `apps/desktop/scripts/data_frequency.py` instead gets distinct document postings, builds exact membership masks, and derives every cell and its citation witnesses together. The native test in `apps/desktop/tests/data-native-collection.test.mjs` compares all frequency outputs against the independent reference and checks reuse through verified cached follow-ups. [Released worker](https://github.com/yochaiak/souldex-public/blob/desktop-v0.73.0/desktop/apps/desktop/scripts/data_frequency.py) · [Released native tests](https://github.com/yochaiak/souldex-public/blob/desktop-v0.73.0/desktop/apps/desktop/tests/data-native-collection.test.mjs)

The four fixed cells already follow from the histogram. Every document in degree four contains every phrase. The other twelve require more evidence for an exact answer. This replay establishes an information limit for substituting an aggregate-only calculation at this entry point. Existing postings give both the extra counts and the document-level witnesses. The replay makes no wall-time measurement and draws no conclusion about other corpora or separately authorized receipts. [Bounded overlap method](https://github.com/yochaiak/soul-research/pull/20)

# Sharing worksheet setup while publishing separate verified receipts

A test-only native Desktop entry uses one sandboxed Python worker, one DuckDB connection and shared worksheet registration for two to eight compiled unfiltered row counts from the same approved XLSX snapshot. Each member is evaluated with the original query plan and returns the ordinary independently verifiable receipt. The broker checks owner, grant revision and workspace before each delivery. An acknowledgment admits the next member after another source check. The final native and renderer grant checks remain in place.

The actual headless Desktop renderer verified three worksheet counts (`11, 28, 45`) in both English and Hebrew. It saved approved prefixes of one and two members on disk. The next native frame arrived only after the preceding checkpoint completed and the renderer requested the next member. Closing after the first result saved one receipt and resumed with two ordinary calls. Cancelling after the first checkpoint stopped the test adapter before another acknowledgment. Switching to ordinary execution after the first member preserved the final result. A workbook replacement between members prevented the second receipt, and a replacement after the last member prevented final publication. An authored filter followed the ordinary path. [Renderer checks](worksheet-prefix-controls.json)

Independent native controls checked exact semantic fields against the serial path. A real invalid worksheet caused a member error and left its suffix uncomputed. Stopping and resuming kept the suffix uncached. An unanswered acknowledgment timed out after about six seconds and released the analysis slot. Nine ordinary worker tests passed. The tested transport uses a QA process and exercises bounded credits. Production use still requires an interruptible native stream bound to the ordinary Desktop job, the exact member and its budget. It also requires checks against the real conversation journal, including revision conflicts, live grant withdrawal, renderer exit and memory-pressure recovery with cumulative worker RSS.

| Worksheets | Separate native calls | Shared worker and individual receipts | Paired median reduction |
| ---: | ---: | ---: | ---: |
| 2 | 455.656 ms | 342.384 ms | 26.29% |
| 4 | 838.654 ms | 484.446 ms | 51.12% |
| 8 | 1,279.916 ms | 410.179 ms | 67.82% |

Each row uses six alternating pairs on synthetic workbooks and matches exact values in both arms. The headless interval includes the actual renderer, inspection, queries, flushes to a disposable checkpoint file, acknowledgments and the final grant check. Workbook generation and test process startup happen before the timed turn. The stock overview is a separate unfiltered summary contract. [Paired timings](worksheet-prefix-pairs.json) · [Overview receipt controls](renderer-receipts.md)

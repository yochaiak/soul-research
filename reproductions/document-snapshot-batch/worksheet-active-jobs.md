# Cancellable worksheet groups and the real Desktop journal

The integrated Desktop source candidate uses the ordinary active-job registry for one sandboxed worker covering a closed list of independent worksheet counts. The native command releases only one verified member at a time. The next credit is bound to the active owner, job, exact member and current budget. The renderer verifies the complete member receipt and awaits its ordinary checkpoint before requesting the next operation. Source and workspace are rechecked around every member. A changed budget closes the group and uses ordinary execution for the remaining queries. Existing native cancellation, resource checks and the six-second credit deadline remain active while the journal saves.

A headless QA transport drove the candidate renderer, the same Rust dispatch and cancellation registry used by the normal Desktop command, the actual worksheet worker, and the real native SQLite conversation journal. The production frontend build and normal Rust transport compile. All 28 verified-data frontend regressions and nine native worker regressions pass. This timing comparison uses the headless transport.

The follow-up exercises the actual macOS WKWebView and Tauri channels in two packaged, signed QA launches. It includes a real restart and native journal conflict, stop, revocation and timeout. [Packaged WebView qualification](worksheet-webview.md) · [Sanitized event results](worksheet-webview-controls.json)

- English and Hebrew return the same ordered `11, 28, 45` counts and commit two real journal revisions before final publication.
- An actual journal revision conflict leaves the last committed Q1 intact. A cold process reattaches to the same approved workbook and journal and resumes only Q2 and Q3.
- Native cancellation and separately exercised live grant revocation cancel a worker waiting for the next credit and preserve exactly the already-committed prefix. An early stop before registration closes the worker on its first event and commits zero members.
- Letting the credit expire while the checkpoint callback is held preserves the real prefix and sends no later acknowledgment. A simulated memory-exit diagnosis exercises ordinary suffix fallback from a parked worker with unchanged scope. Separate native tests cover single-credit admission, resource changes, uncached suffixes, and the original sandbox regressions.

| Worksheets | Ordinary renderer and native calls | Active shared worker | Paired median reduction |
| ---: | ---: | ---: | ---: |
| 2 | 446.180 ms | 339.952 ms | 23.624% |
| 4 | 707.761 ms | 386.581 ms | 46.174% |
| 8 | 1,236.990 ms | 417.758 ms | 66.556% |

Six alternating pairs per width compared the ordinary renderer and the integrated candidate on independently generated same-shape XLSX fixtures. Both used the same native binary for ordinary commands and equivalent QA workspaces. All 18 pairs preserved the correct results and the number of journal commits. The measured turn includes catalog inspection, exact queries, real journal writes, credit round trips, and the final renderer grant check. Worksheet generation, QA process startup and first grant creation precede the interval. [Integrated controls](worksheet-active-controls.json) · [Paired timings](worksheet-active-pairs.json) · [Separate stock journal controls](worksheet-journal-controls.json)

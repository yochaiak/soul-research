# Check a local demonstration receipt

Export a completed session after revealing its answer. Keep the JSON in its original form. Run from the Research directory with Python 3.11 or newer. No JavaScript runtime, language model, network access or Engine executable is needed for verification.

```sh
python3 -B tools/verify_browser.py receipt.json
```

The verifier accepts a single record, a list of records or several files. Each result includes direction, budget, challenge, the imported copy and the conventional two-family comparison. Exit status zero means every submitted record agreed with the independent calculation. An unsuccessful or harmful transfer can be a valid record. An error, contradiction or abstention on a hidden setting leaves the whole panel unsolved. A failed check identifies the file and record when available and returns a nonzero exit status.

The default reference is the [path-remapped WebAssembly candidate](../artifacts/soul_wasm.wasm). The original [native study inventory](../studies/transfer/freeze-01/freeze.json) retains its distinct pre-remapping module digest. For a separate trusted build, pass the actual module explicitly. Authenticate its origin independently first.

```sh
python3 -B tools/verify_browser.py --wasm /path/to/soul_wasm.wasm receipt.json
```

## Checks

1. Check the browser schema, direction, requested challenge, budget of 32 or 64 distinct settings, UTC selection and seal order, and declared module identity. When the revision includes verifier, protocol, session or generator digests, each must match the exact local bytes of `demo/verifier.js`, `studies/transfer/protocol.md`, `demo/session.js` or `demo/environment.js` respectively. The integration harness may omit these fields. For older interactive receipts use the matching source revision.
2. Reconstruct the interactions in all 27 complete histories by summing submask labels modulo two. Check the assigned source families, regenerate every profile and ensure the selected donor, unrelated source and recipient packets match exactly. Reject repeated source or target laws even after permuting switch coordinates. Check that reported rejected draws match earlier laws.
3. Recompute the two SHA-256 commitments over compact UTF-8 JSON in browser insertion order. The first covers module digest, histories, profiles, packets, donor, challenge, budget and selection time. The second covers that commitment, observations, all Engine outcomes and all ordinary comparisons. Do not sort object keys when reformatting a receipt. Duplicate keys are rejected.
4. Independently reconstruct the answer table by evaluating each interaction and the declared hidden-only intervention. Check direct measurements, hidden settings, family changes, the ambiguous seventh input and the location of any flipped output.
5. Use independent ordinary full row reduction from [panel_math.py](../tools/panel_math.py) to verify all surviving ranks and all 128 statuses for each of nine Engine paths and four conventional controls. The JavaScript checker instead uses a column representation. Check the four comparison policies including the first consistent degree, and rescore all hidden outputs. Verify the shapes of reported memory, timing and optional replay entries.

A valid digest cannot authenticate a local session. Someone controlling the file can rewrite a record and recompute its hashes. The independent calculation checks mathematical agreement. It cannot certify the time of generation, randomness, process isolation, completeness of a submitted series, every intermediate observation trace or the hardware measurements. The export contains synthetic histories and answers for replay. The learner receives only its own experience, selected packets and visible observations. Check the user agent and time fields before voluntarily sharing a file.

## Integration check

These optional commands use the Node integration harness and a new output path. A test run executes the Wasm trial and worker programs for both directions, both budgets and all five conditions. It does not measure a first visitor in a real browser.

```sh
node tests/live.mjs receipts.json
python3 -B tools/verify_browser.py receipts.json
python3 -B tests/test_browser.py receipts.json
```

The negative tests deliberately recompute commitments after changing profile bytes, histories, labels, ranks, observed settings or scores. This checks whether the mathematical verifier can detect incorrect data even when its hashes match. The browser examples are outside the registered denominators of both the [64-observation study](../studies/transfer/report.md) and [32-observation study](../studies/budget/report.md).

# The old sensor frame can survive a real binding change

The held run exercised 24 distinct 16-command words under each of three native Scope adapters. No full word matched the earlier live replay. One began with the same six commands as the earlier calibration. All 24 true binding changes preserved the old binding's complete displayed frame at depth 4. The controller withheld authority on all of them. Within a supplied stationarity lease, it identified all 24 changed bindings in one to five fresh frames and all 24 recurring bindings in one to two fresh frames. The unchanged binding still required current evidence.

| Panel | Words | Authorized frames | Withheld inside lease | First authorization |
| --- | ---: | ---: | ---: | --- |
| Recurring | 24 | 191 | 1 | Depth 5 for 23 cases, depth 6 for one |
| Changed, colliding anchor | 24 | 181 | 11 | Depth 5 for 16 cases, depth 6 for seven, depth 9 for one |
| Changed with first sensor masked | 24 | 0 | 192 | Withheld for all 24 cases |

The 372 authorizations matched 1,488 native physical and sensor integers, in addition to exact axis, lag and offset agreement. Visibility returned in the masked panel only after the lease expired. Each masked case has two explicit bindings whose only difference is a one-unit offset for the unobserved sensor. Both bindings agree with every visible value throughout the lease and predict different hidden readings. Observing the other sensor more often could not determine the hidden offset. All 72 altered-energy controls and all 72 one-unit altered-sensor controls withheld authority.

The physical law is the released Rust WEAK Scope. Its readout uses position scale Q = 3·2³⁴, drive magnitude 4/3, four ledger fields in units of 1/(2Q²) and a 16-actuation horizon. The online learner reacquired the public Context motion and calibrated the previous Scope binding from the published seed. It used the unmodified `ExactMotion`, `candidates` and `condition` functions from the merged public live rebinding study. The fixture supplies two calibrated symbols, exact supplied energy, one observed command per frame, two sensors, additive offsets, a possible permutation, lags of zero through two, and truthful lease bounds. The change was engineered to alias one frame. No active probes were selected in this held run. The learner never receives the native audit values, and language models and SOULDEX runtime behavior are outside the experiment.

The counted work includes 8,192 generated source motions, 1,792 shared motion observations consumed, six calibration pushes, 1,152 held native pushes and 1,152 independent audit pushes. Held grading observed 2,088 individual sensor values. The controller performed 4,596 learned motion steps and 9,192 contact evaluations, including the altered-sensor checks. Recorded role-fit checks total 5,892 across the old binding, anchor candidates, stationary observations and mutations. The ambiguity witnesses added 432 scalar checks. No latency or physical energy is inferred from these counts. [Frozen protocol](PROTOCOL.md) · [Exact receipt](receipt.json)

## Reproduce

Run from this directory with Python 3.11 or later, Rust, curl and tar. Reuse the two pinned public packages from the fragment-closure replay, or fetch them below. The runner checks both digests, extracts a fresh source tree and verifies native results after freezing decisions for each case. The recorded replay ran on macOS arm64 with Rust 1.97.1 and Python 3.11.13. [Fragment-closure replay](../soul-fragment-closure-replay/README.md)

```sh
soul_replay_inputs="$(mktemp -d)"
curl -fL -o "$soul_replay_inputs/research-pr46.tar.gz" \
  https://codeload.github.com/yochaiak/soul-research/tar.gz/1fdae77e4bf5288c50165167cca7db335a72dc80
curl -fL -o "$soul_replay_inputs/SOULDEX-Desktop-0.73.0-source.tar.gz" \
  https://github.com/yochaiak/souldex-public/releases/download/desktop-v0.73.0/SOULDEX-Desktop-0.73.0-source.tar.gz
python3.11 -B study.py "$soul_replay_inputs/research-pr46.tar.gz" \
  "$soul_replay_inputs/SOULDEX-Desktop-0.73.0-source.tar.gz" > "$soul_replay_inputs/renewed-scope.json"
diff receipt.json "$soul_replay_inputs/renewed-scope.json"
```

The receipt names the digest of an earlier GitHub archive of the same files, so the comparison shows one different line, `researchSourceSha256`.

This falsifies continued authorization from a matching old observation. It establishes recovery within the stated fixture bounds. A wider live setting with unreported actuator history, dynamic sensor availability or independently authenticated leases remains a separate test. [Research issue #48](https://github.com/yochaiak/soul-research/issues/48) · [Published live rebinding](https://github.com/yochaiak/soul-research/tree/1fdae77e4bf5288c50165167cca7db335a72dc80/reproductions/soul-live-rebinding)

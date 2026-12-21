# Reusing file-scan workers does not remove descriptor work

This exact scheduling replay compares the Desktop scan window's original scoped threads against a prototype with one bounded set of scoped workers per whole scan. Both visit the same files in the same batches. On the descriptor workload both open the regular files with macOS `O_NOFOLLOW_ANY` and read the native identity, size and modification metadata. Sorted commits, a short final window, and read-error and commit-error prefixes agree in a separate deterministic control. This runner measures equivalent read-only descriptor operations and the scheduling of those operations. The Rust broker's complete grant traversal, sidecar checks, cancellation and policy checks stay outside this replay.

The scheduling-only control makes the work deliberately cheap. For 17,948 inputs, retaining workers saves a paired median of 53.6% with three lanes and 57.0% with four. Across the same 17,948 local public PMC documents and real descriptor operations, the candidate instead takes 5.4% longer at three lanes and saves 2.9% at four. It wins only three and five of ten pairs, respectively. The actual file-open workload supplies no consistent benefit. The paired output preserves smaller workloads and the unfavorable runs. [Raw paired observations](paired-scan.csv) · [Desktop worker release](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

## Replay

Use macOS and a completed, unchanged local open-access PDF/XML corpus. The control mode needs no corpus. The timed replay returns aggregates only. It reads file metadata, skips nonregular source entries and never reads article contents.

```sh
rustc --edition 2021 -O replay.rs -o scan-replay
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)(deny file-write*)' ./scan-replay --verify
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)(deny file-write*)' ./scan-replay /path/to/public/pmc-corpus 10
```

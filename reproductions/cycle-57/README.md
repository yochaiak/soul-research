# Cycle 57 offline replay

Run the reproduction with Python 3. It reads the fixture locally and needs only the standard library.

```sh
python3 reproductions/cycle-57/verify.py
```

```text
three: aaaa -> 0011, ba -> 00, baa -> 1 (seventh), cached aaa -> 1, a/b equivalent futures
four: aaaa -> 0011, ba -> 00, baa -> 0 (seventh), cached aaa -> 1, a/b distinguished by aa
malformed control refused: steady must define exactly the commands a, b
```

The fixture transcribes the two finite workflows in the published exhibit. Each table cell lists the next state and the response emitted by that transition. Only `a` and `b` are commands. Start each word at the named reset entry, which emits nothing and sits outside the three or four reachable post-command states. The seventh observation continues the live `ba` trace with `a` and uses the response to `aaa` already recorded during `aaaa`.

| Workflow | Path for `aaaa` | Path for `ba` | Next state after `baa` |
| --- | --- | --- | --- |
| Three states | `U → V → T → T` | `U → V` | `T`, emits 1 |
| Four states | `U → V → T → T` | `extra → extra` | `extra`, emits 0 |

The first six responses give `a`, `aa` and `aaa` distinct profiles of current response and response after one more `a`. They are `(0,0)`, `(0,1)` and `(1,1)`. The profile after `b` is `(0,0)`. With an independently valid bound of three reachable behaviors that include the current response, `b` must share the behavior of `a`. A fourth behavior can share that short profile and still diverge on a longer continuation, as the fourth state does here.

For the explicit tables the verifier also explores pairs of states reached after `a` and `b`. It compares emitted responses on every reachable pair, so it checks all finite continuations from those states. The malformed control omits `b` at a reachable state and must be refused during table validation.

The result concerns the declared observations after the named reset. Applying the conclusion to a different workflow requires evidence about its observable state bound, reset conditions and any side effects.

The published HTML matched the source at commit `68f3dae48c818e277ec7945feae8d9ca4d356e53` byte for byte. Its SHA-256 is `c94bdeada3dcdbc12b4b78e341ac82a7a9ad790b5dede13fdb599a3644c2b0df`. [Published exhibit](https://yochaiak.github.io/soul-research/cycle-57.html) · [Pinned HTML](https://github.com/yochaiak/soul-research/blob/68f3dae48c818e277ec7945feae8d9ca4d356e53/cycle-57.html)

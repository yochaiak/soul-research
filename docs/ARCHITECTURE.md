# Follow a result from input to evidence

![SOUL Engine supplies two independent hosts](brand/architecture.svg)

**Research** supplies a generator and a separate grader. The [session](../demo/session.js) gives each learner its own copy of the [portable module](../artifacts/soul_wasm.wasm). The [generator](../demo/environment.js) waits for a transfer commitment before it creates the target. The [checker](../demo/verifier.js) compares complete predictions, ranks and refusals. The [receipt reader](../tools/verify_browser.py) is a second calculation outside the browser. The Engine receives the permitted observations. It cannot read the rest of the receipt.

**Engine** owns the mathematical code. Its release source is [included here](../artifacts/soul-engine-source.tar.gz) with the exact adapter and build instructions. The authoritative development repository is soul-engine. Make numerical changes there. Rebuild and verify an explicit new module version before replacing the pinned Research copy. No automatic update follows another repository's branch.

**SOULDEX** consumes a pinned source snapshot. It owns local file permissions, evidence display, authorization and storage. It is released independently, in [its own repository](https://github.com/yochaiak/souldex-public). No user files, desktop adapters or accounts participate here.

**SOUL Compress** packs files. It has [its own repository](https://github.com/yochaiak/soul-compress) and its own releases. Its two methods for ordinary files work without the Engine. [Study COMPRESS-018](https://github.com/yochaiak/soul-research/blob/main/reproductions/soul-compress-018/REPORT.md) packed 80 public tables with it.

To integrate a future study, give it a stable identifier, a separate directory and an independent verifier. Preserve its inputs and failed attempts. Add a record with cost and evidence limits alongside the [existing catalog](../catalog/studies.json). Keep its results separate from earlier denominators. The historical catalog digest changes only after review.

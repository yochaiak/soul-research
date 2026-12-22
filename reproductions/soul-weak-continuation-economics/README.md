# When WEAK pays for a continuation check

On four held acquisition and panel combinations, a 49-byte learned gate used 2,881 continuation checks while the frozen index used 11,988. Every selected fragment and exact fallback agreed with the original dispatch and the independent native authority. Work shifted between operation categories. The trained gate used fewer region comparisons and less counted guard-plus-classifier arithmetic, while asking for 8,975 more exact certificates than the frozen index. The additional training work did not pay back on these held panels. [Research issue #55](https://github.com/yochaiak/soul-research/issues/55)

| Committed work on held panels | Original dispatch | Frozen index | Learned gate |
| --- | ---: | ---: | ---: |
| Exact certificate calls | 165,230 | 96,375 | 105,350 |
| Affine interval predicates | 651,530 | 557,506 | 584,988 |
| Dyadic integrality predicates | 629 | 629 | 629 |
| Additional continuation checks | 0 | 11,988 | 2,881 |
| Region-search comparisons | 175,096 | 244,896 | 172,040 |
| Counted guard plus extra classifier multiplications | 1,784,543 | 1,699,104 | 1,669,933 |
| Counted guard plus extra classifier additions | 1,519,321 | 1,467,448 | 1,429,453 |

The replay graded 24,576 native pushes on stable recurring and varying command panels. The same 1,328 pulses were handled by acquired fragments in all three paths. Each acquisition and panel also preserved ten malformed-input and scoped refusals. The active table skips an unqualified width and leaves the first-push and horizon filters, certificate priority and native fallback in place. The learned gate incurs 11,988 policy-table reads. Compared with the frozen index it avoids 9,107 continuation classifications, including 36,428 exactness comparisons, 36,428 bitwise ANDs and 27,321 shifts in those classifications. The receipt distinguishes those counts and includes source arithmetic which may compile differently. No wall-time or energy conclusion follows.

## What experience supplied

The native contact law and the acquired fragment recipes come from the frozen #47 replay. The adapter supplies the decision variable, remaining mask width, and the two separate arithmetic thresholds of nine source operations each. It also supplies the minimum count of 16 observations and the frozen policy. The two acquired vocabularies chose different widths. In particular, widths fifteen and seventeen were frequent in the first and second acquisitions respectively and failed the local cost test. An unseen or weakly supported width falls through to exact search without the optional classifier. The mechanism has no text, neural inference, cached outputs or retained held examples.

For each training width, paired replays measured how many explicit multiplications and additions the optional check spared in certificate guards. A width was admitted only when the observed sum of savings in each category exceeded nine times its observation count. The derived choice therefore depends on measured history. Neither the scalar thresholds nor the feature representation was discovered. Each acquired vocabulary trained its own policy with separate frozen recipe identity. The retained activation table occupies 49 bytes per vocabulary in addition to the frozen 400-byte index; the training buckets occupied 1,176 bytes per acquisition on this host. The policy records no per-channel updates after freezing.

## Training and lifetime cost

The training replay used both prior #53 panels for each acquisition, generated 24,576 native reference pushes for grading, and observed 12,580 paired decisions. The extra no-check counterfactuals used 134,759 certificate calls, 2,000,076 source guard multiplications and 1,709,352 source guard additions, plus the recorded bucket updates and other operations. Training rows in the receipt report the indexed observation work separately, so a consumer can distinguish a replay that has already paid for those observations from one collecting them afresh. The 49 decisions themselves need a bounded table pass per acquisition.

The learned gate saved 29,171 counted guard-plus-classifier multiplications and 37,995 additions against the frozen index across the complete held workload. If that workload and saving repeated identically, charging the extra training guard multiplications alone would require at least 69 such workloads to break even in that category. That is an illustrative lower bound, not an estimate for in-app latency. A different workload may never pay back. The measurement supplies no established end-to-end advantage and does not change SOULDEX routing.

## Reproduce

Use the source archive and published Desktop runtime archive pinned by the upstream receiver. The held digests were committed before scoring. The two frozen studies remain unchanged. The runner verifies all held command streams are unique and disjoint from each other, the prior panels and the training streams. [Frozen protocol](PROTOCOL.md) · [Receipt](receipt.json) · [Upstream exact replay](../soul-weak-continuation-index/README.md)

```sh
python3.11 -B reproductions/soul-weak-continuation-economics/run.py \
  research-pr46.tar.gz SOULDEX-Desktop-0.73.0-source.tar.gz > gate-replay.json
cmp reproductions/soul-weak-continuation-economics/receipt.json gate-replay.json
```

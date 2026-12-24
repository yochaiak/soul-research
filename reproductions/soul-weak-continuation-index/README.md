# An exact continuation index for acquired WEAK fragments

The second-push index reduced committed certificate calls from 183,443 to 109,398 across both #47 acquisitions on fresh recurring and changing command panels. It eliminated 87,395 affine interval predicates and added 12,580 exact continuation classifications. All selected fragments, fallbacks and committed outputs remained exact. Coverage was unchanged at 1,244 of 24,576 pulses, or 5.06%. [Research issue #53](https://github.com/yochaiak/soul-research/issues/53)

| Acquisition and panel | Original certificate calls | Indexed certificate calls | Original affine predicates | Indexed affine predicates | Extra classifications |
| --- | ---: | ---: | ---: | ---: | ---: |
| First, recurring | 43,312 | 25,928 | 168,803 | 148,978 | 3,039 |
| First, changing | 44,251 | 25,491 | 167,010 | 145,687 | 3,106 |
| Second, recurring | 47,254 | 29,321 | 199,077 | 176,822 | 3,253 |
| Second, changing | 48,626 | 28,658 | 195,672 | 171,680 | 3,182 |

## Why candidate effort and coverage differ

Across both acquisitions and both panels, 24,576 start instances exposed 48 recipe opportunities apiece. The freeze-order diagnosis assigns their 1,179,648 opportunities to 327,168 exclusions by the remaining horizon, 567,038 exclusions by the existing command-pair mask, 140,712 exclusions by the native first-push itinerary, 144,415 exclusions by a later native itinerary and 315 exact eligible certificates. The original dispatch performed 191,619 exact certificate calls over all starts. Of those, 48,063 failed the horizon, 143,250 disagreed on a later itinerary, and 306 succeeded.

Nine eligible certificates share a start with a different eligible certificate. Seventy-six of the 306 eligible starts occur inside an earlier committed fragment and were not reached by the executor. Both dispatch versions selected the same 230 blocks, and the other 23,332 pulses used the same exact single-push fallback. Native authority matched 2,448 selected terminal fields and 188,496 committed fields. Both versions refused the ten altered inputs per panel and acquisition. The 768 distinct complete words have no overlap with the 3,968 distinct earlier words. [Frozen protocol](PROTOCOL.md) · [Deterministic receipt](receipt.json)

## How the index applies the acquired law

The #47 source observations and command-only pilot supply the acquired affine contact law, the terminal recipes and their ranked itineraries. The experiment supplies a fixed choice to index the second push, a minimum of two remaining candidates for extra classification and a horizon mask. Building the two masks takes one compile-time pass over 48 frozen itineraries. The added table uses 400 bytes per acquisition, requires no additional native observations and performs no per-channel updates. A different acquired vocabulary rebuilds the static masks.

For Context, the exact integer position denominator is 2³⁷ and command p represents the signed drive p/8. A certified prefix determines the two projected slips. Its first and second transfers update the two resident numerators, so the next command identifies a new pair of contact regions. The learned piecewise-affine lines supply those transfers. The compiled offsets and denominators agree with the quarter grid, and the pilot guards the continued projection before using it to reject a recipe. A projection outside the filter's exact applicability leaves the candidate mask intact. Every surviving recipe uses the original exact certificate and keeps its old priority. The index carries no answers from any earlier channel.

## Work accounting and limitation

In the committed path the removed interval evaluations account for 179,157 explicit multiplications and 148,156 explicit additions in the emitted guard expressions. The 12,580 continuation classifications account for another 113,220 source multiplications and 113,220 additions, 12,580 subtractions, 37,740 shifts, 50,320 bitwise ANDs and 50,320 exactness comparisons. They also perform 100,640 instrumented region-search comparisons. The committed path makes 18,546 tests of whether to enter that classifier, and 6,862 entered classifications save no subsequent certificate call. There is one extra mask lookup and intersection per successful classification. All measured classifications were exact. Across dispatch as a whole, region-search comparisons rose from 176,048 to 249,008, after accounting for skipped first-push classification.

All four acquisition and panel combinations reduce the counted source multiplications and additions when comparing the removed affine guard work against the added classifier work. Combined, those arithmetic categories fall by 65,937 multiplications and 34,936 additions. Region comparisons and extra mask and exactness work increase. These quantities represent separate operations in instrumented Rust, and the expression counts do not identify machine instructions after compiler optimization. Net runtime, resident memory and physical energy remain unmeasured. Full-start native grading uses 24,576 reference pushes, reused to verify both dispatches and the committed path. The lower candidate count leaves the coverage ceiling in place.

## Reproduce

Run on macOS arm64 or another platform with Python 3.11+, Rust and tar. The recorded run used Rust 1.97.1 and Python 3.11.13. Place this study next to the merged #47 receiver directory or pass its path with `--receiver`. The runner verifies the three receiver source hashes as well as both input archive hashes. [Pinned #47 receiver](https://github.com/yochaiak/soul-research/tree/a33cb39f8fb2bb7c2cb01415d303809ea4d9c7ed/reproductions/soul-fragment-closure-replay)

```sh
curl -fL -o research-pr46.tar.gz \
  https://codeload.github.com/yochaiak/soul-research/tar.gz/1fdae77e4bf5288c50165167cca7db335a72dc80
curl -fL -o SOULDEX-Desktop-0.73.0-source.tar.gz \
  https://github.com/yochaiak/souldex-public/releases/download/desktop-v0.73.0/SOULDEX-Desktop-0.73.0-source.tar.gz
python3.11 -B run.py research-pr46.tar.gz SOULDEX-Desktop-0.73.0-source.tar.gz > replay.json
diff receipt.json replay.json
```

The receipt names the digest of an earlier GitHub archive of the same files, so the comparison shows one different line, `researchSourceSha256`.

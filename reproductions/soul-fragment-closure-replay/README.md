# Clean receiver replay of acquired WEAK fragments

Two independently seeded acquisitions rebuilt from the merged Research PR 46 archive. Both matched the recorded acquisition and historical execution counts, and both passed a new exact admission and terminal-readout grade on 768 distinct, previously unused command channels. The fresh command populations had no complete word in common with the 3,200 distinct source, exposure, pilot and earlier held channels. The populations share a fixed command protocol and were graded against both acquisitions. [Research issue #47](https://github.com/yochaiak/soul-research/issues/47) · [Merged study](https://github.com/yochaiak/soul-research/pull/46)

| Acquisition and fresh population | Eligible certificates | Starts with indexed admission | Committed fragment calls | Pulses covered by fragments | Exact committed fields |
| --- | ---: | ---: | ---: | ---: | ---: |
| First, uniform | 108 | 107 | 75 | 430 / 6,144 | 46,312 |
| First, recurring | 97 | 96 | 64 | 376 / 6,144 | 46,656 |
| Second, uniform | 65 | 64 | 51 | 260 / 6,144 | 47,480 |
| Second, recurring | 77 | 73 | 54 | 292 / 6,144 | 47,248 |
| Total | 347 | 340 | 244 | 1,358 / 24,576 | 187,696 |

The receiver checked 1,179,648 certificate decisions at 24,576 reachable starts. All decisions matched native itinerary membership, and all eight terminal integers matched at every eligible certificate. Dispatch selected the first eligible recipe in its frozen order and matched the same native endpoint. Overlap between eligible windows explains why the executor committed 244 fragment calls after 340 starts admitted one. Those calls covered 5.53% of the fresh workload. The other 23,218 pulses used exact acquired single-push execution. Each committed fragment's full command word was absent from its acquisition exposure. Each acquisition also passed 13 certificate refusals, three dispatch refusals and four atomic native refusals.

## What the receiver verifies

The Rust authority is the released WEAK Context law. Let Q = 2³⁷. Positions are integer numerators in units of 1/Q, command p is the drive p/8, and the energy ledger uses 1/(2Q²). Native states obey r = a² + b² and s = h + d + r in integer units, where a and b are the two resident positions, r is remaining energy, s is supplied energy, h is heat and d is discarded energy. The legal command magnitudes are 1 through 16, and a Context admits at most 16 observations.

The receiver reads the two native positions before each push and recovers the first transfer from the change in the native first resident. It obtains the two slips directly from these values and classifies them with integer comparisons at the six native signed contact knots. This grade uses neither the learned motion coefficients nor the emitted certificate inequalities to determine the itinerary. A certificate is eligible exactly when its frozen itinerary matches the native prefix of the remaining commands on a graded reachable state. At a signed 2Q knot the receiver follows the public study's half-open convention. The adjacent branch expressions agree at the knot.

The scoped refusal tests start from an eligible recipe and cover invalid scope, invalid pulses, incomplete words, out-of-range residents, horizon, ledger values and a broken coupled grid constraint. A malformed state outside the native domain was tested only through these named mutations. Energy consistency alone cannot establish reachability of an arbitrary caller-supplied tuple. The demonstration covers terminal requests within the fixed-horizon Context law.

The native contact law supplies motion, events and ledger updates. The acquisition code engineers a two-fragment composition rule, integer bounds, a 48-program budget and a dispatch index. It acquires affine expressions, energy coefficients, example itineraries and certified compositions from physical observations and a command-only pilot. The frozen caps and this operator search space remain engineering inputs. Language models and SOULDEX application execution are outside this replay.

## Work ledger

- Each acquisition generated 512 native source channels with 8,192 pushes and independently generated 192 exposure channels with 3,072 pushes. Shared motion/ledger estimation consumed 1,792 source observations, with 320 for the first-contact fit and 128 for the ledger fit. Exposure examined 4,608 longer windows. Each acquisition predicted 6,144 pilot pushes using the learned law. The native pilot authority was generated only after both acquisitions were frozen.
- The first acquisition certified 134 two-push fragments, performed 221 symbolic compositions and 238 symbolic energy checks, then evaluated 317,298 exact inequalities across 49,152 command-pair/recipe index decisions. The second certified 126 two-push fragments, performed 204 compositions and 222 symbolic energy checks, and evaluated 310,599 inequalities across 49,152 index decisions.
- The frozen recipe and dispatch tables occupied 12,640 bytes per acquisition in the replay's Rust layout, including 8,584 bytes of prefix masks. Generated Rust byte counts and hashes are in the receipt. File size, table layout, resident memory and measured energy describe different quantities.
- The two native pilot grades checked 552,960 certificate candidates, found 640 eligible outcomes and covered all 48 recipes in each acquisition. The original held streams were replayed separately and matched 179,632 recorded committed fields in total.
- Fresh grading covers 24,576 native pushes across both acquisitions. Its full start scan used 194,140 indexed candidate checks. The committed subset used 184,940 of these checks across 23,462 committed blocks, including 23,218 fallback pushes. The full scan already includes the selection work for these blocks. Certificate enumeration for independent grading is accounted for separately.
- The receipt includes refusal work, native authority generation, historical dispatch, source compilation and output hashes. These counts are specific to this workload. The replay collected neither latency nor resident memory, and the WEAK energy ledger tracks the simulated law rather than physical energy use. [Protocol](PROTOCOL.md) · [Machine-readable receipt](results.json)

## Reproduce

Run from this directory with Python 3.11 or later, Rust, curl and tar. The receiver checks the two pinned archive digests before compiling, rebuilds the acquisition in a temporary directory, records emitted program and index digests, then verifies native results. The reported run executed on macOS arm64 with Rust 1.97.1 and Python 3.11.13.

```sh
curl -fL -o research-pr46.tar.gz \
  https://codeload.github.com/yochaiak/soul-research/tar.gz/1fdae77e4bf5288c50165167cca7db335a72dc80
curl -fL -o SOULDEX-Desktop-0.73.0-source.tar.gz \
  https://github.com/yochaiak/souldex-public/releases/download/desktop-v0.73.0/SOULDEX-Desktop-0.73.0-source.tar.gz
python3.11 -B -c "import run; run.RESEARCH_SHA = 'c5b323c1d8a3f3bf9ea69e3b78a13ab746679b281e8eaf9e50c0279da527901d'; run.main()" \
  research-pr46.tar.gz SOULDEX-Desktop-0.73.0-source.tar.gz > replay.json
diff results.json replay.json
```

`run.py` is frozen with the digest of an earlier GitHub archive of the same files. The command gives it the present digest, so the comparison shows one different line, `researchArchiveSha256`.

The next condition that could change the practical result is repeated terminal work with new command words that reuse longer itineraries often enough to pay for the dispatch candidates and certificate checks. In this replay exactness held on both populations, while fragment coverage remained low and differed between the two acquisitions.

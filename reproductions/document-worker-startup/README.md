# Defer document decoder imports until they are needed

The isolated candidate defers three imports without changing the worker plan, snapshot stamp, native grant, SQL, citation selection, XML parser flags or OCR policy. The frequency validator loads the corpus module once distribution starts. Office XML imports its parser when XML is actually parsed. The OCR module loads ctypes and passage chunking when recognition starts. PDF/OCR revision checks stay on their current path, and existing cache keys and extraction fingerprints remain valid. The prototype applies to Desktop source `1a14673815cd7406cda998599c4629859a8bab37`.

## Real framed worker

The paired experiment uses the same checked-in macOS sandbox profile, canonical Python interpreter, parent watchdog and streamed manifest protocol as the current Rust launcher. Each query starts a distinct Python process. A fresh frequency request reads the entire manifest, opens and validates the current SQLite index, counts and produces witnesses. An exact cached hit validates the plan and reader revision and returns the whole stored answer without requesting the manifest.

The index comes from the held public PMC benchmark. The replay selected the **17,388 PDFs** whose current local identity still matched an archived original member stamp. It used the documented source metadata recipe and the same read lock throughout. The unmodified worker prepared a disposable copy, dropping changed grant entries and refreshing 35 OCR rows under the currently available resource configuration. Preparation is outside the timed trials. Both copies started from that same completed index. Timed fresh requests did not re-ingest any files. The original snapshot and source identities were checked around the replay.

| Workload | Baseline median | Candidate median | Median paired change |
| --- | ---: | ---: | ---: |
| Fresh frequency, stable index | 111.82 ms | 103.81 ms | 7.16% less |
| Exact whole-answer hit | 68.39 ms | 46.75 ms | 31.13% less |
| Manifest request, fresh | 61.90 ms | 42.05 ms | — |

All seven alternating pairs matched exact logical responses, including citation objects, counts, bins and reader counts. The worker elapsed/ingest timestamps and peak memory are separate performance fields. Peak RSS medians were 49.56 to 45.06 MiB fresh and 30.28 to 23.56 MiB for cached answers. All seven cached pairs and six of seven fresh pairs favored the candidate. The first fresh pair ran candidate first and was slower. All samples are retained.

This is whole-worker elapsed time on the tested Mac, including process and sandbox startup, framed data transfer, SQLite, query and shutdown. The Rust broker grants and preflight/postflight filesystem scans are not part of these measurements. The headless native tests below qualify the development revision. [Paired worker observations](paired-framed.json)

## Exact controls

The small replay uses the production framed Python entrypoint on disposable text and DOCX inputs. It compares ordered citations after changing phrase order, reuses an unmodified worker's saved exact answer in the candidate, and verifies replacement of one document in a changed source manifest. The XML parser is exercised through actual bounded Office ingestion.

The OCR checker generates an image-only PDF locally. Under both original and modified release-style worker sandboxes it indexes one OCR document, returns two exact phrase counts and the same live OCR citation, and reuses the identical exact cached answer. Only the subprocess worker enters the OS sandbox. A separate outer sandbox would prevent nesting it.

## Headless native qualification

An offline build of the candidate App source passed the production Rust broker fixture on two independently prepared 260-document grants. The exact cached response reused the same ordered witnesses and skipped manifest transfer. A reordered three-phrase request changed the tied witness as the independent reference predicted. Physical file replacement rejected the old version, revocation expired the old grant, and a newly approved grant returned the exact changed counts and witnesses. The native tests establish correctness on these fixtures. The paired performance measurements above are for the framed worker on the real PMC corpus. [Sanitized native correctness receipt](public-native-proof.json)

To exercise the separate native fixture, build the App test executable offline from the patched source and pass its path to the fixture driver.

~~~sh
python3.14 -Bs qualify_native.py /path/to/native/qa/executable --work /path/to/private/scratch --ties
~~~

## Replay

The two script directories are pinned copies of `apps/desktop/scripts`, with `startup.patch` applied only to the candidate. Use Python 3.11, the repository containing the matching worker launcher and the existing local Worker dependencies. Prepare the public PMC benchmark and its completed index first, or run the two disposable checks without that corpus. The native profile paths and original data are read-only. The harness writes its own isolated cache and metrics.

~~~sh
export SOULDEX_WORKER_SOURCE=/path/to/souldex
mkdir -p baseline/apps/desktop candidate/apps/desktop
cp -R "$SOULDEX_WORKER_SOURCE/apps/desktop/scripts" baseline/apps/desktop/
cp -R "$SOULDEX_WORKER_SOURCE/apps/desktop/scripts" candidate/apps/desktop/
(cd candidate && patch -p1 < ../startup.patch)
python3.11 -BS check.py --repo /path/to/souldex --runtime /path/to/worker/dependencies
python3.11 -BS ocr_check.py --repo /path/to/souldex --runtime /path/to/worker/dependencies
python3.11 -IBS measure.py --repo /path/to/souldex --runtime /path/to/worker/dependencies --rounds 7
~~~

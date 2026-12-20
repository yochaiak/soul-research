# SOULDEX · The line that matters

[Watch the 27-second film](souldex.mp4) · [Captions](souldex.vtt) · [Inspect the four requests](../retrieval.html) · [Read the timing and accuracy record](../data/fields-grade.json)

A silent, captioned illustration of a recorded local test. The document is synthetic. Typography and motion illustrate the result. The measured workflow starts with authorized, already extracted Word text. Animation speed has no relationship to the reported wall times.

## Descriptive transcript

**00:00 to 00:04.5**  
SOULDEX can quote a named field from an attached Word file.

A stack of pages opens at an excerpt from the synthetic file `aurora-register.docx`. A line lights up. The film asks how much work it should take to find an answer already on the page.

**00:04.5 to 00:09**  
It finds the literal value in the current text and cites its line.

The first recorded question appears. “What is the "Retest interval" in the attached document?” The highlighted line reads “Retest interval: 37 ticks”. The value is quoted directly from that document. This establishes what the file says. It cannot verify the real-world truth of that statement.

**00:09 to 00:13.5**  
The model-backed workflow took 82.877 seconds in total.

Eight numbered dots stand for the eight local model calls across four previously unseen requests. SOULDEX 0.71.0 used its local Gemma 4 12B worker for document ranking and answer generation. It returned all five required values correctly.

**00:13.5 to 00:18.5**  
Exact lookup took 0.076 seconds in total, with zero model calls.

The exact field route introduced in SOULDEX 0.72.0 returned all five values correctly. The two totals are the measured elapsed time across the same four requests, rounded to the nearest millisecond. They include the model-backed workflow on one side and direct field processing in the renderer on the other. These timings do not include acquiring or extracting the documents.

| Four-request test | 0.71.0 model-backed route | 0.72.0 exact route |
| --- | ---: | ---: |
| Total wall time | 82,877.007 ms | 76.340 ms |
| Model calls | 8 | 0 |
| Correct required values | 5 of 5 | 5 of 5 |
| Exact line-sized locators | 0 of 5 | 5 of 5 |

**00:18.5 to 00:23**  
A separate check traced every citation back to the current source.

The release replay covered 56 authored requests. A row of marks separates the 51 handled directly from the five that correctly fell through to the normal workflow. All 62 source references matched. The check also covered conflicting, empty and absent values and response limits. The 56 count covers a validation replay. Only the four selected requests contributed to the timing comparison.

**00:23 to 00:27**  
These timings apply only to the four tested field requests.

The film closes with “Find the value. Check the line.” The previous workflow cited wider sections. The direct route identified each exact line. Open-ended questions still use the usual document workflow and may require a model. A conventional exact lookup can provide this benefit. The comparison establishes no general speed advantage for other tasks.

[Review the synthetic inputs and quoted spans](../data/fields.json) · [Inspect the release replay](../data/fields-replay.json)

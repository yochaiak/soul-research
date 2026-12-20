# Your first SOUL experiment

**Can a four-byte lesson help another copy of the same program predict a light?** Start with [the local lab](../soul-demo.html). A first run has six steps. There is no account, remote inference or model download.

Open the extracted `soul-demo.html` in a browser with JavaScript, WebAssembly and local workers. The file contains the Engine, the generator and a separate checker. Keep the rest of the Research folder nearby for the reports and audit replay. A repository file viewer may show the HTML source. Open your local copy to run it.

## One panel, six steps

1. **Learn.** Try the seven switches below the opening question. The highlighted point and light show an actual reading from A’s first training panel. Choose **Begin experiment**. A and B each receive nine panels of 128 readings. A third source learns separately for C. The control sees no history.
2. **Choose.** Select **Inspect all nine lessons**. A finds singles and pairs. B finds singles and triples. Close the dialog, then keep **A → B**, **64** and **Matched family**. You control which lesson will fit the target.
3. **Transfer.** Choose **Transfer lesson**. Read `01 07 09 06` as format 1, seven inputs, nine panels and the sizes of the groups A detected. [Decode the packet](TEACHING.md). B still needs to discover which switches matter on the new panel. The target does not exist yet.
4. **Predict.** Choose **Generate & predict**. A separate worker draws fresh wiring. Every method sees the same 64 settings in the same order. Choose **Review observations** to inspect them. A prediction requires agreement among every surviving explanation under the selected assumptions.
5. **Reveal.** Choose **Reveal results**. A panel is solved only if every hidden answer is correct. The comparison shows how many more or fewer correct, wrong and withheld answers B produced with the transfer. Check what the conventional learner achieved with the same examples.
6. **Compare.** Choose **Remove lesson**, then **Restore lesson**. The original comparison stays fixed. The cards below it show the replay on the exact same observations. Open **Inspect a prediction** to read the calculation for an individual light. The first error is selected if there is one, followed in priority by a refusal, then the first hidden setting.

The four visible roles use independent WebAssembly memories. Two additional copies train C’s source and preserve the original recipient comparison. A single full example already exposes every interaction size in this version. Knowing that the two trained copies always receive opposite families would also reveal the donor’s family. These choices limit what the experiment can establish.

## Read a result

| What you see | What it means |
| --- | --- |
| **Solved** | All 64 hidden lights were correct, or all 96 with the smaller observation budget. |
| **Wrong** | The remaining rules agreed on an answer that failed when checked. A misleading lesson can do this. |
| **Withheld** | Multiple outcomes remain possible or no explanation in that family fits. |
| **No answers** | The method withheld every hidden light. Its error rate has no denominator. |
| **Rank** | The number of independent constraints in a surviving family. A dash means none survived. |
| **Replay verified** | The repeated decisions agreed with the saved control. A correctly repeated failure still counts as a failure. |

Try **Reversed family** with **Keep both** to see the role of competing explanations. Try **Hidden change** to see how a change invisible to every observation can affect a forecast. At 32 observations the 43-parameter triple family cannot be fully determined.

For a separate recorded study with independently chosen histories, visit [the learning audit](../studies/learning/explore.html). Its conventional learner matched the receiver’s decisions using half the source readings. The switched environment produced 642 wrong transfer predictions. [Read all outcomes and limits](../studies/learning/FINDINGS.md). The [order study](order.md) is a separate historical experiment.

## Reproduce a result

Choose **Save receipt** or open **Runs** and save the whole session. Keep the original JSON. **Replay receipt** on the opening page runs the Engine on those saved inputs. Use the [independent Python check](browser-verifier.md) to regrade the result. A receipt includes browser and timing information. Inspect it before sharing. Reloading or closing the tab clears the in-memory history.

## If a browser blocks the file

Run the following from the extracted Research folder, then open the loopback address it prints.

```sh
python3 -B tools/preview.py
```

The preview listens only on your computer. Stop it with Control-C. If **Run stopped** appears, the lab did not accept a result. Keep the message and retry with the matching kit in a browser supporting WebAssembly and workers. Leave browser security settings intact.

Use Tab to move between actions, Space to flip a switch, Escape to close a dialog and arrow keys to navigate hidden settings. The lab follows the system’s reduced-motion preference. Tables can scroll horizontally. The five-minute goal includes acquisition, verification, setup and the first checked removal. The full study replay is separate.

## After your first run

A clear report of a failed step helps the next person. [Share a reproduction](../CONTRIBUTING.md) or [support independent maintenance on GitHub](https://github.com/sponsors/yochaiak). All examples are available without sponsorship.

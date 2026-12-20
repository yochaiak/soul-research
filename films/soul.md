# Can intelligence emerge from mathematics alone?

[Watch the 58-second film](soul.mp4) · [Captions](soul.vtt) · [Experience trial 131](../index.html#experiment) · [Open the record](../data/trial131.json)

A silent, captioned animation of one deliberately selected trial from an exploratory study of 256 donors. The question is the project's long-term ambition. The experiment tests whether one engine can pass a useful mathematical constraint to another.

## Descriptive transcript

**00:00 to 00:05**  
SOUL is an open investigation into how computers learn.

The question “Can intelligence emerge from mathematics alone?” appears beside a rotating ring. Its long and short marks encode the 128 light values in the eighth lesson. The fine threads illustrate the question.

**00:05 to 00:10**  
Can one SOUL engine teach another a mathematical pattern?

Two rings separate. A and B run identical code in separate processes. Each has its own memory and sees its own nine complete examples. The marks around each ring encode that engine's first example.

**00:10 to 00:15.5**  
A sees every setting of seven switches. Only single effects appear.

A grid shows one light for each of 128 switch settings in order. Filled circles mean on. Hollow circles mean off. A sees seven successive panels with individual switch effects.

**00:15.5 to 00:19.5**  
Lesson eight reveals an interaction between switches.

The eighth grid turns vermilion. A detects pair effects for the first time. The software supplies the mathematical representation and the procedure for extracting these effects.

**00:19.5 to 00:23**  
After nine lessons, A can export the effect sizes it has seen.

The ninth panel shows individual effects again. A remembers both sizes because it keeps every size observed across the nine panels.

**00:23 to 00:29.5**  
We chose A as the donor. B receives four bytes before the test.

Four values travel from A to B. The bytes are shown in hexadecimal.

| Byte | Meaning |
| --- | --- |
| `01` | Format version 1 |
| `07` | Seven switches |
| `09` | Nine complete lessons |
| `06` | A mask recording individual and pair effects |

The first three bytes describe the format and training context. The last summarizes what A observed. The packet omits which switches interacted, coefficient values and old answers. Four bytes describes the payload alone. Training A required 1,152 light readings. B had its own 1,152 readings.

**00:29.5 to 00:34**  
On a fresh panel with singles and pairs, B sees 32 readings.

The experimenters chose this relationship between the donor and the target. A separate generator drew the new panel after transfer. Black squares mark the 32 observed settings. Hollow circles mark the 96 hidden settings.

**00:34 to 00:38.5**  
With that restriction, B gets all 96 hidden lights right.

B assumes the new panel uses the same effect sizes. It fits the new observations and predicts where every remaining explanation agrees. All 96 circles turn green. The recorded receiver made no errors and withheld no answers.

**00:38.5 to 00:42.5**  
A control with no history withholds every hidden answer.

The same 32 observations remain visible. All 96 circles are empty again. This is a separate unrestricted control. For comparison, B using only its own earlier history got 9 right, 7 wrong and withheld 80.

**00:42.5 to 00:47.5**  
Another panel uses triples. The same packet leads to 48 errors.

The generator drew a second target with individual and three-switch effects. B again sees 32 readings. They fit the wrong assumption. Green dots mark the 48 correct predictions and vermilion crosses mark the 48 errors. B withheld none.

**00:47.5 to 00:53**  
A conventional learner independently matches every prediction.

Two rows display identical results, including the errors. The conventional method used a known upper limit on interaction size to read 64 lights per lesson. It recovered the same information independently, without receiving A's packet. Across both conditions it matched the transferred predictions in every trial.

**00:53 to 00:58**  
One chosen example. Explore all 256 trials and challenge the result.

The question returns to the viewer. The film credits independent researcher Yochai Akoka. In the full study, the receiver solved 81 of 256 matched panels completely and none of the 256 switched panels. The observed transfer depends on a supplied assumption about the next environment.

[Explore every recorded trial](../studies/learning/explore.html) · [Read the audit and limitations](../studies/learning/FINDINGS.md) · [Try a separate fresh experiment](../soul-demo.html)

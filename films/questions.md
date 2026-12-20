# Can a machine teach another how to ask better questions?

[Watch the 36-second film](questions.mp4) · [Captions](questions.vtt) · [Try the recorded study](../questions.html) · [Read the six traces per target](../data/questions.json)

A silent animation of a bounded experiment. The film follows recorded choices and measurements. Animation speed is illustrative. This study transfers procedures for choosing observations. The [four-byte experiment](../index.html#experiment) and the [live lab](../soul-demo.html) follow separate protocols.

## Descriptive transcript

**00:00 to 00:04**  
Can a machine teach another how to ask better questions?

A ring marks all 128 addresses in a selected target. Seven dots mark addresses visited by the acquired procedure. Curved threads connect successive visits. The curves illustrate their order. Their length carries no measurement.

**00:04 to 00:09**  
A machine learns a procedure. The old answers stay behind.

The branches on screen show the recorded program from the rotating history. People provided the operations, candidate search and exact check. The machine combined the operations using 752 earlier observations across 16 tasks. The receiver got the program without the old answers, search state or source tables. From the current query index, dimension and visible context the program proposes where to look next.

**00:09 to 00:14**  
On this target, seven questions give seven independent clues.

A grid shows the 128 addresses of selected target 39, `v2-rotating-t-06`. In order, the program visited 78, 72, 68, 92, 108, 12 and 76. Each address reveals a binary equation about the current seven hidden bits. These seven equations determine a unique answer. An exact solver checks independence and the result. If necessary a fixed fallback keeps asking until the answer is unique or the addresses run out.

**00:14 to 00:18**  
Erase the procedure and it takes 69. Swap donors and it takes 76.

Three rows show an observation per dot. On the same target, the retained procedure needed seven observations and pooled synthesis also needed seven. Erasure, the later conventional menu and direct computation took 69 each. A procedure from a different history took 76.

**00:18 to 00:22**  
On another target, both transfers make the search longer.

On target 8, `v2-gray-t-07`, numbered dots show the addresses in query order. Erasure takes five observations, the acquired procedure six and the other donor seven. Each recovers the same answer. The damage here is extra work.

**00:22 to 00:27**  
The learned programs ask 6.8% fewer questions than after erasure.

The chart now covers all 160 targets. Five acquired programs differed in syntax and observed queries from every program in the supplied complete menu. The acquired method used 7,474 observations versus 8,020 after erasure. The savings are relative to that erased control. The other donor took 8,205. The later conventional menu took 7,878 and pooled synthesis took 7,549. Direct computation took 8,020. The search was bounded by the supplied language, 13 nodes per expression and up to 1,500 attempts per stage.

**00:27 to 00:32**  
Include learning and verification. Direct computation wins.

Bars now show median total process CPU across three runs of the same panel. The acquired method took 490.386 ms, erasure 7.937 ms, the other donor 485.166 ms, the conventional menu 12.469 ms, pooled synthesis 670.447 ms and direct computation 5.891 ms. The menu and direct control come from the later version on this same panel. The others are from the original version. The cost comparison includes acquiring, checking and using each method.

**00:32 to 00:36**  
All six methods agree. What would you ask next?

The 160 dots follow archive order. The 141 filled dots show unique solutions. For the 19 outlined dots every address was checked and there was insufficient information to identify a unique answer. No method returned a false solution. This evidence supports bounded transfer of a procedure for choosing observations. Spontaneous learning, scientific novelty and general computational superiority remain open.

[Original acquisition protocol](../data/procedure-protocol.md) · [Later protocol](../data/procedure-economical-protocol.md) · [Source record](../data/cycle13-sources.json)

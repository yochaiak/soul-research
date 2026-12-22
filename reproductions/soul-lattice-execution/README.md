# SOUL compiles acquired hinge laws onto an integer lattice

SOUL generates a compact immutable Rust operator from an acquired exact scalar hinge law. The signed WEAK example learns its coefficients, six rational knots and seven affine regions from a passive stream of 103 legal pushes with 96 distinct observed coordinates. The prior public construction supplies the selected scalar slip coordinate. The lattice compiler receives the acquired program, a trusted domain and piece bound, the input grid, and the current scope identifier. It inherits that law certificate. The scope identifier carries an epoch chosen by the caller. The operator does not infer authorization for an unobserved change from that identifier.

## What the learned program executes

Each rational kink starts a new integer cell at the ceiling of its coordinate. A breakpoint exactly on the lattice can belong to either cell because the acquired hinge program is continuous there. On a cell the transfer has form `(a*x+b)/d`. A checked range clipping step uses the rational endpoints to determine the coordinates whose outputs fit in signed 64 bits. Interior coordinates give integral outputs precisely when `a*x+b` is divisible by `d`. Let `g = gcd(a,d)`. If `g` divides `b`, the output-eligible inputs form one residue class with period `p = d/g`. The compiler solves for that class once using a modular inverse. Each admissible cell stores its first eligible coordinate, the output at that coordinate, its period and the signed output change per period.

A query in an ordinary cell subtracts its first eligible coordinate and computes its position on the residue class. Binary periods use a mask and a shift. Other periods precompute `m = floor(2^64/p)`. The high word of `n*m` for an unsigned coordinate offset `n` lies between `floor(n/p)-1` and `floor(n/p)`. Its remainder calculation accepts precisely a leftover of zero or one period, correcting the index in the second case. The resulting integer index is multiplied by the stored output change and added to its anchor. No query uses rational arithmetic or a division instruction on the measured arm64 build.

Empty and overflow regions carry explicit refusal cells. A period spanning the whole input word can reduce to one eligible coordinate. If an admitted output stride exceeds signed 64 bits, at most two eligible outputs fit in the signed output range. The compiler emits those as singleton cells. Before evaluation, the operator also checks the caller's scope, the raw input grid and the certified domain. The raw WEAK input is a signed fixed-point slip numerator. Its low two bits must be zero, and division by four is a signed shift. Growth in application state, the second contact and the energy ledger are outside this first-contact receipt.

## Executed checks

One published WEAK program and twelve generated certified programs exercised **21,973 calls**. All **17,418 accepted outputs** matched exact authority values. The remaining calls produced 13 scope refusals, 2 grid refusals, 20 domain refusals, 4,456 nonintegral refusals and 64 overflow refusals. The generated programs exercise rational hinges, both signs, positive and negative range clipping, an empty congruence class and the largest 64-bit period.

The WEAK operator occupies 384 bytes on the tested arm64 target. Its seven cells use 48 bytes each and the header uses 48 bytes. It verified 16,384 real first-contact receipts from a held trace of the published native runtime. These contain 8,975 distinct coordinates absent from acquisition. Another 27 checks exercise boundaries against the exact acquired law. The assembly audit records 118 instructions in the compiled evaluation routine and zero division instructions. The counted allocator observed zero heap allocations during all verification and timed operator calls.

The receipt records acquisition, compilation, warm timing and process memory separately. One device-local trial measured a warm median of 4.54 ns per WEAK call, including the scope, grid, domain and eligibility checks. The whole Rust test process also holds the verification corpus. The acquisition trace emits 112 contacts and the learner reads 103 before it has the bounded shape certificate. The timing measurement covers repeated local calls, without app execution or energy measurement. [Measurement receipt](results.json)

## Replay

Supply the study source with `soul.py` from the public SOUL Research hinge study and the published SOULDEX Desktop 0.73.0 source archive. The runner extracts only the vendored portable runtime source. Python 3.11 and Rust compile the exact data and executable. The macOS run also measures process resident size and checks the executable's disassembly. [Published hinge study](https://github.com/yochaiak/soul-research/tree/main/reproductions/soul-dynamic-hinges) · [Published Desktop source](https://github.com/yochaiak/souldex-public/releases/tag/desktop-v0.73.0)

```sh
python3.11 -B run.py --study /path/to/reproductions/soul-dynamic-hinges \
  --archive /path/to/SOULDEX-Desktop-0.73.0-source.tar.gz > local.json
```

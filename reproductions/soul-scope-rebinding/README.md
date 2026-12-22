# SOUL rebinds learned tensor slices across raw coordinate schemes

A source grid supplies a learned sparse tensor interaction. Later SQLite scopes use opaque column names, unrelated coordinate origins and strides, independently reflected axes, and possible axis swaps. Their additive axis laws also change. SOUL derives the raw affine rank grids and uses current mixed-difference observations to bind the tensor. It then recertifies each borrowed projected slice against the current raw values in the same pinned read.

## Acquired geometry

For rank x, define h_i(x)=max(0,x−i). The source interaction is acquired by applying first differences at the leading edge and second differences at interior positions. Integrating along both axes gives

    f(x,y) = f(x,0) + f(0,y) − f(0,0)
             + sum_i,j C_ij h_i(x) h_j(y).

The source supplies four nonzero acquired interaction terms. SOUL learns their weights and coordinates from current raw values. Target axis order, directions, origins and strides are never given to it. It inspects the primary-key columns, derives each numeric rank sequence and checks dense occupancy and an exact affine progression. It projects the original interaction under the eight supplied axis-swap and reflection possibilities. For a reversed rank, subtracting the value at rank zero transforms h_i(N−r) into −r+h_{N−i}(r) for i>0, or −r for i=0. Additive nuisance terms vanish under the tensor differences.

The inquiry chooses a mixed coefficient site that maximally splits the remaining predictions, with at most eight current probes. A correspondence becomes unique when current observations leave one candidate. That result concerns the supplied family and the observations seen. Certifying a requested row always requires its own current evidence. When several mappings remain, an identical projected program from all of them can still be certified. Exact symmetry therefore leaves ambiguous geometry visible.

## Current slice proof

For a fixed raw rank x, a borrowed row describes the interaction f(x,y)−f(x,0)−f(0,y)+f(0,0). The retained cache holds canonical projections at specific positions and axes. To rebind a row, SOUL subtracts the canonical projection at the new rank-zero anchor and applies the free-axis reflection algebraically when needed. A pinned SQLite query independently counts nonzero first-edge and interior second differences of the current raw row minus the current rank-zero row. If that cardinality equals the expected nonzero count, local stencil probes must also agree at every expected site. Cardinality and equality on that set prove equality of the entire projected coefficient vector. The current raw axes then supply the additive contribution to every requested result.

A hidden triangular product can preserve the orientation witnesses while changing a row. The affected row's stronger local evidence withholds the stale program. To the right of the disturbance, active hinge contributions cancel and the row can still certify. Another control changes a projected coefficient while preserving its support count. Its row is rejected by the coefficient checks. Unknown geometry, unresolved differing projections and failed row certificates use bounded exact point authority inside the established pin. Missing raw points produce explicit refusals. Each new request obtains its own current evidence, including after a writer commits during an already pinned read.

## Standalone measurement

Three seeded streams create 120 SQLite scopes including the acquired sources. The 126 target requests return 3,507 exact answers and three correct missing-point refusals. SOUL certifies 531 projected rows and executes 3,069 requested results from them. The other 441 requested positions go to exact raw authority, including the three refusals. Every certified row is independently checked at all 25 vertical ranks in addition to the held output checks.

- All 72 affine-rebound scopes identify their generated orientation and certify all 2,592 requested outputs, despite new raw names, origins, strides and additive axis laws.
- All nine hidden new interactions preserve current orientation probes. Each affected row uses exact authority, while the two surrounding rows certify. All nine same-support changes are caught by exact coefficient probes, and all nine returns restore the whole requested set of rows.
- Each of nine mid-read commits leaves the old pinned outputs coherent. The following read renews its observations and rejects the changed row.
- A separate exactly symmetric scope retains all eight correspondences while certifying six identical projected rows and all 36 requested outputs. The learner assigns no unsupported unique orientation.

The main streams reuse 499 canonical projections first acquired in an earlier raw scope, out of 593 projection-bank hits. The 16 packed retained projections use 3,072 payload bytes. Observed CPython allocation sizes for the projection container are 8,152–8,292 bytes, and 15,496–15,580 bytes for the retained projections plus the learned tensor and orientation programs. The measured SQLite scopes use four logical 4,096-byte pages, with actual main, WAL and shared-memory sizes recorded separately.

The ledger includes 74,997 inserted rows, nine concurrent point writes, 161,244 rows represented in axis inspection, and 80,622 row identities represented in density queries. The support queries inspect 13,950 current row/rank-zero pairs. Source acquisition evaluates 1,728 mixed sites across three sources, and target binding probes another 307. The reported 9,532 exact raw point lookups include source acquisition, probes, current axes and bounded authority. The JSON also records stencil evaluations, projected arithmetic, SQLite VM activity, evictions, file creation, acquisition and read time. Logical rows and VM activity are counted separately from physical file bytes. The authoritatively required axis and row inspections are included in the accounting.

## Reproduce

```sh
python3.11 -B rebinding.py > local.json
```

The driver uses the Python standard library and SQLite with WAL, STRICT table and window-function support. It creates its own temporary SQLite files in the working directory. Hidden workload construction and independent full-row grading are outside the timed learned execution. Source and target test programs operate only on authorized local files.

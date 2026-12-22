# SOUL learns an exact two-dimensional interaction program

The source is a current integer grid on coordinates 0…32 by 0…24. From raw point observations, the learned program acquires two one-axis laws and a sparse set of interaction coordinates and weights. Thirty hidden changes preserve the previous one-axis observations and interaction witnesses. Each hidden change adds nine exact interaction sites and raises its held center value by 84. The recovered coefficient table in each case has a nonzero two-by-two minor, so the combined interaction has rank at least two.

## Tensor identity

For an integer sequence u on 0…N, let T[u](0)=u(1)−u(0), and let T[u](i)=u(i+1)−2u(i)+u(i−1) for 1≤i<N. Write h_i(x)=max(0,x−i). Summing the adjacent differences gives

    u(x) = u(0) + sum_i T[u](i) h_i(x).

Apply this along the two grid axes. With the axis operators T_x and T_y, the coefficients A_i=T_x[f(·,0)](i), B_j=T_y[f(0,·)](j) and C_ij=(T_x T_y f)(i,j) give the exact identity

    f(x,y) = f(0,0) + sum_i A_i h_i(x) + sum_j B_j h_j(y)
                    + sum_i,j C_ij h_i(x) h_j(y).

The grid, stencil and arithmetic are supplied. Nonzero coefficient coordinates, weights, additive separability and the resulting executable program are acquired from observed current values. A zero mixed coefficient table certifies additivity over the whole grid. The executor uses the acquired horizontal hinges to compile current vertical weights for each requested horizontal coordinate and combines them with the acquired vertical law. All current requested grid outputs use this composed program.

## Transactional evidence

Changing one raw value by d changes each affected tensor coefficient by d times the product of the two stencil weights. The stencil for either axis contains at most three points, so one changed raw point touches at most nine interaction coefficients and at most three axis coefficients on each applicable boundary. Each SQLite trigger updates only those indexed slots. The same transaction maintains raw and coefficient cardinalities and prunes zero coefficients. Temporary holes are represented internally by zero values for maintenance. A complete grid is required to use the learned program. The SQL row-value bound protects the exact integer updates against overflow.

At handle qualification an independent calculation recalculates both axis laws and the entire tensor coefficient table from current raw values. It checks the trusted table and trigger definitions, stencil and root counts. Ordinary acquisition pins a WAL read on that same SQLite connection and checks its version and file identity. It reads the current sparse coefficient rows and one fresh origin point. A foreign commit stays outside an already pinned snapshot. The following read notices the changed same-handle SQLite version and uses bounded exact authority, or refuses an unavailable raw value, until requalification. A later reopened handle performs an exact audit. This authority applies to proper SQLite transactions and the trusted producer handle. Direct file tampering and a compromised producer fall outside that contract.

## Standalone evidence

Three generated traces contain 225 reads for 16,200 requested values. The independent grader checks all 825 points of every acquired model. The read path returns 16,169 exact results and 31 correct missing-point refusals. Across 162 certified requests it acquires 1,419 indexed coefficient rows and 162 fresh origins, then returns 11,664 outputs through the acquired program. The remaining requests use 4,536 bounded raw point lookups. All 30 hidden products are added and removed exactly, and all 30 point deletions and restorations behave as scoped. Thirty commits made during pinned reads preserve the pinned data, with exact authority and requalification on the next reads. Three dense coefficient catalogs reach the term limit and use bounded authority. Three reopened handles recertify. A separate foreign coefficient mutation leaves both the current and reopened handles unqualified and returns eight exact authority results.

The recorded producer applies 8,562 raw mutations in 162 transactions with an upper bound of 71,691 affected interaction slots and 1,110 affected axis slots. SQLite records 143,370 updated rows including trigger work. The explicit audits read 27,225 raw rows, 3,420 stencil rows and 378 current coefficient rows, and evaluate 29,664 coefficient slots. The composed read program calculates 22,854 horizontal and 14,461 vertical hinge values, processes 16,398 slice contributions, stores 13,722 compiled slice coefficients across requests and executes 33,051 final vertical terms. The JSON records exact separate setup, owned-write, audit and read wall times. Foreign writer time is also recorded because those transactions overlap the pinned-read timings.

At the storage inspection, each logical database has ten 4,096-byte pages. With SQLite's dbstat enabled, raw data occupies 16,384 allocated bytes and the coefficient, stencil and profile tables occupy 4,096 bytes each. The live WAL files are about 989–1,022 kB and the shared-memory files are 32,768 bytes. The report keeps logical page allocation and actual main, WAL and shared-memory file sizes. No hardware-energy measurement is made.

## Reproduce

```sh
python3.11 -B interaction.py > local.json
```

The program requires SQLite with WAL and STRICT table support. It creates its own temporary databases. The optional dbstat module adds table-level storage measurements. The independent correctness grading and generation of the mathematical workloads run outside the timed reader and writer paths.

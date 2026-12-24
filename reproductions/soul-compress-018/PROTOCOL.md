# COMPRESS-018 · Exact rules between table columns

Many tables contain columns that follow from others, such as `Total = A + B`. This study asks two separate questions about public CSV files:

1. **Do such rules make compressed files smaller?** A column that follows from others is left empty. The file keeps the rule and the rows that break it.
2. **Does SOUL Engine 0.4.0 find rules that simpler searches miss?** Only the bytes that the simpler searches cannot save count as the Engine's own contribution.

This file, the table list, all programs and their digests are fixed in [protocol.sha256](protocol.sha256) before any of the new tables is packed or compressed. They are scored once.

## Tables

The program was developed on the 144 public tables, from 47 publishers, of the [Engine's own study](https://github.com/yochaiak/soul-engine/blob/v0.4.0/docs/EXCEPTIONS.md#what-was-measured). The new tables come from the public Socrata catalog, saved on 24 December 2026 with 43,147 entries. [draw.py](draw.py) chose them without opening them:

- It leaves out every table that an earlier study used or read about (4,008 identifiers), every publisher that supplied a development table and every demonstration site.
- It accepts only tables with a stated open licence.
- It orders the rest by the SHA-256 of `COMPRESS-018/` followed by the table's identifier, and downloads in that order in the publisher's own CSV export.
- It keeps exports of 20,000 to 4,000,000 bytes, at most three per publisher in each group, until each group has 40 tables.

The groups are **financial** (the name matches a fixed list of words such as budget, invoice, expenditure, tax or grant) and **general** (any name). [sources.json](sources.json) lists every table with its publisher, licence, address, size and digest. The tables themselves are not republished.

## What was known before

On the 74 development tables of up to 3 MB, an earlier version of the program made SOUL Compress archives 16.7% smaller in total than without rules. Adding the Engine to the other finders saved 107 bytes of 5.4 million, all in one table. A correction of the simple search then removed that difference. Many development tables were chosen because their descriptions state a rule, so these numbers say little about tables in general. The new tables were not chosen that way.

Two changes followed from development tables in the publishers' download format: negative amounts written as `$-1.50` are read as numbers, and a rule may now miss half of the rows instead of a quarter, because rounded parts often miss a rounded total by one unit.

## Transform

`tablepack` ([source](pack/src)) reads a CSV, looks for rules, and writes a container called SRT1.

- **A rule** computes one column from up to three others, or from the row number: a copy, a sum or difference with constant factors, a square, a product, a ratio or a rate. One search also tries totals over longer runs of columns. Numbers with a currency sign, thousands separators, parentheses, percent signs or fixed decimals, and six date formats, count as numbers.
- **A rule must give the exact text of the cell,** including trailing zeros and quotes. Cells it does not predict are stored in full, or as a difference in the last decimal place. A rule may miss at most half of the rows.
- **Rules are chosen without circles** by their estimated saving. The estimate only chooses. Every size in the report is that of a complete archive.
- **Two layouts are written:** `row` keeps the order of the original, `col` stores one column after another. Each also exists without rules, which separates the effect of the layout from the effect of the rules.
- **When it does not apply,** for example with ragged rows, the table is refused and counts with its ordinary archive.

[unpack.py](unpack.py) restores the original file. It is written in another language and shares no code with the encoder.

The scored programs are `tablepack` built from this source with `cargo build --release` (Rust 1.97.1, binary SHA-256 `2c80d8b6b607b7b19af9c75c1a32b30244ff6a609085df06491bca23ca8edf2d`) and SOUL Compress 0.2.0 at commit `5b22264` (`3b887f82fa69a680aa4b2aa0f6c7b04187c67e6181220d7434b9289ed6b85c83`), with xz 5.8.4 and Zstandard 1.5.7.

## Finders

The Engine and RANSAC receive the same columns, the same rows and the same limit: at most one exception in seven on a first look at 200 rows, then one in eight on up to 10,000 rows. The simple search looks at 200 rows and accepts up to one half. Every rule of every finder is then checked on every row.

| Finder | What it does |
| --- | --- |
| Engine | `soul_runtime::robust` of SOUL Engine 0.4.0: weighted sums of up to three columns and polynomials up to degree two |
| Simple search | Reads candidate sums, differences, products and constant ratios of pairs and triples from a few rows and counts matches |
| RANSAC | Fits the Engine's families of rules on 2,000 random draws of rows |
| Long sums | Tries totals over neighbouring columns and exact elimination |

Nine combinations are scored: each of the first three alone; simple + RANSAC; simple + Engine; all three; simple + RANSAC + long sums; the same with the Engine in place of RANSAC; and all four.

## Comparisons

Each container and each original is archived by SOUL Compress 0.2.0 (`--method cm`), `xz -9e` and `zstd --ultra -22 --long=27`. SOUL Compress is not public, so others can reproduce only the xz and zstd sizes. Every archive is unpacked again and compared, and every container is restored to the original file.

For each file and codec:

- **Without rules** is the smaller of the ordinary archive and the `col` layout without rules.
- **With rules** is the smallest of those two and both layouts with the rules of one combination.
- **Row order only** compares the ordinary archive with the `row` layout with rules, and keeps the smaller. This is the simplest form a product could use.

## Decisions

Fixed before scoring, for SOUL Compress archives and separately for each group:

1. **Rules help** if all four finders together make the total at least 3% smaller than without rules.
2. **The Engine helps** if adding it to simple + RANSAC, or to simple + RANSAC + long sums, makes the total at least 0.1% smaller. The bytes are reported in either case. What it adds to the simple search alone is also reported, next to what RANSAC adds, but does not count as its own contribution.

Also reported: every file, the share of files that become at least 1% smaller, the median change, xz and zstd, and the time of every step on a shared computer.

A container or archive that does not restore exactly is a failure of the study, not a file to leave out. A table on which the program fails or needs more than 30 minutes counts as refused and is named. Nothing is changed or repeated after scoring. If a defect of the scoring scripts makes a repetition necessary, both runs are reported.

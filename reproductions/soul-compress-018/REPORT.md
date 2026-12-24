# COMPRESS-018 · Exact rules between table columns

**Rules between columns made 80 new tables 2.1% smaller in total. That is less than the 3% set in advance, so the claim is not confirmed. SOUL Engine contributed nothing of its own.**

- **Rules:** SOUL Compress archives shrank from 4,970,429 to 4,867,456 bytes. Financial tables became 2.5% smaller and other tables 1.9%.
- **A few tables gain a lot, most gain nothing:** 27 of 80 became at least 1% smaller, the best one 40.5%. For 43 nothing changed.
- **Engine:** adding it to a simple search and RANSAC made the archives 12 bytes larger. Adding it to all other searches made them 57 bytes smaller. The bar was 0.1%, at least 1,400 bytes in either group.
- **Exactness:** all 344 containers and all 1,035 archives restored their originals byte for byte.

[Protocol](PROTOCOL.md) · [Tables and licences](sources.json) · [Frozen before scoring](https://github.com/yochaiak/soul-research/commit/529bf17d8e6ea4636844facdbba54d230a5965d0)

## Totals

A column that follows from others, such as `Total = A + B`, is left empty. The file keeps the rule and the rows that break it. All sizes are complete archives in bytes.

*Without rules* is the smaller of the ordinary archive and one with the columns stored one after another. *With rules* may also use the rules, in either order. *Engine's own* is what the Engine saves beyond the simple search and RANSAC.

| Archive | Group | Ordinary | Without rules | With rules | Change | Engine's own |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| SOUL Compress cm | Financial | 1,420,184 | 1,407,898 | 1,372,969 | **−2.5%** | −9 |
| SOUL Compress cm | General | 3,590,316 | 3,562,531 | 3,494,487 | **−1.9%** | −3 |
| SOUL Compress cm | Both | 5,010,500 | 4,970,429 | 4,867,456 | **−2.1%** | −12 |
| xz -9e | Financial | 2,255,036 | 2,044,180 | 1,994,340 | **−2.4%** | −16 |
| xz -9e | General | 5,006,136 | 4,731,360 | 4,620,216 | **−2.3%** | 260 |
| xz -9e | Both | 7,261,172 | 6,775,540 | 6,614,556 | **−2.4%** | 244 |
| zstd -22 --long | Financial | 2,393,616 | 2,139,732 | 2,087,602 | **−2.4%** | −21 |
| zstd -22 --long | General | 5,141,830 | 4,816,570 | 4,679,697 | **−2.8%** | 154 |
| zstd -22 --long | Both | 7,535,446 | 6,956,302 | 6,767,299 | **−2.7%** | 133 |

**For SOUL Compress the gain comes from the rules, not from the layout.** Storing columns one after another without any rule made its archives 4.2% larger in total. It helped xz (−5.3%) and Zstandard (−6.4%).

**The simplest form** keeps the original order and tries each file with and without rules. It gave 4,908,415 bytes with SOUL Compress, 2.0% below the ordinary archives.

**Keeping the smaller archive matters.** Rules were chosen in 41 tables. Always using them would have made three of these larger, one survey by 5.7%.

## Who finds the rules

SOUL Compress archives, in bytes:

| Rules found by | Financial | General | Both | Change |
| --- | ---: | ---: | ---: | ---: |
| Nobody (without rules) | 1,407,898 | 3,562,531 | 4,970,429 |  |
| Engine | 1,393,259 | 3,522,642 | 4,915,901 | −1.1% |
| Simple search | 1,375,636 | 3,533,734 | 4,909,370 | −1.2% |
| RANSAC | 1,393,268 | 3,522,692 | 4,915,960 | −1.1% |
| Simple + RANSAC | 1,375,198 | 3,498,651 | 4,873,849 | −1.9% |
| Simple + Engine | 1,375,200 | 3,498,635 | 4,873,835 | −1.9% |
| Simple + RANSAC + Engine | 1,375,207 | 3,498,654 | 4,873,861 | −1.9% |
| Simple + RANSAC + long sums | 1,372,969 | 3,494,544 | 4,867,513 | −2.1% |
| Simple + Engine + long sums | 1,372,961 | 3,494,520 | 4,867,481 | −2.1% |
| All four | 1,372,969 | 3,494,487 | 4,867,456 | −2.1% |

The Engine and RANSAC look for the same kinds of rules and found nearly the same ones. The Engine can also prove that no other rule of its kind has as few exceptions. A compressor does not need that proof, because it checks the rule on every row anyway.

The Engine can take RANSAC's place with practically the same result: 4,867,481 bytes instead of 4,867,513. Each of them saves about 35,500 bytes more than the simple search alone. One table, the first in the next list, accounts for nearly all of that. The simple search misses its rule only because it does not convert days into the unit of dates.

## Rules that saved the most

| Table | Rule | Rows that break it | Change |
| --- | --- | ---: | ---: |
| Child support actions | Case open date = action end date − days to result | 0 of 24,859 | −40.5% |
| School discipline | Incidents = in-school suspensions + out-of-school suspensions + expulsions, and nine more | 31 of 339 | −27.9% |
| Fee calculation data | Total revenues = governmental + proprietary funds | 0 of 965 | −27.3% |
| Services provided by cities | Police employees = paid employees + volunteers, and seven more | 3 of 4,337 | −23.6% |
| Property tax | Total market value = the sum of its six parts, and eleven more | 0 of 243 | −22.3% |

The number of rows is for the rule shown. The change is for the whole table.

## Why the development tables looked better

On the 74 development tables of up to 3 MB the final program saved 18.2%, and 16.6% with xz. Larger tables gain less: with xz, all 144 development tables together came to 4.2%. SOUL Compress was too slow to archive the largest ones. Many of the development tables were chosen because their descriptions state a sum or a difference. The new tables were drawn by a hash, so they show better what to expect from public tables in general.

Four large tables hold 44% of the ordinary archive bytes, and three of them have no rule. The average table became 3.7% smaller. That average was not part of the protocol and does not change the verdict.

## Time

The computer was shared and heavily loaded, so these times are only a rough guide.

| Step | Time |
| --- | ---: |
| Finding rules without the Engine, typical table | 0.2 s |
| The same, nine of ten tables | up to 16 s |
| The same, table with 278 columns | 376 s |
| SOUL Compress, archiving and restoring | 0.23 and 0.34 MB/s |
| xz, archiving | 1.8 MB/s |

One survey with 222 columns took 19 minutes for all nine combinations. Its answers are small numbers, so 281,481 candidate rules matched half of the sampled rows by chance. All were checked, and the 103 that were chosen did not make the archive smaller. A product would need a limit there.

## Checks

- [unpack.py](unpack.py) restored every container. It is written in another language and shares no code with the encoder.
- Every archive was unpacked again and compared with its input.
- [check.py](check.py) added up the sizes with separate code and agreed on all 66 totals.
- One table was refused because its line endings are mixed. It counts with its ordinary archive.

## Limits

- **No independent review.** The same AI agent wrote the program, drew the tables and scored them. Nobody else has checked the study.
- **SOUL Compress was not public when this study was scored.** It became public later the same day, see the [note](#note-of-24-december-2026).
- **Tables change.** Of four tables downloaded again on the same day, one had already changed. The scored version is identified only by its digest.
- **Not everything was fixed in advance.** `tables.py`, the average per table and the rules shown above were added after scoring. `draw.py` ran under another name, and its lists of excluded tables are not public.
- **One kind of source.** All tables are CSV exports from Socrata portals, 20 KB to 4 MB.
- **The Engine had a limit of its own.** It and RANSAC accepted up to one exception in eight rows. On the development tables a higher limit doubled the Engine's time and, by estimate, saved 16 bytes that the other searches missed.
- **An earlier version of the simple search was corrected before scoring.** It had missed one constant ratio, which made the Engine look 107 bytes better on the development tables.

## Note of 24 December 2026

**SOUL Compress is now public, so its sizes can be repeated too.** [Version 0.3.1](https://github.com/yochaiak/soul-compress/releases/tag/v0.3.1) was released in the evening, after the scoring. With `--method cm` it writes the same archives as version 0.2.0, which was used here.

This was checked on the same day with the tables as scored:

- Both versions packed everything that this study archived with SOUL Compress: the 80 tables as published and 265 containers, which hold the same tables rearranged, with or without rules. In all 345 cases the two archives were identical, byte for byte, and had the recorded size. [Sizes and digests](receipts/soul-compress-0.3.1.jsonl.gz)
- The containers were made again with the study program, built with the steps below. Their digests were the recorded ones.
- Version 0.2.0 was built again from its [public source](https://github.com/yochaiak/soul-compress/tree/c793a25f65504a73732097d1f30dc9c7d3078923). Its `Cargo.toml` and `Cargo.lock` name SOUL Engine 0.3.1 by an earlier commit number. For the build it was replaced by the present one, `6dd068fbaac97f207edb0e5cf2750c8126d1aec4`.

That evening, 75 of the 80 tables could still be downloaded unchanged. Five had changed at their source, so their sizes will differ. The results above are unchanged.

## Repeat it

These steps need Python 3.11 or newer, Rust 1.93 or newer, xz and Zstandard. They repeat the whole study. The original run took 36 minutes with two processes. `run.py score` was the original single command. It stops if a table has changed.

The frozen lock file names Engine 0.4.0 by an earlier commit number, so `cargo` cannot use it as it is. In a copy, `cargo update` takes the present one from the tag: `25af4ba8cb16fe8763fb94ad4fd4ebf06ae186fb`.

```sh
cd reproductions/soul-compress-018
build="$(mktemp -d)" && cp -R pack/. "$build"
(cd "$build" && cargo update -p soul-runtime && cargo build --release --locked)
mkdir -p bin runs && cp "$build/target/release/tablepack" bin/
soul="$(mktemp -d)" && git clone --branch v0.3.1 https://github.com/yochaiak/soul-compress.git "$soul"
cargo build --release --locked --manifest-path "$soul/Cargo.toml" --target-dir target-sc
python3 run.py fetch sources.json data
python3 pack_all.py sources.json data out/pay out/pay.list 3
python3 unpack.py --check out/pay.check 3
python3 measure.py out/pay.list out/sizes.jsonl 3 cm,xz,zstd restore
python3 analyse.py sources.json data out/pay out/sizes.jsonl
```

If a download fails, run `fetch` again. It continues where it stopped.

The [receipts](receipts) hold the size of every archive, the digest of its content, and every rule with its number of exceptions.

## Every table

SOUL Compress archives in bytes, largest change first.

**Financial**

| Table | Publisher | Original | Ordinary | Without rules | With rules | Change | Rules |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [City Local Agency Formation Commission (LAFCO) Fee Calcul…](https://bythenumbers.sco.ca.gov/d/weqw-acwd) | bythenumbers.sco.ca.gov | 66,577 | 12,305 | 12,110 | 8,799 | −27.3% | 1 |
| [Check List of Services Provided for Fiscal Years 2016-17…](https://bythenumbers.sco.ca.gov/d/8nra-c2cw) | bythenumbers.sco.ca.gov | 480,339 | 32,259 | 29,015 | 22,181 | −23.6% | 8 |
| [Property Tax Data FY 2017](https://data.orcities.org/d/8yca-9de6) | data.orcities.org | 112,655 | 17,621 | 15,658 | 12,162 | −22.3% | 12 |
| [City of Cincinnati- Residential Tax Abatements](https://data.cincinnati-oh.gov/d/6ck4-ukva) | data.cincinnati-oh.gov | 952,543 | 92,090 | 92,090 | 80,989 | −12.1% | 2 |
| [Cambridge Municipal 2021 Electric Use and Cost Data](https://data.cambridgema.gov/d/4ych-7366) | data.cambridgema.gov | 3,334,336 | 51,796 | 51,796 | 46,700 | −9.8% | 4 |
| [Budget - Full-Time Employees & Expenditures](https://cookcounty.data.socrata.com/d/j2am-3spz) | cookcounty.data.socrata.com | 301,181 | 12,939 | 12,939 | 12,064 | −6.8% | 2 |
| [Budget 2019-2020 capital works](https://www.data.act.gov.au/d/7kfs-f8f9) | www.data.act.gov.au | 143,936 | 10,481 | 10,173 | 9,523 | −6.4% | 4 |
| [Contribution Amounts for Fiscal Years 2002-03 to 2015-16](https://bythenumbers.sco.ca.gov/d/sp95-bxpv) | bythenumbers.sco.ca.gov | 186,271 | 10,289 | 9,829 | 9,212 | −6.3% | 1 |
| [Budget 2019-2020 capital works - re-profiling](https://www.data.act.gov.au/d/f94p-dd9e) | www.data.act.gov.au | 57,830 | 5,462 | 5,225 | 4,905 | −6.1% | 4 |
| [Budget 2017-2018 capital works](https://www.data.act.gov.au/d/bide-jgj6) | www.data.act.gov.au | 132,232 | 9,526 | 9,378 | 8,873 | −5.4% | 4 |
| [Financial Trends Monitoring System Data](https://data.kcmo.org/d/btez-inz8) | data.kcmo.org | 23,492 | 4,781 | 4,345 | 4,146 | −4.6% | 6 |
| [Erie Capital Budget Dataset](https://erieco.data.socrata.com/d/gw9k-aeq9) | erieco.data.socrata.com | 92,095 | 5,798 | 5,798 | 5,592 | −3.6% | 2 |
| [Transportation Projects funded through the Transportation…](https://data.fultoncountyga.gov/d/5kk5-4dwf) | data.fultoncountyga.gov | 409,659 | 30,157 | 29,601 | 28,666 | −3.2% | 2 |
| [FY 2017-18 Line Item Budget](https://data.kcmo.org/d/4k9c-9uxr) | data.kcmo.org | 2,497,565 | 29,044 | 28,096 | 27,705 | −1.4% | 1 |
| [Charitable Contributions at the Request of an Elected Off…](https://data.oaklandca.gov/d/f4dq-mk8d) | data.oaklandca.gov | 76,153 | 5,137 | 5,029 | 4,977 | −1.0% | 2 |
| [2025 Utility Franchise Fee Survey Data](https://data.orcities.org/d/rbiw-kqpy) | data.orcities.org | 156,648 | 11,443 | 11,443 | 11,360 | −0.7% | 28 |
| [2014 Brownfield Redevelopment Financing Act Report](https://transparencyarchive.michigan.gov/d/k3h5-q4jx) | transparencyarchive.michigan.gov | 450,681 | 21,031 | 21,031 | 20,884 | −0.7% | 14 |
| [Financial Audit Reports Data (ACFR) 2021](https://data.orcities.org/d/g4d6-2zrp) | data.orcities.org | 49,118 | 13,200 | 12,992 | 12,927 | −0.5% | 1 |
| [Participatory Budgeting Voter Demographics](https://data.somervillema.gov/d/pdjd-r9yq) | data.somervillema.gov | 489,497 | 7,648 | 7,648 | 7,628 | −0.3% | 6 |
| [Capital Improvements Sales Tax Expenditures FY 2008-2018](https://data.kcmo.org/d/qxuv-z5sf) | data.kcmo.org | 1,187,723 | 49,096 | 49,096 | 49,070 | −0.1% | 1 |
| [COVID-19 Small Business Grant Awards](https://data.cambridgema.gov/d/dm97-fm73) | data.cambridgema.gov | 47,072 | 7,449 | 7,376 | 7,376 | 0 | 0 |
| [2026 - Payments to Members of the Legislative Assembly /…](https://gnb.socrata.com/d/e769-53dp) | gnb.socrata.com | 25,400 | 1,764 | 1,733 | 1,733 | 0 | 0 |
| [Regional Development Corporation - 2025-26 YTD Expenses f…](https://gnb.socrata.com/d/rj8h-yu76) | gnb.socrata.com | 220,338 | 23,716 | 23,250 | 23,250 | 0 | 0 |
| [7/1/2025 - 6/30/2027 Secretary of State Financial Account…](https://data.oregon.gov/d/vsgy-hcp4) | data.oregon.gov | 1,185,385 | 50,104 | 50,104 | 50,104 | 0 | 0 |
| [Senior Executive Expenses 2026-2027 Q1 / Frais de déplace…](https://gnb.socrata.com/d/pwvu-46fk) | gnb.socrata.com | 840,195 | 33,133 | 32,260 | 32,260 | 0 | 0 |
| [Best Starts for Kids Funding Award Database](https://data.kingcounty.gov/d/2be9-wu5b) | data.kingcounty.gov | 313,598 | 42,647 | 42,376 | 42,376 | 0 | 0 |
| [Budget - Capital](https://data.cambridgema.gov/d/9chi-2ed3) | data.cambridgema.gov | 99,780 | 4,435 | 4,435 | 4,435 | 0 | 0 |
| [7/1/19 - 6/30/21 Secretary of State Financial Accounting…](https://data.oregon.gov/d/8jdk-ktvz) | data.oregon.gov | 1,420,097 | 55,928 | 55,928 | 55,928 | 0 | 0 |
| [Candidate Expenditures (Show Me the Money)](https://data.oaklandca.gov/d/yjtu-3cj6) | data.oaklandca.gov | 3,775,297 | 260,913 | 260,913 | 260,913 | 0 | 0 |
| [SDOT Consutling   Purchasing](https://performance.seattle.gov/d/g6xa-87qr) | performance.seattle.gov | 39,501 | 6,515 | 6,515 | 6,515 | 0 | refused |
| [Campaign Finance - FPPC Form 460 - Schedule I - Miscellan…](https://data.oaklandca.gov/d/jft9-u9bd) | data.oaklandca.gov | 166,039 | 11,450 | 11,450 | 11,450 | 0 | 1 |
| [7/1/21 - 6/30/23 Secretary of State Financial Accounting…](https://data.oregon.gov/d/yn2x-m6eb) | data.oregon.gov | 1,583,762 | 66,793 | 66,793 | 66,793 | 0 | 0 |
| [Capital Improvement Budget Data](https://data.ramseycountymn.gov/d/jdde-nqfd) | data.ramseycountymn.gov | 467,818 | 17,770 | 17,770 | 17,770 | 0 | 1 |
| [Businesses funded by the MN Department of Employment and…](https://data.ramseycountymn.gov/d/5k94-6sue) | data.ramseycountymn.gov | 101,811 | 17,068 | 16,994 | 16,994 | 0 | 0 |
| [Budget Expenditure Detail FY15 - 18](https://data.weho.org/d/xxix-2i77) | data.weho.org | 600,057 | 18,242 | 18,242 | 18,242 | 0 | 0 |
| [Capital Projects Spending](https://data.coloradosprings.gov/d/9x87-g8nk) | data.coloradosprings.gov | 587,992 | 29,420 | 29,420 | 29,420 | 0 | 0 |
| [Delinquent Tax Values](https://internal.opendata.clermontauditor.org/d/q52y-wzm4) | internal.opendata.clermontauditor.org | 1,385,855 | 103,891 | 102,204 | 102,204 | 0 | 0 |
| [Illinois Criminal Justice Information Authority Active Gr…](https://illinois-edp.data.socrata.com/d/f6sb-nkc2) | illinois-edp.data.socrata.com | 1,085,712 | 44,290 | 44,290 | 44,290 | 0 | 0 |
| [Tax Increment Finance District](https://data.bloomington.in.gov/d/2z3a-pv4d) | data.bloomington.in.gov | 147,828 | 29,166 | 29,166 | 29,166 | 0 | 0 |
| [Procurement Contracts](https://data.kingcounty.gov/d/dqit-zt74) | data.kingcounty.gov | 1,618,592 | 163,387 | 163,387 | 163,387 | 0 | 0 |

**General**

| [Child Support Legal Action Results](https://data.ramseycountymn.gov/d/qm99-uxvw) | data.ramseycountymn.gov | 1,942,210 | 84,961 | 84,961 | 50,531 | −40.5% | 1 |
| [Student Discipline Incidents By St. Louis County School D…](https://impact.stlouisco.com/d/iz4r-wybq) | impact.stlouisco.com | 56,674 | 4,361 | 4,361 | 3,145 | −27.9% | 10 |
| [Call Center Metrics](https://data.ramseycountymn.gov/d/4fqc-s7b9) | data.ramseycountymn.gov | 133,581 | 12,806 | 12,806 | 10,193 | −20.4% | 3 |
| [Distance City Employees Travel To Work 6.15](https://data.sustainablesm.org/d/wnef-axwg) | data.sustainablesm.org | 21,473 | 4,559 | 4,527 | 3,705 | −18.2% | 1 |
| [CRA and EZ Information](https://internal.opendata.clermontauditor.org/d/7vqu-sjxw) | internal.opendata.clermontauditor.org | 661,211 | 11,113 | 11,113 | 9,983 | −10.2% | 9 |
| [COVID Master Tracker](https://internaldata.maryland.gov/d/37gh-4yqf) | internaldata.maryland.gov | 1,000,628 | 53,881 | 48,614 | 44,092 | −9.3% | 8 |
| [Bronx Census Points Poverty](https://bronx.lehman.cuny.edu/d/kxut-bwne) | bronx.lehman.cuny.edu | 92,230 | 11,502 | 11,502 | 10,764 | −6.4% | 4 |
| [Mesa Falcon Field Daily Temps - RETIRED](https://citydata.mesaaz.gov/d/iekz-28ks) | citydata.mesaaz.gov | 212,378 | 7,214 | 7,213 | 6,791 | −5.9% | 1 |
| [Housing Data by Type and Census Data [Archived]](https://data.ramseycountymn.gov/d/edw2-7b5b) | data.ramseycountymn.gov | 3,533,423 | 356,207 | 356,207 | 335,845 | −5.7% | 54 |
| [ARCHIVED - Prostate Cancer](https://internal-sandiegocounty.data.socrata.com/d/gpsr-f4mg) | internal-sandiegocounty.data.socrata.com | 678,279 | 15,303 | 15,303 | 14,745 | −3.6% | 3 |
| [ARCHIVED - Low Birth Weight](https://internal-sandiegocounty.data.socrata.com/d/ud5f-3a2i) | internal-sandiegocounty.data.socrata.com | 225,718 | 21,770 | 21,770 | 21,360 | −1.9% | 3 |
| [Motor Vehicle Crash Reports (2010-2018)](https://data.somervillema.gov/d/ezmv-8wys) | data.somervillema.gov | 767,655 | 32,618 | 32,618 | 32,160 | −1.4% | 11 |
| [Dumpster Permits](https://data.cambridgema.gov/d/h6rx-ind5) | data.cambridgema.gov | 976,336 | 62,381 | 62,381 | 62,110 | −0.4% | 10 |
| [ARCHIVED - Lupus and Connective Tissue Disorders](https://internal-sandiegocounty.data.socrata.com/d/m7cg-55ge) | internal-sandiegocounty.data.socrata.com | 1,312,012 | 14,974 | 14,974 | 14,909 | −0.4% | 10 |
| [Legislators By City](https://data.orcities.org/d/8wsm-tdjb) | data.orcities.org | 25,163 | 4,124 | 4,124 | 4,112 | −0.3% | 1 |
| [BxBikeRacks2012](https://bronx.lehman.cuny.edu/d/yd9r-dx4n) | bronx.lehman.cuny.edu | 56,267 | 8,023 | 8,023 | 8,011 | −0.1% | 1 |
| [Bronx 311 Graffiti Complaints](https://bronx.lehman.cuny.edu/d/knwc-f297) | bronx.lehman.cuny.edu | 3,315,444 | 176,336 | 176,336 | 176,333 | −0.0% | 2 |
| [Fish data for "Juvenile Pacific salmonid habitat use in t…](https://data.kingcounty.gov/d/hznk-dan4) | data.kingcounty.gov | 1,596,703 | 18,243 | 18,243 | 18,243 | 0 | 0 |
| [Vehicle Pursuits](https://data.bloomington.in.gov/d/n6ty-q23h) | data.bloomington.in.gov | 27,968 | 2,496 | 2,496 | 2,496 | 0 | 0 |
| [Cincinnati Open Data Website Analytics](https://data.cincinnati-oh.gov/d/a56y-rtyz) | data.cincinnati-oh.gov | 266,942 | 20,462 | 19,469 | 19,469 | 0 | 0 |
| [Post secondary enrollments in New Brunswick / Inscription…](https://gnb.socrata.com/d/qeq3-5tex) | gnb.socrata.com | 21,629 | 1,917 | 1,917 | 1,917 | 0 | 0 |
| [Community Survey: 2017 Survey Data (Opt-in Non-representa…](https://data.bloomington.in.gov/d/ks5c-gbak) | data.bloomington.in.gov | 1,205,738 | 98,420 | 98,420 | 98,420 | 0 | 103 |
| [Recreational Lakes and Rivers Compliance 2019-20](https://www.data.act.gov.au/d/m957-ddr6) | www.data.act.gov.au | 201,732 | 2,220 | 2,220 | 2,220 | 0 | 0 |
| [Business Improvement Areas (BIA) / Zone d'amélioration de…](https://gnb.socrata.com/d/bq2v-e99k) | gnb.socrata.com | 389,601 | 93,865 | 93,830 | 93,830 | 0 | 1 |
| [February 2025 Special Election - Final Precinct Results](https://data.kingcounty.gov/d/kzmm-gq2e) | data.kingcounty.gov | 2,842,330 | 20,796 | 20,796 | 20,796 | 0 | 0 |
| [Open Data Plans](https://data.oregon.gov/d/rx9w-huet) | data.oregon.gov | 59,298 | 13,071 | 13,059 | 13,059 | 0 | 0 |
| [Fulton County Vendors](https://data.fultoncountyga.gov/d/2jx8-2ffx) | data.fultoncountyga.gov | 3,371,981 | 651,807 | 651,807 | 651,807 | 0 | 0 |
| [Shotspotter Data 8-16-15 To 9-15-15](https://data.oaklandca.gov/d/45hc-hrd3) | data.oaklandca.gov | 154,554 | 17,036 | 16,951 | 16,951 | 0 | 0 |
| [Intersections](https://data.bloomington.in.gov/d/6y6u-a7ke) | data.bloomington.in.gov | 1,176,162 | 147,643 | 147,643 | 147,643 | 0 | 0 |
| [April 2019 Special Election Final Precinct Results](https://data.kingcounty.gov/d/a2zh-y5ws) | data.kingcounty.gov | 467,025 | 5,412 | 5,412 | 5,412 | 0 | 0 |
| [PreserveBoundaries](https://data.smcgov.org/d/cwmt-5vs7) | data.smcgov.org | 1,207,419 | 277,687 | 277,532 | 277,532 | 0 | 0 |
| [2018-2020 Median Sales Map Data](https://internal.opendata.clermontauditor.org/d/g3fz-7xiu) | internal.opendata.clermontauditor.org | 1,952,672 | 347,258 | 347,258 | 347,258 | 0 | 0 |
| [Untitled layer](https://data.readingpa.gov/d/nhkb-d5a4) | data.readingpa.gov | 20,776 | 2,253 | 2,235 | 2,235 | 0 | 0 |
| [ACT Population Projections by Suburb (2015 - 2020)](https://www.data.act.gov.au/d/kci6-ugxa) | www.data.act.gov.au | 553,388 | 54,667 | 54,667 | 54,667 | 0 | 0 |
| [Automatic Mutual Recognition Public Register](https://www.data.act.gov.au/d/w3me-b75k) | www.data.act.gov.au | 283,602 | 28,848 | 28,348 | 28,348 | 0 | 0 |
| [Memorial Poles](https://data.cambridgema.gov/d/qn5n-giyy) | data.cambridgema.gov | 104,044 | 24,511 | 23,844 | 23,844 | 0 | 0 |
| [Top 25 Employers: 1995 - present](https://data.cambridgema.gov/d/77wt-9zvn) | data.cambridgema.gov | 50,896 | 3,069 | 3,069 | 3,069 | 0 | 0 |
| [Snow_Removal_Routes__All](https://celebratingcities.data.socrata.com/d/krms-w8nd) | celebratingcities.data.socrata.com | 3,755,836 | 826,905 | 807,392 | 807,392 | 0 | 0 |
| [AED Registrations](https://data.kcmo.org/d/venv-tfiu) | data.kcmo.org | 225,505 | 27,774 | 27,774 | 27,774 | 0 | 0 |
| [Plan Cincinnati](https://data.cincinnati-oh.gov/d/srqs-cvdp) | data.cincinnati-oh.gov | 214,114 | 21,823 | 21,316 | 21,316 | 0 | 0 |

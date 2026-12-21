# Cycle 94 · Exact overlap totals with missing margins

Current authorized margins can sometimes identify a requested overlap without rereading the contributing rows. The complete graph of permitted cells determines when this is possible. When a plan needs additional evidence, an ordinary minimum-cut solver finds the cheapest complete separating boundary in the stated fee model.

## Scope

The replay uses a synthetic ledger. The target request and every optional input have separate approvals. All accepted exact evidence describes the same current source and revision. Source reads use only the current approved plan. Policies and numeric results here describe the stand-alone model and replay.

## Exact criterion and minimum evidence cost

Let a fixed bipartite graph describe all permitted department/programme pairs, including permitted cells that currently contain zero rows. Orient every edge from department to programme. For either row count or cents, let `x_e` be the exact cell total. The signed margin `b_v` is the ordinary marginal total at a department and the negative of the marginal total at a programme. Then `b = A x` for the signed incidence matrix `A`. All evidence must describe the same source, revision, contributions, currency and authorization. A certified zero contribution can be used as observed exact evidence.

For a proposed side `S` containing exactly one endpoint of target edge `t`, read each margin on that side and observe every other edge crossing its boundary. Then

```
sign(S,t) x_t = sum_{v in S} b_v − sum_{e in δ(S), e != t} sign(S,e) x_e
```

`sign(S,e)` is +1 for outgoing and −1 for incoming. The same identity applies to both count and cents. The verifier recomputes the crossing set from the complete support, checks exact current authorization and refuses incomplete cut plans. Every term in the boundary sum requires exact evidence.

Here is the converse for this evidence model. Remove the edges whose exact contributions have been observed, and merge all vertices whose margins remain unobserved to one vertex. Parallel edges and loops may result. If the target is a bridge of this unknown multigraph, one side created by its removal excludes the merged vertex. Its margins are all known, and the cut formula recovers the target. If the target is on a cycle, a signed circulation along that cycle leaves all observed margins and cell values unchanged while changing the target. A loop is a one-edge cycle. A cycle through the merged vertex lifts to a path between unobserved original margins. That path also preserves every observed margin. In the absence of additional bounds fixing individual unknown amounts, these are genuine alternatives. For example, cents can be changed by a small integral perturbation while all counts stay fixed by assigning the changes to one existing line in each affected cell. This necessity assertion is for the class of possible ledgers under the stated evidence. A special record such as a separately certified empty cell or an exact sign constraint can eliminate ambiguity and changes the model.

Suppose seeing one exact cell contribution has an independent nonnegative declared cost, with forbidden audits unavailable. A margin has its own read/validation charge or is unavailable. Any successful set of observations yields a cut as above that uses no additional observations. Thus we need only minimize the total charge over all separating sides and compare it to a direct target calculation. This also bounds worst-case adaptive policies on the same evidence domain. A policy that stops on a nonidentifying transcript has an indistinguishable alternative for that transcript. Such a possibility cannot be excluded solely by observing earlier successful requests.

To find the cut, remove the target edge. Put symmetric capacities for allowed cell reads and prohibit crossing forbidden cells with a cost larger than the sum of all finite costs. Add an arc from each vertex to an auxiliary sink with capacity equal to its margin-observation charge, or the same prohibitive cost for an unavailable margin. Force the other target endpoint to the sink side. Solve once for each choice of inside endpoint, on the same authorized inputs. In any finite cut the original vertices left on the source side form the required `S`. A max-flow/min-cut solver with integer capacities computes this exactly. Additive independent fees are a model choice. Joint scans or cache interactions can change the objective, and the replay measures SQLite work separately. This uses the conventional [max-flow/min-cut theorem](https://doi.org/10.4153/CJM-1956-045-5).

## Executable comparison

The in-memory SQLite fixture has 9,347 line rows over ten permitted cells, including a line above `2^53`, and updates exact marginal sums and counts in the same transaction as every original row mutation. One attempted update rolls back and two committed batches revise values, remove a line, add a line and advance the source watermark. Released cents are signed ILS minor units. Fixture magnitudes remain within SQLite's signed 64-bit total range, while host residual arithmetic uses unbounded integers. A deployment needs its own proved arithmetic and overflow bounds and a verified complete producer. A file timestamp, stale count, SQLite trigger in an arbitrary selected file or old native proof is insufficient.

Independent exhaustive enumeration and the flow implementation agree in all 10,240 target/visibility/audit configurations. The SQLite exercise verified 18 actual target outputs from three committed snapshots against both an indexed direct query and an independent Python sum of the generated ledger. A deliberately retained stale packet, revoked target, removed audit and missing authority for a margin all refused. The revoked-target fixture issued zero SQL statements. Two independently created histories have the same revision/policy identifiers and the same released margins. Both alternatives differ in the target by 101 cents. The first uses a four-edge cycle with all margins visible. The second uses a path ending at two withheld margins, so even a bridge in the original graph stops being identifiable unless an additional audit is eligible.

At initial revision, the dense target has 4,096 source rows. The cheapest allowed current evidence uses two margins, two small currently authorized cell audits, and the formula. A bridge with all margins visible uses just one margin. A formerly known bridge with its relevant endpoint margin withheld can use a different margin and one audit. An ordinary target scan wins on the six-row cheap cell. It is also the only in-model choice when both target margin endpoints are withheld or no needed audit is eligible.

| Initial requested total | Selected current path | Source rows aggregated, selected vs indexed direct | SQLite VM instructions, selected vs direct | Compact internal SQL result bytes, selected vs direct |
| --- | --- | ---: | ---: | ---: |
| Dense overlap | two margins, two audits | 29 vs 4,096 | 258 vs 20,543 | 152 vs 115 |
| Published bridge | one margin | 0 vs 5,000 | 54 vs 25,059 | 108 vs 106 |
| Bridge with withheld margins | one margin, one audit | 43 vs 5,000 | 287 vs 25,059 | 120 vs 106 |
| Cheap cell | indexed direct | 6 vs 6 | 90 vs 90 | 99 vs 99 |

Each measured request includes current head read, snapshot boundary and verification, and a separate publication-time recheck. The latter is sufficient for this synchronous single-writer test, with no actual concurrent publication race exercised. Production needs an atomic authorization or publication boundary. Internal marginal and audit amounts are outside the returned user result. SQL result bytes here describe the in-process SQLite-to-Python return arrays, including repeated metadata reads. VM counts are validated instruction-count proxies for one SQLite version. Source-row counts are populations summed. The comparison counts SQLite instructions, row populations and logical result bytes.

### Acquisition and strong ordinary comparison

The pre-existing margin writer adds two marginal-record updates for each line mutation. Initial import created 9,347 source rows, 18 support/margin records and 18,694 trigger updates, with 841,547 SQLite instructions excluding DDL. Committed example revisions add 2 and 6 marginal updates plus their watermark writes. The abandoned writer attempt still incurs work. Acquiring the same margins because they do not already exist costs 224,482 measured SQLite instructions and two passes over 9,347 row populations. This is substantially more than the example target direct query. Existing independently needed margin receipts are essential to the illustrated advantage. The same margins are equally available to every ordinary comparison.

An ordinary weighted cut planner with current visibility identical to the candidate can match the selected read path exactly. An ordinary maintained **direct target counter** can also be faster for sustained recurring demand when the producer permits registering it. Measured late activation of the dense target counter took 20,526 SQLite instructions in addition to 307 setup instructions and produced one 29-byte logical record. The example write sequence incurred three extra target-related trigger paths, with 36, 36 and 21 more instructions respectively including the rollback attempt and unaffected-row trigger checks. Indexed lookup including the same revision checks took 56 VM instructions versus 258 for the first cut request. A counter can cost less to activate when incorporated into an already-running import. The replay neither compares physical performance nor claims the cut is better at every horizon. At the first-panel prices and with the entire illustrated small write sequence charged, a late maintained counter would overtake the cut at approximately 104 equivalent repeated requests in VM instructions alone. Planning work, including 765 checked residual entries and 18 augmentations for the dense plan, is outside that VM-only estimate and retained-plan life depends on an unchanged checked graph, authority shape and costs. Every use still rechecks the selected boundary. The criteria for admission or fallback are fixed before the outputs are known.

## Reproduce

Use Python 3.14 with its standard SQLite binding. The reference output was generated with SQLite 3.53.2. The replay uses in-memory fixtures and writes its result to standard output.

```sh
python3.14 -IBS replay.py | diff -u check.json -
```

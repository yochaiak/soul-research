# Independent Cycle 83 review

The stated example has three exact audit coordinates `x_A,x_B,x_C` in `[0,2]`. At the original fee the payoff in the stated mass-weighted units is `5(x_A+x_B+x_C)-19`. Each audit costs 5, 4 or 3 work units, including its verification. Fresh scope qualification costs 3. A decision needs a strictly positive lower bound to act or a nonpositive upper bound to abstain. These acceptance rules apply to every table consistent with verified inputs. A prior can order audits while leaving the acceptance rules intact.

## The value of knowing the audit results in advance

On the equally likely integer panel `{0,1,2}^3`, one audit cannot certify either action. With two audits, let `s` be their sum. A third is needed precisely when `s=2` or `s=3`, which occurs on five of the nine independent pairs. After the first audit, the probability `p` of needing a third is unchanged by the identity of the second audit because the remaining coordinates have the same independent distribution. The excess expected cost of querying the more expensive one first is `(1-p)` times the cost difference. Thus the best conventional online strategy audits B and C first in either order and, when needed, then A. Its all-in expected cost is `3+4+3+(5/9)5=115/9`. Every online strategy has a branch needing all three, so the minimax all-in cost is 15. In particular, with the first result 1 the second result 1 or 2 can keep the decision unresolved for either choice of coordinate.

The 27 cheapest retrospective certificates have all-in cost 10 on 12 panels, 11 on 6, 12 on 5 and 15 on 4. Their mean is `34/3`. The online gap is `13/9`. For each forced first audit, a panel has a strictly cheaper realized certificate excluding it. For A, B and C respectively, examples are `(0,0,0)`, `(0,1,1)` and `(0,0,2)`. This separates the savings achievable after observing the values from the attainable expected acquisition cost. Randomizing the first choice cannot reach the retrospective mean because the randomized expected cost averages costs of ordinary causal policies.

An independently calibrated concentration on the pattern `(2,2,1)` can change the optimal conventional order. Let `q` be the weight on that pattern, with remaining weight `1-q` on the uniform panel. The replay evaluates the 24 causal policies by exhaustively choosing the first audit and choosing the second separately after each of the three possible first results. The nondominated cost pairs, uniform expectation followed by exact pattern cost, are `(115/9,15)` and `(13,12)`. The order changes at `q=2/29`. Above that threshold, choose B first and then choose A if `x_B=2`, or C otherwise. The action still needs a proof using observed values. Even if a historical pattern has become common, its frequency supplies no mass bound. An equally informed conventional scheduler receives the same improvement. Prior acquisition, drift checks and upkeep would enter any net comparison.

## Bounded rather than exact compatibility

Add the two support edges specified in the Cycle 83 witness. Let `a` and `b` be the verified off-diagonal masses from A and B. Let `t` be the new mass on one added edge, with equal mass on the other because of the two-way marginal constraints. Let `z` be the remaining diagonal coordinate in C. Eliminating all other row and column entries gives

    0 ≤ a,b,t,z ≤ 2
    a+t ≤ 2, b+t ≤ 2
    payoff = 1+5(z−a−b−t)

Both old exact audit values are zero, so the old payoff interval is `[1,11]`. With arbitrary feasible new-edge flow the interval becomes `[-9,11]`. The original realized `z=1,t=0` earns +6. The feasible `z=1,t=2` earns −4 with the same two audited values and every margin preserved.

Consider verified upper bounds `a≤u_A,b≤u_B,t≤v`, each in `[0,2]`. With `z=0`, maximizing the adverse total at fixed `t` gives `min(u_A,2-t)+min(u_B,2-t)+t`. This grows until `2-max(u_A,u_B)`, then is constant or decreasing. A worst-case witness takes `a=u_A,b=u_B,t=min(v,2-max(u_A,u_B))`. Thus the exact lower payoff is

    1−5[u_A+u_B+min(v,2−max(u_A,u_B))]

The replay checks 125 bound combinations. With exact old audit values, the positive guarantee survives a verified upper bound strictly below `1/5` on either new edge, equivalently below `2/5` on total new-edge mass. Equality permits zero payoff. This is a scoped alternative to requiring identical support for this particular expansion. It needs the same margins, allowed edges, payoff and independently established bounds. Observed similarity or two unchanged audit values alone supply none of those bounds. The original joint timely mass sums to 12. A payoff per offered episode needs a separately specified offered normalization. If the original caps of two on 12 supported cells are the actual unconditional masses, their sum is 24. Keep the calculations in the stated mass-weighted units when that semantic is unspecified.

## Retention break-even with failed scope lookups

At the higher fee, the two exact retained values on a compatible snapshot leave a payoff interval crossing zero. A fresh audit of C gives the strict positive result +3 on the reference table. The stated costs are 15 for a new full certificate and 6 with the two retained values, including qualification, verification and the new audit. If both receipts cost `s` work units each to hold between these uses and compatibility is certain, reuse is cheaper precisely for `s<9/2`.

If the compatible reference case occurs with probability `p`, a rejected lookup costs 1 extra unit before the same fresh procedure, and receipt storage remains `2s`, then the expected net saving is `9p-(1-p)-2s`. It is positive when `p>(1+2s)/10`. The fresh cost for incompatible data cancels between the policies if both run the same fallback. This is a conditional comparison for one subsequent request with the stated compatible-case saving. A varying query mix needs the mean compatible-case saving, and other lookup costs or duplicated verification change the threshold. An unverified compatibility estimate can guide the decision to try a cached receipt. Exact scope and evidence still control whether it can be used.

## Application boundary

A real audit would need a verified support-update receipt, a defined payoff tolerance, and independently measured acquisition, lookup and maintenance costs. The replay uses the finite model and its declared work units.

    python3 -IBS independent.py | diff -u independent.txt -
    shasum -a 256 -c record-83.1.sha256  # at the site root

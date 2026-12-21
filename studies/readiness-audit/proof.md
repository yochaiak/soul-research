# What survives hidden-dependent read deadlines

Cycle 80 showed that identical raw observations can give different decisions when a read deadline can select on the hidden and raw signs. Here the unconditional source law is supplied, the timely raw masses are observed, and the selection law is otherwise unrestricted. This is a two-contact identification result. All masses and payoffs below are per offered episode unless explicitly conditioned.

## Sharp branch bounds

Let \(S_0,S_1\) be the first and latest hidden signs, and \(W_0,W_1\) the corresponding raw signs. Write \(R=1\) for a timely read. An action earns \(g(-)=2\) or \(g(+)=-3\) reward units on the applicable hidden sign. The latest sign applies after a timely read and the first sign applies on a miss. Abstention pays zero. The first raw sign is supplied before any purchase. Each purchased read costs \(c\) reward units, including on a miss.

The supplied joint masses are \(p_{st}^{ab}=P(S_0=s,S_1=t,W_0=a,W_1=b)\). This includes a potential second raw sign in the unconditional experiment. The observed timely masses are \(o_{ab}=P(R=1,W_0=a,W_1=b)\). The unknown timely allocation \(u_{st}^{ab}\) satisfies

    0 ≤ u_st^ab ≤ p_st^ab,   Σ_st u_st^ab = o_ab.

These constraints are sufficient as well as necessary. Each feasible allocation gives a selection probability \(u/p\) where \(p>0\). Zero-mass atoms have no effect. Different raw cells can be allocated independently. The conditional emission law among timely reads is allowed to differ from the unconditional law.

In each raw cell let \(C_t^-\) and \(C_t^+\) be the unconditional caps of the latest negative and positive states. Its latest-negative timely mass \(x_t\) and the signed payoff of acting satisfy the sharp intervals

    max(0, o_ab − C_t^+) ≤ x_t ≤ min(o_ab, C_t^−)
    timely payoff mass = 5 x_t − 3 o_ab.

The endpoints follow from exhausting whichever sign fills readiness first. Both endpoints and their convex mixtures are feasible. Divide by \(o_{ab}\) for payoff conditional on that timely observation when \(o_{ab}>0\). A cell of zero ready mass contributes zero payoff.

On a miss after observing the first raw sign \(a\), use the first hidden sign. Apply the same cap formula to bound \(x_s^{ab}\), the first-negative timely mass in each cell. The missed negative mass is \(P(S_0=-,W_0=a)-\sum_b x_s^{ab}\), and the missed mass is \(m_a=P(W_0=a)-\sum_b o_{ab}\). Thus the signed missed payoff is

    missed payoff mass = 5 [P(S0=−, W0=a) − Σ_b x_s^ab] − 3 m_a.

Optimizing each \(x_s^{ab}\) yields a sharp missed-payoff interval. The timely and missed endpoints can require different allocations within the same raw cell.

## Exact worst-case buy gate

Fix \(a\). A bought read has terminal action probabilities \(d_m,d_-,d_+\) on a miss, a timely negative raw sign, and a timely positive raw sign. For each of the two raw cells in that first-sign row, calculate

    Σ_st p_st^ab [d_m g(s) − c] +
      min_u Σ_st u_st^ab [d_b g(t) − d_m g(s)].

For the minimum, fill the known ready mass from the cheapest coefficient to the most expensive, up to each atom's cap. An exchange from any occupied expensive atom to an available cheaper one can only lower the total. Sum the two cell values. Compare the best buy policy with immediate action using the unconditional first-state payoff and with abstention. The charge is deducted from every offered episode on which the gate buys. A fee due only on timely reads would instead subtract \(c\sum_b o_{ab}\) in the bought row. These expressions use a fixed stated fee in reward units and cover selection conditional on the same offered source law.

For this reward function and shared reward scale across phases, eight deterministic terminal rules suffice even if randomization is available. In a cell, the first-negative latest-positive atom has the smallest coefficient and the first-positive latest-negative atom has the largest. The two remaining coefficients are \(2(d_b-d_m)\) and \(-3(d_b-d_m)\). Their order changes only at \(d_b=d_m\). Fix the order of each of \(d_-\) and \(d_+\) relative to \(d_m\). Within that region one greedy allocation remains optimal and the worst-case objective is linear. Any probability vector in the region is a convex combination of binary vectors obtained by thresholding all three coordinates together at a common level in \([0,1]\). Ordering is preserved, so at least one binary vector does as well as the original vector. The known stop payoff cannot benefit from randomizing between stopping and buying. The two first-sign rows have independent feasible allocations. This argument concerns this common binary reward and arbitrary per-cell readiness.

The equally informed conventional comparator uses exactly this gate. It enumerates eight rules in each first-sign row and fills at most four atoms per raw cell and rule. It requires the same unconditional masses and timely cell counts.

## Cycle 80 witness and trusted evidence

Use reversal hazard \(1/8\), both unconditional raw correlations \(1/8\), and charge \(c=1/128\). Start with half the mass ready in every raw cell. The changed Cycle 80 law preserves each observed ready mass and changes the timely latest-negative posterior to \(11/20\) in the raw \((-,-)\) cell. The unchanged law has optimal payoff \(5/4096\). The changed law has optimal payoff zero even at zero charge. Both follow the same supplied unconditional joint law. With these observations, the exact robust gate guarantees zero and no evidence-free policy can guarantee a positive payoff.

The raw \((-,-)\) cell has ready mass \(259/2048\). For a policy acting both when this timely cell occurs and after a miss, the readiness-dependent term has sharp minimum \(-315/4096\) in this cell alone. Independently minimizing both contributions gives \(-2030/4096\). That lower value is unattainable under a shared allocation.

One exact trusted label aggregate suffices to resolve the profitable action in the unchanged law. Let \(x=P(R=1,W_0=W_1=-,S_1=-)\). Buy only after the first negative raw sign, act only on a timely negative second raw sign, and abstain after a miss. Its payoff is

    5 x − 3 (259/2048) − (1/128)(1/2).

The action pays off when \(x>314/4096\). The unchanged law has \(x=315/4096\), giving exactly \(5/4096\). It remains feasible when that aggregate is revealed, so no robust policy then exceeds this payoff. This is one scalar summary from trusted labels of the *latest* state in the targeted timely cell. The gap between the payoff threshold and the unchanged law's latest-negative conditional probability in that cell is \(1/518\). Any empirical certificate for this decision must carry uncertainty in both the label aggregate and the ready and offered masses if those are estimated.

Revealing the unchanged law's latest-state mass in every timely cell leaves the missed payoff after a negative first raw sign in \([-13/64,7/64]\). Missed decisions need evidence about the *first* state. A trusted missed-negative first-state mass for that first raw sign would identify the missed payoff. More generally, a fixed policy's acted-on mass and one label aggregate over its acted-on branches identify its action payoff, provided labels use the correct target for each branch. To identify all terminal action payoffs, separate negative-mass aggregates for the two timely outcomes and the miss suffice per first raw sign. The witness establishes that zero additional label aggregates are insufficient and one targeted aggregate suffices for its specific profitable rule. It does not assert a uniform sample count or a globally minimal set of labels for all policies.

## Checks and application boundary

The exact rational replay evaluates 144 first-sign cases over reversal hazards, raw correlations, ready rates, and charges. It checks each greedy fill against the vertices of the feasible allocation and compares the eight deterministic choices with probabilities on a rational grid. The continuous optimality result follows from the threshold argument above. The replay also checks the two known law completions, the coupled minimum, the label threshold, and the residual missed interval.

    python3 -IBS replay.py | diff -u check.txt -
    shasum -a 256 -c record-81.1.sha256  # at the site root

The replay uses exact population inputs. An application would need its own source calibration, authorized label collection, acquisition cost and operational outcomes before treating the gate as qualified.

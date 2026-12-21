# What timely counts identify

Retain the two-contact decision with a supplied first raw sign. Acting on a negative current hidden sign earns +2, acting on a positive one loses 3, and abstention pays zero. The current hidden sign is the second contact's sign when the read arrives and the first contact's sign when the read misses. Paying for the read incurs a known charge even on a miss.

Let S0,S1 be the hidden signs, W0,W1 the raw signs and R the timely-read indicator. The binary channel at contact i has known correlation rho_i and P(W_i=w|S_i=s)=(1+rho_i w s)/2. For the full-law result, the same channels operate conditional on the hidden pair and readiness, and emissions are independent in that conditional law. Arrival can still depend on either hidden sign. The quantities below are unconditional masses per offered episode, so the four timely cells sum to the arrival probability.

## Full timely latent law

Write T for the timely hidden-pair mass and O for the timely raw-pair mass. The observation map is O=M0 T M1^T, where each channel matrix Mi has eigenvalues one and rho_i. If both correlations are nonzero the map is invertible. Let q,x,y,z be the total mass, the two marginal contrasts and the interaction contrast of O, respectively. The exact inverse is

    T[s,t] = (q + s*x/rho0 + t*y/rho1 + s*t*z/(rho0*rho1))/4.

The interaction inversion amplifies observation error by 1/abs(rho0*rho1). With both correlations at 1/8, the forward channel shrinks the interaction by a factor of 64. This identifies the law with exact probabilities. A finite empirical inverse can leave the probability simplex, so sampling error matters before an estimated result is used for a decision.

## The timely decision needs only the latest channel

For each observed first sign a, let p_a=O[a,+]+O[a,-] and m_a=O[a,+]-O[a,-]. Assume just that the known latest channel remains the law of W1 conditional on S1,W0,R=1. The hidden latest sign contrast in this observed row is u_a=m_a/rho1. After observing the second sign b, the exact signed payoff mass from acting is

    G[a,b] = -[O[a,b] + 5*(u_a + b*rho1*p_a)/2]/2
           = -[(1+5*b*rho1)*p_a + (b+5/rho1)*m_a]/4.

The conventionally optimal terminal rule acts when this mass is positive. This identifies the timely payoff with rho0=0 as well. The full hidden pair can still be unidentified. For a miss the reward is a function of the first state. Under the corresponding conditional first-channel law, its payoff can be obtained from the raw first signs among misses by the same one-channel inversion using rho0. Record the miss counts directly or subtract the timely row totals from the unconditional first-sign counts. The immediate decision before purchase also needs the first-state marginal or its first-channel inverse.

Given those identified pieces, a conventional gate compares stopping, abstention and buying at each first sign. For buying it sums the positive signed masses of all possible observed outcomes and subtracts the charge times the probability of that first sign. It then sums the maxima over the two first signs. This charges failed attempts and permits acting after a miss when warranted. The calculation uses known channel matrices and conventional conditional expected utility.

## Statistical cost of weak signals

For independent episodes, each raw timely moment contribution is bounded in [-1,1], counting a miss as zero. The two-sided Hoeffding bound and a union bound give all four moments absolute error at most e=sqrt(2 log(8/delta)/n), with probability at least 1-delta. Each reconstructed latent mass then has error at most e(1+1/abs(rho0))(1+1/abs(rho1))/4. Apply the same simultaneous bound to the four row-mass and row-contrast contributions. The error in one timely payoff mass is at most e*(abs(1+5*b*rho1)+abs(b+5/rho1))/4. A confidence bound for the complete buy decision must also cover the missed and immediate action terms and the attempt cost. Dependent episodes require a separate sampling argument.

An exact contrast supplies a lower bound on statistical effort. Start with independent fair hidden signs (reversal hazard 1/2), q=1/2 and both correlations 1/8. In one pair of laws, change only the timely latent interaction between +1/2 and -1/2. In a second pair, change only the timely latest-state bias between those values. Valid hidden-dependent readiness probabilities in both pairs are (1/2)*(1±contrast_indicator/2), with indicator S0*S1 or S1 as appropriate. The missed first-sign observations match. In the interaction pair the observed contrast magnitude is z=1/128; in the latest-bias pair it is z=1/16. The observed per-episode KL divergence is q*z*log((1+z)/(1-z)). Success at least 3/4 in each of the two laws requires total variation at least 1/2. Applying Pinsker's inequality to n independent episodes gives the necessary count n≥1/(2 KL). Bounding the logarithm by its series gives integer necessary counts of 8192 and 128 for these respective pairs. These are two specific lower bounds. They do not establish adequate sample sizes or a deployment performance estimate.

## The independence boundary

At reversal hazard 1/8 with both correlations 1/8, start with readiness 1/2 regardless of states and readings. Change only the two-negative raw history. There, set readiness to (11/40)/(315/518) if the second hidden state is negative, and to (9/40)/(203/518) if it is positive. Both probabilities lie between zero and one. Before selection, the posterior probabilities of those states in that raw cell are 315/518 and 203/518. The change preserves total readiness probability 1/2 in that cell and sets the timely negative posterior there to 11/20.

All four observed timely cells, the unconditional first signs and the first signs among missed reads match between laws. Both models retain the same unconditional hazard and noise channels. The independent-ready law has exact optimal value 5/4096 after a charge of 1/128. In the changed law every timely and missed act has negative expected payoff, so even free reads yield zero. Selection in this witness depends on raw readings and hidden state. With a fixed known unconditional source law and readiness depending only on the two raw signs, the timely posterior given both raw signs is the ordinary posterior. That narrower mechanism excludes the witness.

The exact zero-channel comparisons use independent fair hidden contacts and selection independent of the raw emissions given the hidden states. With first correlation zero, making readiness favor either initial hidden sign yields the same observations and timely payoff while changing missed payoff. With second correlation zero, making readiness favor either final hidden sign yields the same observations and missed payoff while changing timely payoff. In each pair one law gives optimal value 3/8 and the other gives zero.

To replay from this directory:

    python3 -IBS replay.py | diff -u check.txt -

This qualification concerns exact two-contact modeled reward. Application latency, physical behavior and the calibration of production channels have separate evidence requirements.

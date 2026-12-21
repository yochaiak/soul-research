(() => {
  'use strict';

  const channels = Object.freeze({
    absent_stratum: [3 / 38, 35 / 38],
    unstratified: [3 / 8, 7 / 8],
    uninformative: [1 / 2, 1 / 2],
  });
  const issuePayoff = [-33 / 8, 11 / 8];
  const horizon = 8;
  const reserve = 33 / 2;
  const issueReserve = 33 / 4;
  const tie = 1e-12;

  function combinations(total, matches) {
    let count = 1;
    for (let i = 1; i <= matches; i += 1) count *= (total - i + 1) / i;
    return count;
  }

  function plan(channel, prior, charge) {
    const rates = channels[channel];
    const depth = Math.min(horizon, Math.floor((reserve - issueReserve) / charge));
    const tree = Array.from({ length: depth + 1 }, (_, reads) => Array(reads + 1));
    let batch = { score: 0, reads: 0 };
    for (let reads = depth; reads >= 0; reads -= 1) {
      let batchScore = -reads * charge;
      for (let matches = 0; matches <= reads; matches += 1) {
        const weight = rates.map((rate, world) => (world === 0 ? 1 - prior : prior)
          * rate ** matches * (1 - rate) ** (reads - matches));
        const probability = weight[0] + weight[1];
        const issueValue = (weight[0] * issuePayoff[0] + weight[1] * issuePayoff[1]) / probability;
        let action = issueValue > tie ? 'issue' : 'abstain';
        let score = Math.max(0, issueValue);
        batchScore += combinations(reads, matches) * probability * score;
        if (reads < depth) {
          const match = (weight[0] * rates[0] + weight[1] * rates[1]) / probability;
          const readScore = match * tree[reads + 1][matches + 1].score
            + (1 - match) * tree[reads + 1][matches].score - charge;
          if (readScore > score + tie) {
            score = readScore;
            action = 'read';
          }
        }
        tree[reads][matches] = { belief: weight[1] / probability, score, action };
      }
      if (batchScore > batch.score + tie || Math.abs(batchScore - batch.score) <= tie) {
        batch = { score: batchScore, reads };
      }
    }

    function worldValue(world, reads, matches) {
      const { action } = tree[reads][matches];
      if (action === 'issue') return issuePayoff[world];
      if (action === 'abstain') return 0;
      return -charge + rates[world] * worldValue(world, reads + 1, matches + 1)
        + (1 - rates[world]) * worldValue(world, reads + 1, matches);
    }

    return { tree, batch, worlds: rates.map((_, world) => worldValue(world, 0, 0)) };
  }

  globalThis.AuditStudy = Object.freeze({ plan });
})();

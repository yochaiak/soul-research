(() => {
  'use strict';
  const signs=[-1,1];
  const rho=1/8;
  const hazard=1/8;
  const charge=1/128;
  const emission=(raw,hidden)=>(1+rho*raw*hidden)/2;
  const reward=hidden=>hidden===-1?2:-3;

  function experiment(selected) {
    const counts=[[0,0],[0,0]];
    const missed=[0,0];
    const timelyPayoff=[[0,0],[0,0]];
    const missedPayoff=[0,0];
    let timelyNegative=0;
    for(const firstState of signs) for(const latestState of signs) {
      for(const [i,firstRaw] of signs.entries()) for(const [j,latestRaw] of signs.entries()) {
        const mass=(firstState===latestState?1-hazard:hazard)*emission(firstRaw,firstState)*emission(latestRaw,latestState)/2;
        let ready=1/2;
        if(selected && i===0 && j===0) ready=latestState===-1?(11/40)/(315/518):(9/40)/(203/518);
        counts[i][j]+=mass*ready;
        missed[i]+=mass*(1-ready);
        timelyPayoff[i][j]+=mass*ready*reward(latestState);
        missedPayoff[i]+=mass*(1-ready)*reward(firstState);
        if(i===0 && j===0 && latestState===-1) timelyNegative+=mass*ready;
      }
    }
    let payoff=0;
    for(let i=0;i<2;i+=1) {
      const terminal=timelyPayoff[i].reduce((total,cell)=>total+Math.max(0,cell),0)+Math.max(0,missedPayoff[i]);
      payoff+=Math.max(0,terminal-charge/2);
    }
    return {counts,missed,posterior:timelyNegative/counts[0][0],payoff};
  }

  globalThis.TimelyStudy = Object.freeze({ experiment });
})();

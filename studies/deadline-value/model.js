(() => {
  'use strict';
  const readBenefit = 21 / 1024;
  const close = 1e-12;

  function compare(arrival, charge, fee) {
    const fixed = Math.max(0, arrival * readBenefit / 2 - charge);
    const blindBranch = arrival * readBenefit - charge;
    const checkBranch = arrival * Math.max(0, readBenefit - charge) - fee;
    const optimized = Math.max(0, blindBranch, checkBranch) / 2;
    let plan = 'skip';
    if (checkBranch > close && checkBranch > blindBranch + close) plan = 'check';
    else if (blindBranch > close) plan = 'try';
    return {
      fixed, blind: Math.max(0, blindBranch) / 2, optimized, plan,
      tagged: arrival * readBenefit / 2,
      untagged: Math.max(0, (213 * arrival - 192) / 2048),
    };
  }

  globalThis.DeadlineStudy = Object.freeze({ compare });
})();

"""Repair a sensor binding over exact reachable motion and issued commands."""

from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction as Q
from itertools import permutations, product

@dataclass(frozen=True)
class Binding:
    axes: tuple
    delays: tuple
    offset: tuple


@dataclass(frozen=True)
class Hypothesis:
    binding: Binding
    history: tuple


def vector(binding, history):
    return tuple(history[max(0,len(history)-1-delay)][axis] for axis,delay in
                 zip(binding.axes,binding.delays,strict=True))


def predict(binding, history):
    return tuple(None if bias is None else value+bias
                 for value,bias in zip(vector(binding,history),binding.offset,strict=True))


def fit(binding, history, frame):
    offsets = list(binding.offset)
    for i,(measured,value) in enumerate(zip(frame,vector(binding,history),strict=True)):
        if measured is None:
            continue
        inferred = measured-value
        if offsets[i] is not None and offsets[i]!=inferred:
            return None
        offsets[i] = inferred
    return replace(binding,offset=tuple(offsets))


def unique(items):
    return tuple(dict.fromkeys(items))


def record(binding):
    return dict(axes=binding.axes,delays=binding.delays,offset=binding.offset)


class ExactMotion:
    def __init__(self, labels, polarity, drive, source, ratio, grid=4):
        from projected import project
        self.project = project
        self.labels = tuple(labels)
        self.polarity = polarity
        self.drive = drive
        self.first,self.second,self.law,self.source_bound = source
        self.ratio = ratio
        self.grid = grid
        assert self.first[0]==self.second[0] and self.first[0]>0
        assert drive>0 and ratio>0

    def contact(self, slip):
        if slip.denominator!=1 or int(slip)%self.grid or abs(slip/self.ratio)>self.source_bound:
            raise ValueError('motion fell outside the certified contact envelope')
        output = self.ratio*self.law(slip/self.ratio)
        if output.denominator!=1:
            raise ValueError('nonintegral transported motion')
        return int(output)

    def step(self, history, label, depth):
        if label not in self.labels or not 0<=depth<16:
            raise ValueError('invalid native actuation')
        signed = -1 if label==self.labels[0] else 1
        command = Q(signed*self.polarity*self.drive,self.first[0])
        a,b = history[-1]
        coordinates = command,a,b,depth
        da = self.contact(self.project(self.first,coordinates))
        db = self.contact(self.project(self.second,(*coordinates,da)))
        return (*history,(a+da,b+db))[-3:]

    def observed_advance(self, histories, command, old_depth, new_depth, supply_delta):
        unreported = new_depth-old_depth-1
        if unreported not in (0,1,2) or supply_delta!=(unreported+1)*self.drive**2:
            raise ValueError('cannot bound the exact latent actuation history')
        possible = []
        for unseen in product(self.labels,repeat=unreported):
            # The count and energy supply do not reveal whether missing moves came
            # before or after the admitted command.
            for at in range(unreported+1):
                word = (*unseen[:at],command,*unseen[at:])
                for history in histories:
                    for depth,label in enumerate(word,old_depth):
                        history = self.step(history,label,depth)
                    possible.append(history)
        return unique(possible),unreported


def candidates(histories, frame):
    roles = []
    for axes in permutations((0,1)):
        for delays in product(range(3),repeat=2):
            for history in histories:
                role = fit(Binding(axes,delays,(None,None)),history,frame)
                roles.append(Hypothesis(role,history))
    return unique(roles)


def condition(pool, motion, command, old_depth, new_depth, delta, frame):
    items = []
    for row in pool:
        evolved,_ = motion.observed_advance((row.history,),command,old_depth,new_depth,delta)
        for history in evolved:
            binding = fit(row.binding,history,frame)
            if binding is not None:
                items.append(Hypothesis(binding,history))
    return unique(items)


def select_probe(pool, motion, depth, maximum, cache):
    """Partition possible delayed readouts, conditional on probe visibility."""
    root_count = len(pool)
    inspected = 0
    best = None
    for width in range(1,min(3,maximum-depth)+1):
        for word in product(motion.labels,repeat=width):
            inspected += 1
            signatures = Counter()
            cached = set()
            for item in pool:
                history = item.history
                mutable_bias = list(item.binding.offset)
                signature = []
                for at,label in enumerate(word,depth):
                    history = motion.step(history,label,at)
                    for i,value in enumerate(vector(item.binding,history)):
                        if mutable_bias[i] is None:
                            # The first future value only anchors a free offset.
                            mutable_bias[i] = -value
                            signature.append(None)
                        else:
                            signature.append(value+mutable_bias[i])
                key = tuple(signature)
                signatures[key] += 1
                if item.binding in cache:
                    cached.add(key)
            worst = max(signatures.values())
            cached_worst = max((signatures[key] for key in cached),default=root_count)
            score = worst,cached_worst,width
            if best is None or score<best[0]:
                best = score,word,len(signatures)
        if best[0][0] == 1:
            break
    if best is None:
        return None,dict(wordsInspected=0)
    if best[0][0] == root_count and not any(None in item.binding.offset for item in pool):
        return None,dict(wordsInspected=inspected,reason='visible probes cannot separate the support')
    score,word,classes = best
    return word,dict(wordsInspected=inspected,observableClasses=classes,
                     maxWitnessGroup=score[0],condition='future probe frames include both sensor slots')


def ambiguity(pool, observed):
    """An explicit observational alias with different current internal motion."""
    for i,left in enumerate(pool):
        for right in pool[i+1:]:
            if left.history[-1]==right.history[-1]:
                continue
            examples=[]
            for item in (left,right):
                values=predict(item.binding,item.history)
                assert all(y is None or y==z for y,z in zip(observed,values,strict=True))
                examples.append(dict(binding=record(item.binding),latentHistory=item.history,
                                     forecastFrame=values))
            return dict(observed=observed,witnesses=examples,distinctCurrentMotions=True)
    return None

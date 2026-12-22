"""Restore a qualified sensor binding on an already calibrated native Scope."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter_ns

from controller import (
    Binding, ExactMotion, ambiguity, candidates, condition, fit, predict, record, select_probe, unique,
)


HERE = Path(__file__).resolve().parent
CLAIMED_CHANGE = Binding((0,1),(1,0),(53111,-88005))


class Live:
    def __init__(self, daemon):
        self.process = subprocess.Popen([daemon],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.requests = []
        self.output = [self.process.stdout.readline().strip()]

    def send(self, request):
        line = str(request)
        self.requests.append(line)
        self.process.stdin.write(line+'\n')
        self.process.stdin.flush()
        report = self.process.stdout.readline().strip()
        self.output.append(report)
        return report.split(',')

    def close(self):
        self.process.stdin.close()
        assert self.process.wait(timeout=5)==0


def sample(row):
    kind,label,depth,supplied,c0,c1 = row
    assert kind == 'sample'
    frame = tuple(None if x=='_' else int(x) for x in (c0,c1))
    return int(label),int(depth),int(supplied),frame


def acquire_lease(live, depth):
    tag,start,end = live.send('hold')
    if tag!='lease' or int(start)!=depth or not depth<int(end)<=16:
        raise RuntimeError('binding stationarity has no current lease')
    return int(end)


def online(daemon, model, initial):
    live = Live(daemon)
    event, decisions, restored = [], [], []
    alias = silent_match = None
    elapsed_ns=0
    try:
        tag,l0,l1,s0,s1=live.output[0].split(',')
        assert tag=='hello' and (int(l0),int(l1))==model.labels
        assert (int(s0),int(s1))==initial.offset
        known = initial
        cache = {known:known}
        lease = depth = supplied = 0
        latent = (((0,0),),)
        pool = None
        while depth<16:
            if pool is None:
                chosen = model.labels[depth%2]
            else:
                started = perf_counter_ns()
                route,plan=select_probe(pool,model,depth,lease,cache)
                elapsed_ns += perf_counter_ns()-started
                if route is None:
                    raise ValueError('no qualified informative probe within the current lease')
                chosen=route[0]
                decisions.append(dict(afterDepth=depth,plan=route,**plan))

            admitted,new_depth,total,frame = sample(live.send(chosen))
            assert admitted==chosen
            advanced,missed = model.observed_advance(latent,chosen,depth,new_depth,total-supplied)
            notes = dict(depth=new_depth,command=chosen,visible=frame,
                         unobservedActuations=missed,qualified=False)
            if pool is None:
                compatible = unique(history for history in advanced if fit(known,history,frame)==known)
                if not compatible or missed:
                    notes['oldRoleInconsistent']=not bool(compatible)
                    notes['detectionGap']=bool(missed)
                    notes['inconsistencyCandidates']=len(advanced)
                    notes['inconsistencyMotion']=tuple(history[-1] for history in advanced)
                    pool=candidates(advanced,frame)
                    assert pool
                    latent = unique(item.history for item in pool)
                    if alias is None:
                        alias = ambiguity(pool,frame)
                    lease=acquire_lease(live,new_depth)
                    notes['suppliedLeaseThrough']=lease
                    notes['candidateCount']=len(pool)
                    notes['motionCandidates']=len(latent)
                else:
                    # A matching frame outside a lease cannot eliminate other
                    # latent motion: a silent bias change could make it match.
                    latent=compatible if new_depth<=lease else advanced
                    notes['oldRoleConsistent']=True
                    if new_depth<=lease and len(latent)==1:
                        notes['qualified']=True
                        notes['binding']=record(known)
                        notes['predictedPhysical']=latent[0][-1]
                        notes['predictedSensors']=predict(known,latent[0])
                        notes['purpose']='post-qualification held frame'
                    elif restored and new_depth>lease and silent_match is None and len(latent)==1:
                        old=predict(known,latent[0])
                        reanchored=fit(Binding(known.axes[::-1],known.delays,(None,None)),latent[0],frame)
                        assert reanchored is not None and reanchored!=known and None not in frame
                        assert old==frame==predict(reanchored,latent[0])
                        silent_match=dict(depth=new_depth,oldLeaseExpiredAt=lease,visible=frame,
                                          twoBindings=(record(known),record(reanchored)),
                                          qualificationWithheld=True)
            else:
                if new_depth>lease:
                    raise ValueError('the binding lease expired before the inquiry could certify the role')
                pool=condition(pool,model,chosen,depth,new_depth,total-supplied,frame)
                if not pool:
                    raise ValueError('observations invalidated the certified diagnostic assumptions')
                latent=unique(item.history for item in pool)
                notes['candidateCount']=len(pool)
                notes['motionCandidates']=len(latent)
                if len(pool)==1 and None not in pool[0].binding.offset:
                    item=pool[0]
                    reused=item.binding in cache
                    known=cache.setdefault(item.binding,item.binding)
                    notes.update(qualified=True,binding=record(known),predictedPhysical=item.history[-1],
                                 predictedSensors=predict(known,item.history),
                                 reuseWithNewEvidence=reused,leaseThrough=lease,purpose='new role certificate')
                    restored.append((new_depth,known,lease,reused))
                    pool=None
            event.append(notes)
            depth,supplied=new_depth,total
    finally:
        live.close()
    return event,decisions,restored,alias,silent_match,live.requests,live.output,elapsed_ns


def grade_native(daemon, requests, previous, event, initial):
    frozen=subprocess.run([daemon,'--audit'],text=True,input='\n'.join(requests)+'\n',
                          capture_output=True,check=True)
    assert frozen.stdout.splitlines()==previous
    truth,hidden={},[]
    for raw in frozen.stderr.splitlines():
        tag,depth,a,b,phase=raw.split(',')
        if tag=='hidden':
            hidden.append(dict(depth=int(depth),opaqueLabel=int(a),state=(int(b),int(phase))))
        elif tag=='truth':
            truth[int(depth)]=(int(a),int(b),int(phase))
    accepted=held=reused=0
    for observed in event:
        if observed['qualified']:
            a,b,phase=truth[observed['depth']]
            assert (a,b)==observed['predictedPhysical']
            assert all(y is None or y==z for y,z in zip(
                observed['visible'],observed['predictedSensors'],strict=True))
            expected=CLAIMED_CHANGE if phase else initial
            assert observed['binding']==record(expected)
            accepted+=1
            held+=observed['purpose']=='post-qualification held frame'
            reused+=bool(observed.get('reuseWithNewEvidence'))
    return dict(qualifiedFrames=accepted,heldFrames=held,actualReuses=reused,
                allQualifiedBindingsAndHiddenMotionsExact=True,nativeUnseenCommands=hidden,
                nativePhaseAtEveryReceipt={str(depth):state[-1] for depth,state in truth.items()})


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--research',type=Path,required=True)
    args.add_argument('--archive',type=Path,required=True)
    inputs=args.parse_args()
    research=inputs.research.resolve(strict=True)
    sys.path[:0]=[str(research/name) for name in ('soul-opaque-scope-rebinding','soul-active-identification',
            'soul-scope-transport','soul-lattice-execution','soul-composed-contacts','soul-dynamic-hinges')]
    from replay import binary,portable_source
    from replay_rebinding import run_target
    from verify_chain import DOMAIN,grade_domain,learn,rows

    with tempfile.TemporaryDirectory(dir=HERE,prefix='live-') as temporary:
        work=Path(temporary)
        native=portable_source(inputs.archive,work)
        generator=binary(native,research/'soul-composed-contacts/trace.rs',work/'context')
        native_trace=work/'context.csv'
        with native_trace.open('w') as stream:
            subprocess.run([generator,'290218785','512'],stdout=stream,check=True)
        first,second,law,acquired=learn(rows(native_trace))
        grade_domain(first,second,law)
        source=first,second,law,DOMAIN
        inherited_service=research/'soul-opaque-scope-rebinding'
        earlier=binary(native,inherited_service/'serve.rs',work/'earlier')
        training,role,scale,history,_,_=run_target(earlier,source)
        initial=Binding(role.axes,role.delays,training.offsets)
        model=ExactMotion(training.affordance,role.sign,training.gain,source,scale)
        shutil.copyfile(inherited_service/'adapter.rs',work/'adapter.rs')
        shutil.copyfile(HERE/'target.rs',work/'target.rs')
        daemon=work/'live-rebinding'
        subprocess.run(['rustc','--edition=2021','-O','--cfg','verify_hidden_state',
                        '--extern',f'soul_runtime={native}',work/'target.rs','-o',daemon],check=True)
        event,probe,recovered,alias,silent,requests,replies,local=online(daemon,model,initial)
        verification=grade_native(daemon,requests,replies,event,initial)
        assert alias is not None and silent is not None
        assert len(recovered)==2 and verification['actualReuses']==1 and verification['heldFrames']>0
        with inputs.archive.open('rb') as stream:
            digest=file_digest(stream,'sha256').hexdigest()
        print(json.dumps(dict(nativeSourceSha256=digest,acquiredContext=acquired,
            previousQualifiedBinding=record(initial),previousAcquisitionPushes=len(history),
            observedLiveFrames=len(event),ordinaryCommands=len(event),
            plannedInquiries=len(probe),probePlanningLocalNs=local,restorations=[
                dict(depth=depth,binding=record(binding),leaseEnd=end,cacheReused=reuse)
                for depth,binding,end,reuse in recovered],initialAmbiguity=alias,
            silentMatchAmbiguity=silent,probe=probe,events=event,verification=verification),indent=2))


if __name__=='__main__':
    main()

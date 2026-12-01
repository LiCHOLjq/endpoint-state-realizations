import argparse, hashlib, json, platform, time
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
def kernel(P,a):
    n=len(P)
    return np.linalg.solve(np.eye(n)-a*P,(1-a)*np.eye(n))
def normalized(A):
    A=A.copy()
    deg=A.sum(axis=1)
    for i in np.flatnonzero(deg==0):A[i,i]=1
    return A/A.sum(axis=1)[:,None]
def stats(F,H):
    tv=np.abs(F-H).sum(axis=1)/2
    return dict(mean=float(tv.mean()),maximum=float(tv.max()))
def simplex(v):
    u=np.sort(v)[::-1]
    c=(np.cumsum(u)-1)/np.arange(1,len(u)+1)
    return np.maximum(v-c[np.flatnonzero(u>c)[-1]],0)
def certificates(H,names,sets=True):
    n=len(H);rows=[]
    for j in range(n):
        best=0.;best_single=0.;witness=None
        K=np.flatnonzero(np.arange(n)!=j);c=H[j,j];b=H[j,K]
        for i in range(n):
            if i==j:continue
            a=H[i,j];d=H[i,K];v=a*b-c*d;u=b+d
            best_single=max(best_single,float(np.max(v/(a+c+u))))
            if not sets:continue
            ix=np.argsort(-np.divide(v,u,out=np.zeros_like(v),where=u>0),kind='stable')
            rr=np.cumsum(v[ix])/(a+c+np.cumsum(u[ix]))
            t=int(np.argmax(rr))
            if rr[t]>best:
                best=float(rr[t]);kk=K[ix[:t+1]]
                witness=dict(source=int(names[i]),target_ids=[int(x) for x in names[kk]],probabilities=[float(a),float(b[ix[:t+1]].sum()),float(c),float(d[ix[:t+1]].sum())])
        rows.append(dict(pivot=int(names[j]),bound=best if sets else best_single,single=best_single,witness=witness))
    return rows
def check(H,P,Q,a,ids,endpoint_rows):
    n=len(P);I=np.eye(n)
    E=kernel(P,a);F=kernel(Q,a)
    # Invert with an explicit row-simplex projection and an independent Bellman fit.
    ideal=(I-(1-a)*np.linalg.solve(H,I))/a
    fixed=np.array([simplex(v) for v in ideal])
    PH=P@H;delta=(Q-P)@H
    Y=(H-(1-a)*I)/a-PH
    norm=(delta*delta).sum(axis=1)
    mix=np.clip(np.divide((delta*Y).sum(axis=1),norm,out=np.zeros(n),where=norm>1e-24),0,1)
    fitted=(1-mix[:,None])*P+mix[:,None]*Q
    rawmodels={'pooled_edges':normalized(endpoint_rows),'averaged_transitions':(P+Q)/2,'bellman_rows':fitted,'inverse_projected':fixed}
    metrics={key:stats(kernel(model,a),H) for key,model in rawmodels.items()}
    # Repeating a single teleport-adjusted distribution r on every row fits the specified start exactly.
    # For that rank-one kernel, F=(1-a)*I+a*P.
    row_cost=[];fit_error=0
    for i in range(n):
        r=(H[i]-(1-a)*I[i])/a
        assert r.min()>-1e-10 and abs(r.sum()-1)<1e-10
        R=(1-a)*I+a*np.broadcast_to(r,(n,n))
        fit_error=max(fit_error,float(np.abs(R[i]-H[i]).sum()/2))
        row_cost.append(stats(R,H)['maximum'])
    metrics['one_start_only']=dict(max_selected_row_error=fit_error,smallest_all_start_max=max(0.,min(row_cost)),largest_all_start_max=max(row_cost))
    pure_errors={k:max(r['bound'] for r in certificates(x,ids,False)) for k,x in [('layer_A',E),('layer_B',F),('union',kernel(rawmodels['pooled_edges'],a))]}
    # Compare with an iterative ensemble of two independently evolved stopped distributions.
    E_iter=I.copy();F_iter=I.copy();steps=0
    while True:
        ne=(1-a)*I+a*P@E_iter;nf=(1-a)*I+a*Q@F_iter
        steps+=1
        if max(abs(ne-E_iter).max(),abs(nf-F_iter).max())<1e-13:break
        E_iter,F_iter=ne,nf
        if steps>1800:raise ValueError('iterative failure')
    err=stats((ne+nf)/2,H)['maximum']
    assert err<1e-9 and max(pure_errors.values())<1e-10
    cert=certificates(H,ids)
    selected=[r for r in cert if r['bound']>.001+1e-10]
    for r in cert:
        assert r['bound']+1e-12>=r['single']
        if r['witness']:
            p,b,c,d=r['witness']['probabilities']
            assert abs(r['bound']-(p*b-c*d)/(p+b+c+d))<1e-10
    return dict(n=n,selected=len(selected),fraction=len(selected)/n,singleton_selected=sum(r['single']>.001+1e-10 for r in cert),maximum_bound=max(r['bound'] for r in cert),states_lower=n+len(selected),states_upper=2*n,controls=metrics,pure_control=pure_errors,iteration_max_tv=err,certificates=cert)
def run():
    p=argparse.ArgumentParser()
    p.add_argument('inputs',type=Path);p.add_argument('instances',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args()
    meta=json.loads(args.inputs.read_text());first={}
    for line in args.instances.read_text().splitlines():
        row=json.loads(line);name=row['id'].split('/')[0];first.setdefault(name,row)
    out=[]
    for key,d in first.items():
        ids=np.array(meta[key]['original_ids']);n=len(ids)
        assert n==d['n'] and [len(d[k]) for k in ['a','b']]==meta[key]['edges']
        graphs=[]
        for typ in ['a','b']:
            M=np.zeros((n,n))
            for x,y in d[typ]:M[x,y]=M[y,x]=1
            graphs.append(M)
        for name in ('full','common_once','common_core'):
            X,Y=graphs;labels=ids
            if name!='full':
                while True:
                    active=(X.sum(1)>0)&(Y.sum(1)>0)
                    if active.all():break
                    X=X[np.ix_(active,active)];Y=Y[np.ix_(active,active)];labels=labels[active]
                    if name=='common_once':break
            if len(labels)<2:continue
            P,Q=normalized(X),normalized(Y)
            for a in (.5,.85,.95):
                H=(kernel(P,a)+kernel(Q,a))/2
                result=check(H,P,Q,a,labels,np.maximum(X,Y))
                out.append(dict(network=key,scope=name,alpha=a,edges=[int(X.sum()/2),int(Y.sum()/2)],**result))
    result=dict(utc=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),numpy=np.__version__,inputs_sha256=hashlib.sha256(args.inputs.read_bytes()).hexdigest(),instances_sha256=hashlib.sha256(args.instances.read_bytes()).hexdigest(),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),rows=out)
    args.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
if __name__=='__main__':run()

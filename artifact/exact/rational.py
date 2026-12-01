"""Independent exact rational checks. python-flint >=0.9, numpy and joint.py."""
from pathlib import Path
import json,time,hashlib,itertools,random,sys
import flint
from flint import fmpq as Q, fmpq_mat as Mat
from joint import analyze,target
import numpy as np
eta=Q(3,20)
def eye(n):
    v=Mat(n,n)
    for i in range(n):v[i,i]=1
    return v
def sub(a,ix,jx):return Mat(len(ix),len(jx),[a[i,j] for i in ix for j in jx])
def diffusion(g):
    n=len(g);x=eye(n)
    for i in range(n):
        nb=[j for j in range(n) if g[i][j]]
        if not nb:x[i,i]-=1-eta
        else:
            q=(1-eta)/len(nb)
            for j in nb:x[i,j]-=q
    return eta*x.inv()
def blocks(H,S):
    n=H.nrows();S=list(S);C=sorted(set(range(n))-set(S));k=len(S)
    if not k:return [Mat(0,0),Mat(0,n),Mat(n,0),H-eta*eye(n)]
    V=sub(H,S,S).inv();D=sub(H,S,C)
    Z=sub(H,C,S)*V
    return [eye(k)-eta*V,eta*V*D,Z,sub(H,C,C)-Z*D-eta*eye(len(C))]
def passes(H,S):
    try:return all(v>=0 for m in blocks(H,S) for v in m.entries())
    except ZeroDivisionError:return False
def exact_max(H):
    n=H.nrows(); good=[i for i in range(n) if passes(H,[i])]; count=0
    for k in range(len(good),-1,-1):
        for s in itertools.combinations(good,k):
            count+=1
            if passes(H,s):return dict(best=list(s),states=2*n-k,checked=count)
def repair(H,S):
    n=H.nrows();S=list(S);C=sorted(set(range(n))-set(S));k=len(S);m=n-k;N=n+m
    X,G,Z,J=blocks(H,S);T=Mat(N,N);W=Mat(N,n)
    for B,ib,jb in [(X,0,0),(G,0,n),(Z,k,0),(J,k,n)]:
        for i in range(B.nrows()):
            for j in range(B.ncols()):T[i+ib,j+jb]=B[i,j]
    for i in range(m):T[n+i,n+i]=1-eta
    for i,l in enumerate(S+C+C):W[i,l]=1
    assert all(v>=0 for v in T.entries())
    assert all(sum(T[i,j] for j in range(N))==1-eta for i in range(N))
    endpoint=eta*(eye(N)-T).inv()*W
    assert all(endpoint[u,j]==H[i,j] for u,i in enumerate(S+C) for j in range(n))
def generated():
    rng=random.Random(2941);cases=[]
    for n in (3,4,5,6):
        for case in range(3):
            split=[rng.randrange(2) for _ in range(n)];labels=list(range(n))+[i for i in range(n) if split[i]]
            N=len(labels);P=Mat(N,N);W=Mat(N,n);B=Mat(n,N)
            for i,l in enumerate(labels):
                W[i,l]=1
                v=[rng.randrange(4) for _ in labels]
                if not sum(v):v[i]=1
                for j,w in enumerate(v):P[i,j]=Q(w,sum(v))
            for i in range(n):
                states=[u for u,l in enumerate(labels) if l==i]
                for u in states:B[i,u]=Q(1,len(states))
            H=eta*B*(eye(N)-(1-eta)*P).inv()*W
            single=[i for i,v in enumerate(split) if not v];assert passes(H,single)
            opt=exact_max(H);repair(H,opt['best'])
            assert opt['states']<=N
            cases.append(dict(n=n,planted_states=N,planted_single=single,**opt))
    return cases
def main():
    d=Path('.');data=json.loads(Path('joint.json').read_text());rows={}
    for l in Path('instances.jsonl').read_text().splitlines():
        row=json.loads(l);rows.setdefault(row['id'].split('/')[0],row)
    out=dict(flint=flint.__version__,synthetic=generated(),graphs={});print('generated',len(out['synthetic']),flush=True)
    for key,r in rows.items():
        n=r['n'];G=[]
        for typ in ['a','b']:
            a=np.zeros((n,n),dtype=int)
            for i,j in r[typ]:a[i,j]=a[j,i]=1
            G.append(a)
        H=(diffusion(G[0])+diffusion(G[1]))/2
        num=data['rows'][key];S=num['feasible_members'];t=time.perf_counter();print('rational H',key,flush=True)
        assert passes(H,S);positive=set(S);negative=[];single=set(num['individually_feasible'])
        # A joint feasibility proof covers each of its singleton subsets.
        for i in sorted(set(range(n))-positive):
            if passes(H,[i]):positive.add(i)
            else:negative.append(i)
        assert positive==single
        res=dict(exact_singletons=sorted(positive),exact_infeasible=negative,exact_joint=S,states_constructible=2*n-len(S),exact_if_all_feasible_joint=len(S)==len(positive))
        res['small_exact']=[]
        for row in num['induced_examples']:
            ix=row['indices'];h=(diffusion(G[0][np.ix_(ix,ix)])+diffusion(G[1][np.ix_(ix,ix)]))/2
            o=exact_max(h);repair(h,o['best']);assert len(o['best'])==row['maximum_singletons_by_exhaustion'];res['small_exact'].append(o)
        # A minimal infeasible set and checks of all its maximal proper subsets.
        if not res['exact_if_all_feasible_joint']:
            s=sorted(positive)
            for i in sorted(positive):
                trial=[j for j in s if j!=i]
                if not passes(H,trial):s=trial
            assert not passes(H,s) and all(passes(H,[j for j in s if j!=i]) for i in s)
            res['minimal_obstruction']=s
        res['seconds']=time.perf_counter()-t;out['graphs'][key]=res;print(key,n,len(positive),len(S),res.get('minimal_obstruction'),res['seconds'],flush=True);Path('rational.json').write_text(json.dumps(out))
if __name__=='__main__':main()

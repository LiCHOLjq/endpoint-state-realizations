"""Probe the sole candidate 142-singleton EU Air configuration at TV 1/1000."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog
from scipy import sparse


def row_dual(h, s, c, i, epsilon):
    # A bounded payoff f and an upper bound t for its attainable continuation
    # values give H_i f <= eta f_i + e + alpha t in every feasible model.
    n=len(h)
    values=np.concatenate((h[s], np.eye(n)[c]))
    offsets=np.array([(-epsilon if j==i else epsilon) for j in s]+[0.]*len(c))
    obj=np.zeros(n+1)
    obj[:n]=-h[i]
    obj[i]+=.15
    obj[n]=.85
    sol=linprog(obj,A_ub=np.column_stack((values,-np.ones(n))),b_ub=-offsets,
                bounds=[(0,1)]*n+[(None,None)],method='highs')
    if not sol.success:raise RuntimeError(sol.message)
    f=np.clip(sol.x[:n],0,1)
    margin=h[i]@f-.15*f[i]-epsilon-.85*np.max(values@f+offsets)
    return float(margin), f


def refit(h, continuation, s, c):
    # Eliminate the active state's return to itself analytically. The fraction
    # assigned to immediate stopping after this elimination can lie in [.15,1].
    n=len(h);k=len(s);q=n+len(c)
    t=np.zeros((q,q));t[n:,n:]=np.eye(len(c))
    identity=np.eye(n)
    base=np.concatenate((continuation[s],identity[c]))
    for u,i in enumerate(s+c):
        basis=base.copy()
        basis[u]=identity[i]
        # For C starts there was already an absorbing state with label i.
        # Losing its explicit column is harmless as its weight is combined
        # with the elimination-adjusted immediate stop weight.
        b=sparse.csc_matrix(basis.T)
        ub=sparse.bmat([[b,-sparse.eye(n)],[-b,-sparse.eye(n)]],format='csc')
        bounds=[(0,1)]*n+[(0,None)]*n
        bounds[u]=(.15,1)
        sol=linprog(np.r_[np.zeros(n),np.ones(n)],A_ub=ub,b_ub=np.r_[h[i],-h[i]],
                    A_eq=np.r_[np.ones(n),np.zeros(n)][None,:],b_eq=[1.],bounds=bounds,method='highs',
                    options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
        if not sol.success:raise RuntimeError(sol.message)
        w=np.maximum(sol.x[:n],0)
        stop=w[u];w[u]=0
        factor=.15/stop
        t[u,:k]=factor*w[:k];t[u,n:]=factor*w[k:]
        t[u,u]+=1-factor
        t[u]/=t[u].sum()
    return t


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','rational','primary','output'):parser.add_argument(name,type=Path)
    args=parser.parse_args()
    from external_verify import graph_rows, read_raw
    from joint import blocks, target
    key='EU-Air-Transportation-Multiplex'
    _,edges,_=read_raw(args.archive)
    labels,graphs=graph_rows(edges,'full')
    h=target(*[g.astype(float) for g in graphs])
    exact=json.loads(args.rational.read_text())['graphs'][key]['exact_joint']
    primary=next(row for row in json.loads(args.primary.read_text())['scopes']
                 if row['network']==key and row['scope']=='full')
    split={r['pivot'] for r in primary['witnesses']}
    s=[j for j,x in enumerate(labels) if x not in split]
    extra,=set(s)-set(exact)
    assert len(s)==142 and set(exact)<set(s) and labels[extra]==119
    n=len(labels);s,c,x,b,z,j=blocks(h,s)
    m=np.block([[x,b],[z,j]])
    q=n+len(c);k=len(s)
    emit=np.eye(n)[s+c+c]
    t=np.zeros((q,q));t[:n,:k]=m[:,:k];t[:n,n:]=m[:,k:];t[n:,n:]=.85*np.eye(len(c))
    t=np.maximum(t,0)
    t/=t.sum(1)[:,None]
    truth=np.linalg.solve(np.eye(q)-.85*t,.15*emit)
    tv=np.abs(truth[:n]-h[s+c]).sum(1)/2
    print('clipped block TV',tv.max(),flush=True)
    top=float('-inf'); win=None
    for a in np.argsort(-tv):
        i=(s+c)[a]
        score,f=row_dual(h,s,c,i,.001)
        if score>top:
            top=score;win=(i,f)
        if score>1e-8:break
    i,f=win
    print('dual margin',top,'id',labels[i],flush=True)
    out=dict(one_additional_singleton=labels[extra],states=q,clipped_block_max_tv=float(tv.max()),
             dual_margin=top,dual_source=labels[i],probability_payoff=f.tolist(),original_ids=labels)
    current=h.copy()
    scores=[]
    best=None
    for iteration in range(3):
        new_t=refit(h,current,s,c)
        predicted=np.linalg.solve(np.eye(q)-.85*new_t,.15*emit)[:n]
        residual=np.abs(predicted-h[s+c]).sum(1)/2
        score=float(residual.max())
        if best is None or score<min(scores):best=new_t.copy()
        scores.append(score)
        print('row refit',iteration,score,flush=True)
        if score<.001:break
        current[s+c]=.5*predicted+.5*current[s+c]
    out['refit_max_tv']=scores
    np.savez_compressed(args.output.with_suffix('.npz'),transition=best,labels=np.array(labels)[s+c+c])
    args.output.write_text(json.dumps(out))


if __name__=='__main__':
    main()

"""Independent original-ID and finite geometric-walk checks at alpha=17/20.

Usage: python3 external_verify.py SOURCE_ZIP_ROOT results_extended.json zero_gates.json
Place each original source.zip in SOURCE_ZIP_ROOT/<network>/source.zip.
"""
import argparse
import hashlib
import json
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix


SCALE = 10**13
HORIZON = 205
DEN = 2 * SCALE
TOL = DEN // 1000


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_raw(path):
    with zipfile.ZipFile(path) as archive:
        name, = [x for x in archive.namelist() if x.endswith('.edges') and '/._' not in x]
        raw = archive.read(name)
    edges = defaultdict(set)
    for line in raw.splitlines():
        if line.strip() and not line.startswith(b'#'):
            layer, u, v = map(int, line.split()[:3])
            if u != v:
                edges[layer].add((min(u,v),max(u,v)))
    layers = sorted(edges,key=lambda i:(-len(edges[i]),i))[:2]
    return layers, [edges[i] for i in layers], hashlib.sha256(raw).hexdigest()


def graph_rows(edges, scope):
    active = set(v for layer in edges for arc in layer for v in arc)
    if scope != 'full':
        while True:
            incident = [{v for e in layer if all(u in active for u in e) for v in e} for layer in edges]
            subset = set.intersection(*incident)
            if subset == active:break
            active = subset
            if scope == 'common_once':break
    names = sorted(active)
    pos = {u:i for i,u in enumerate(names)}
    rows = []
    for layer in edges:
        graph = np.zeros((len(names),len(names)),dtype=np.int64)
        for u,v in layer:
            if u in active and v in active:
                graph[pos[u],pos[v]] = graph[pos[v],pos[u]] = 1
        rows.append(graph)
    return names, rows


def walk_floor(adjacency):
    graph = adjacency.copy()
    isolated = np.flatnonzero(graph.sum(axis=1) == 0)
    graph[isolated,isolated] = 1
    deg = graph.sum(axis=1)
    n = len(deg)
    if 20 * int(deg.max()) * SCALE >= np.iinfo(np.int64).max:
        raise ValueError('64-bit fixed-point safety bound exceeded')
    graph = csr_matrix(graph)
    constant = np.diag(3 * SCALE * deg)
    x = np.zeros((n,n),dtype=np.int64)
    for _ in range(HORIZON):
        x = (constant + 17 * (graph @ x)) // (20 * deg[:,None])
    # The exact H_t has nonnegative entries. Every down-rounding preserves a
    # componentwise lower bound on H. The missing mass bounds any set error.
    slack = SCALE - x.sum(axis=1)
    if np.any(slack < 0) or slack.max()/SCALE > (17/20)**HORIZON + n/(SCALE*(1-17/20)) + 1e-15:
        raise ValueError('geometric truncation/error-budget test failed')
    return x


def positive_witness(row, i, j, cols, pm, slack):
    a,b,c,d = (int(pm[i,j]), int(pm[j,cols].sum()), int(pm[j,j]), int(pm[i,cols].sum()))
    si,sj = int(slack[i]),int(slack[j])
    # Simultaneous lower numerator / upper denominator, Python arbitrary-size integers.
    margin = a*b - (c+sj)*(d+si) - TOL*(a+b+c+d+2*si+2*sj)
    gap = max(0,a*b-(c+sj)*(d+si))
    lower = gap / (DEN*(a+b+c+d+2*si+2*sj))
    if max(abs(v/DEN-f) for v,f in zip((a,b,c,d),row['witness']['probabilities'])) > max(si,sj)/DEN+3e-13:
        raise ValueError(('raw-ID witness probability mismatch',row['pivot']))
    return margin > 0, lower


def verify_scope(row, labels, graphs):
    n=len(labels)
    if len(labels)!=row['n'] or [int(m.sum())//2 for m in graphs]!=row['edges']:
        raise ValueError('raw input mismatch')
    certs={z['pivot']:z for z in row['certificates']}
    if set(certs)!=set(labels):raise ValueError('original vertex IDs differ')
    pos={v:i for i,v in enumerate(labels)}
    pm=walk_floor(graphs[0])+walk_floor(graphs[1])
    slack=DEN-pm.sum(axis=1)
    f=pm/DEN
    records=[]; max_upper_surplus=0.0
    for j,v in enumerate(labels):
        rec=certs[v]
        if rec['witness']:
            i=pos[rec['witness']['source']]
            cols=[pos[u] for u in rec['witness']['target_ids']]
            if j in cols or len(cols)!=len(set(cols)) or i==j:raise ValueError('invalid witness labels')
            strict,lower=positive_witness(rec,i,j,cols,pm,slack)
        else:
            strict,lower=False,0.
        declared=rec['bound']>.001+1e-10
        if lower+3e-9<rec['bound']:
            raise ValueError(('declared bound is not attained by saved witness',v))
        if declared!=strict: raise ValueError(('conservative label decision disagrees',v))
        if declared:
            records.append(dict(pivot=v,source=labels[i],targets=[labels[k] for k in cols],replayed_bound_lower=lower))
        # Fractional optimization check without ratio sorting. For candidate
        # score r the optimal set collects indices with positive v_k - r u_k.
        ratio=float(rec['bound'])+3e-9
        eligible=np.arange(n)!=j
        # Expand row slack upwards in a and in total target mass; lower c and d.
        ai=f[:,j]
        cj=f[j,j]
        coeff=ai+slack/DEN-ratio
        gain=coeff[:,None]*f[j,eligible]-(cj+ratio)*f[:,eligible]
        upper=(np.maximum(gain,0).sum(axis=1) + np.maximum(coeff,0)*slack[j]/DEN
               -ratio*(ai+cj))
        surplus=float(upper[eligible].max())
        max_upper_surplus=max(max_upper_surplus,surplus)
        if surplus>3e-13: raise ValueError(('target subsets beat declared optimum',v,surplus))
        if not declared:
            # Exact all-source/all-set sign test at epsilon=1/1000, independent
            # of floating-point optimization and of the stored solver's order.
            bj=[int(x) for x in pm[j]]
            c=bj[j]
            for i in range(n):
                if i==j:continue
                a=int(pm[i,j]); coeff=a+int(slack[i])-TOL
                excess=sum(max(0,coeff*bj[k]-(c+TOL)*int(pm[i,k])) for k in range(n) if k!=j)
                excess+=max(0,coeff)*int(slack[j])-TOL*(a+c)
                if excess>0:raise ValueError(('split threshold unresolved',v,labels[i]))
    if len(records)!=row['selected']:raise ValueError('count disagreement')
    return dict(network=row['network'],scope=row['scope'],vertices=n,
                exact_threshold_certified=len(records),threshold_rejected=n-len(records),
                max_row_missing_mass=float(slack.max()/DEN),witnesses=records,
                original_ids=labels,max_competing_set_surplus=max_upper_surplus)


def fixed_toy():
    a=Fraction(17,20)
    def rows(dest):
        return [[Fraction(j==v) for j in range(len(dest))] for v in dest]
    def mm(x,y):
        return [[sum(v*w for v,w in zip(row,col)) for col in zip(*y)] for row in x]
    def kernel(p):
        # All chains used below are absorbing after exactly two transitions.
        n=len(p);q=mm(p,p)
        assert mm(q,p)==q
        return [[(1-a)*int(i==j)+a*(1-a)*p[i][j]+a*a*q[i][j] for j in range(n)] for i in range(n)]
    layer_a=kernel(rows([1,2,2,3])); layer_b=kernel(rows([2,3,2,3]))
    target=[[(x+y)/2 for x,y in zip(rr,ss)] for rr,ss in zip(layer_a,layer_b)]
    # States S,V0,V1,R,T; both observed-label V states emit the same ID.
    hidden=rows([1,3,4,3,4]);hidden[0]=[0,Fraction(1,2),0,Fraction(1,2),0]
    start=[[1,0,0,0,0],[0,Fraction(1,2),Fraction(1,2),0,0],[0,0,0,1,0],[0,0,0,0,1]]
    emitted=mm(mm(start,kernel(hidden)),[[int(i==j) for j in range(4)] for i in (0,1,1,2,3)])
    assert emitted==target
    x,b,c,d=target[0][1],target[1][3],target[1][1],target[0][3]
    cert=(x*b-c*d)/(x+b+c+d)
    assert cert>Fraction(1,1000)
    # Pure-layer controls are exact rational kernels.
    controls=[]
    for name,layer in [('A',layer_a),('B',layer_b)]:
        worst=Fraction(0)
        for i in range(4):
            for j in range(4):
                for mask in range(16):
                    if mask & (1<<j):continue
                    k=[t for t in range(4) if mask & (1<<t)]
                    worst=max(worst,layer[i][j]*sum(layer[j][h] for h in k)-layer[j][j]*sum(layer[i][h] for h in k))
        assert worst==0
        controls.append(dict(pure=name,largest_positive_defect=str(worst)))
    return dict(labels=['S','V','R','T'],target=[[str(v) for v in rr] for rr in target],
                five_state_observed=[[str(v) for v in rr] for rr in emitted],
                hidden_order=['S','V0','V1','R','T'],pure_controls=controls,
                hidden_transition=[[str(v) for v in rr] for rr in hidden],
                hidden_start=[[str(v) for v in rr] for rr in start],
                quartet_SV_VT_VV_ST=[str(v) for v in (x,b,c,d)],
                path_product_defect=str(x*b-c*d),
                four_state_tv_lower_bound=str(cert),lower_bound_decimal=float(cert),
                model_state_minimum_at_epsilon_zero=5,model_state_minimum_at_epsilon_001=5)


def independent_nulls():
    # Rank-one jump chains forget their location after the first transition.
    # The two different frozen kernels therefore have an exact observed model.
    a=Fraction(17,20)
    out=[]
    for weights_u,weights_v in [([8,0,5,1,3],[1,5,0,11,2]),
                                 ([21,1,2,3,5,8,13],[0,8,2,0,10,4,7])]:
        n=len(weights_u)
        u=[Fraction(w,sum(weights_u)) for w in weights_u]
        v=[Fraction(w,sum(weights_v)) for w in weights_v]
        b=[(x+y)/2 for x,y in zip(u,v)]
        def kernel(p):
            return [[(1-a)*int(i==j)+a*p[j] for j in range(n)] for i in range(n)]
        fu,fv,h=kernel(u),kernel(v),kernel(b)
        assert all(h[i][j]==(fu[i][j]+fv[i][j])/2 for i in range(n) for j in range(n))
        worst=Fraction(0)
        for j in range(n):
            for i in range(n):
                if i==j:continue
                # Maximizing a signed additive sum over subsets is separable.
                gains=[h[i][j]*h[j][k]-h[j][j]*h[i][k] for k in range(n) if k!=j]
                worst=max(worst,sum(max(0,g) for g in gains))
        assert worst==0
        out.append(dict(n=n,graph_class='unequal frozen rank-one layers',
                        integer_weights_A=weights_u,integer_weights_B=weights_v,
                        exact_max_row_tv_of_visible_representation='0',
                        largest_positive_defect=str(worst),forced_splits_at_epsilon_001=0))
    return out


def main():
    import platform
    parser=argparse.ArgumentParser(description=__doc__)
    for f in ('archive_root','results','output'):parser.add_argument(f,type=Path)
    a=parser.parse_args()
    verified=[]; provenance={}
    for row in json.loads(a.results.read_text())['rows']:
        if row['alpha']!=.85:continue
        key=row['network']; path=a.archive_root/key/'source.zip'
        layers,edges,digest=read_raw(path)
        labels,graphs=graph_rows(edges,row['scope'])
        provenance[key]=dict(layers=layers,raw_sha256=digest,archive_sha256=sha(path))
        verified.append(verify_scope(row,labels,graphs))
    import scipy
    out=dict(utc=datetime.now(timezone.utc).isoformat(),
             method='integer-floor Neumann truncation with row mass completion',python=platform.python_version(),
             numpy=np.__version__,scipy=scipy.__version__,
             alpha='17/20',scale=SCALE,steps=HORIZON,geometric_tail=(17/20)**HORIZON,
             results_sha256=sha(a.results),verifier_sha256=sha(Path(__file__)),sources=provenance,
             scopes=verified,minimal_lift=fixed_toy(),additional_exact_mixture_nulls=independent_nulls())
    a.output.write_text(json.dumps(out,indent=1),encoding='utf8')


if __name__=='__main__':main()

import argparse,hashlib,json,time,sys,platform
from pathlib import Path
from itertools import combinations
import numpy as np
ETA=3/20
def target(A,B):
 def solve(g):
  g=g.copy();deg=g.sum(1);g[deg==0,deg==0]=1;P=g/g.sum(1)[:,None]
  return np.linalg.solve(np.eye(len(g))-(1-ETA)*P,ETA*np.eye(len(g)))
 return (solve(A)+solve(B))/2
def blocks(H,S):
 n=len(H);S=list(S);C=sorted(set(range(n))-set(S))
 I=np.eye(len(S));M=H[np.ix_(S,S)];F=H[np.ix_(S,C)]
 V=np.linalg.inv(M);X=I-ETA*V;G=ETA*V@F;Z=H[np.ix_(C,S)]@V;J=H[np.ix_(C,C)]-Z@F-ETA*np.eye(len(C))
 return S,C,X,G,Z,J
def feasible(H,S):
 try:B=blocks(H,S)
 except np.linalg.LinAlgError:return False
 return all(v.min(initial=0.)>=-2e-11 for v in B[2:])
def reconstruct(H,S):
 s,c,X,G,Z,J=blocks(H,S);k=len(s);m=len(c);q=k+2*m
 T=np.zeros((q,q));T[:k,:k]=X;T[:k,k+m:]=G;T[k:k+m,:k]=Z;T[k:k+m,k+m:]=J
 T[k+m:,k+m:]=(1-ETA)*np.eye(m)
 minn=T.min(initial=0.);rows=float(np.max(np.abs(T.sum(1)-(1-ETA))))
 T=np.maximum(T,0);T/=T.sum(1)[:,None]
 labels=np.eye(len(H))[s+c+c];F=np.linalg.solve(np.eye(q)-(1-ETA)*T,ETA*labels)
 err=np.max(np.abs(F[:len(H)]-H[s+c]).sum(1)/2)
 return dict(states=q,worst_row_tv=float(err),weak_negative=float(minn),row_residual=rows)
def color_bound(neighbors,order):
 colors=[]
 for i in order:
  for bag in colors:
   if neighbors[i].isdisjoint(bag):bag.add(i);break
  else:colors.append({i})
 return [sorted(bag) for bag in colors]
def analyze(H,exhaust=False):
 n=len(H);single=[i for i in range(n) if feasible(H,[i])]
 neighbors={i:set() for i in single};bad=[]
 for i,j in combinations(single,2):
  if feasible(H,[i,j]):neighbors[i].add(j);neighbors[j].add(i)
  else:bad.append((i,j))
 rng=np.random.default_rng(11626);best=[];bound=[single] if not single else [[i] for i in single]
 orders=[single,sorted(single,key=lambda i:len(neighbors[i]),reverse=True),sorted(single,key=lambda i:len(neighbors[i]))]+[list(map(int,rng.permutation(single))) for _ in range(25)]
 for o in orders:
  b=color_bound(neighbors,o)
  if len(b)<len(bound):bound=b
  chosen=[]
  for i in o:
   if all(j in neighbors[i] for j in chosen) and feasible(H,chosen+[i]):chosen.append(i)
  if len(chosen)>len(best):best=chosen
 numeric_max=None
 if exhaust:
  feasible_sets=[[]]
  for i in single:
   feasible_sets.extend([S+[i] for S in list(feasible_sets) if all(j in neighbors[i] for j in S) and feasible(H,S+[i])])
  best=max(feasible_sets,key=len);numeric_max=len(best)
 # Carry original index order, not arbitrary graph color permutation, for replay.
 return dict(n=n,individually_feasible=single,excluded=n-len(single),incompatible_pairs=bad,pair_clique_upper=len(bound),color_classes=bound,feasible_members=best,maximum_singletons_by_exhaustion=numeric_max,construct=reconstruct(H,best))
def main():
 ap=argparse.ArgumentParser();ap.add_argument('inputs',type=Path);ap.add_argument('instances',type=Path);ap.add_argument('output',type=Path);args=ap.parse_args()
 meta=json.loads(args.inputs.read_text());rows={};out={}
 for l in args.instances.read_text().splitlines():
  r=json.loads(l);rows.setdefault(r['id'].split('/')[0],r)
 for key,r in rows.items():
  n=r['n'];graphs=[]
  for field in ['a','b']:
   A=np.zeros((n,n))
   for i,j in r[field]:A[i,j]=A[j,i]=1
   graphs.append(A)
  A,B=graphs;start=time.perf_counter();res=analyze(target(A,B));res['elapsed_seconds']=time.perf_counter()-start
  toy=[]
  for seed in (37,91):
   rng=np.random.default_rng(seed);idx=sorted(map(int,rng.choice(n,min(11,n),replace=False)));h=target(A[np.ix_(idx,idx)],B[np.ix_(idx,idx)])
   rr=analyze(h,True);rr['indices']=idx;toy.append(rr)
  res['induced_examples']=toy;res['vertex_ids']=meta[key]['original_ids'];out[key]=res
  print(key,n,len(res['individually_feasible']),len(res['incompatible_pairs']),len(res['feasible_members']),res['pair_clique_upper'],res['construct'],flush=True)
 args.output.write_text(json.dumps(dict(python=platform.python_version(),numpy=np.__version__,input_hash=hashlib.sha256(args.instances.read_bytes()).hexdigest(),source_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),alpha=1-ETA,rows=out)))
if __name__=='__main__':main()

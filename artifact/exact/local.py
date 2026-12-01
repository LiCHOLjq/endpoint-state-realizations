import json,itertools,hashlib,time
from pathlib import Path
import numpy as np
from joint import target,feasible,reconstruct
from rational import diffusion,passes
rng=np.random.default_rng(2611)
allcases={}
for l in Path('instances.jsonl').read_text().splitlines():
 r=json.loads(l);allcases.setdefault(r['id'].split('/')[0],r)
orig=json.loads(Path('joint.json').read_text())['rows'];out={}
for key in ('Lazega-Law-Firm','Vickers-Chan-7th-Graders'):
 r=allcases[key];n=r['n'];gs=[]
 for f in ('a','b'):
  a=np.zeros((n,n),dtype=int)
  for i,j in r[f]:a[i,j]=a[j,i]=1
  gs.append(a)
 H=target(*gs);QQ=(diffusion(gs[0])+diffusion(gs[1]))/2
 s=orig[key]['feasible_members'].copy();trials=0;changes=0
 # Exhaust one-for-two swap candidates in fixed randomized order, then saturate.
 while True:
  gain=None; candidates=rng.permutation(sorted(set(range(n))-set(s)))
  for z in rng.permutation(s):
   rem=[v for v in s if v!=z];add=[int(v) for v in candidates if feasible(H,rem+[v])]
   for i,j in itertools.combinations(add,2):
    trials+=1
    if feasible(H,rem+[i,j]):
     gain=rem+[i,j];break
   if gain:break
  if not gain:break
  s=gain;changes+=1
  for i in candidates:
   if i not in s and feasible(H,s+[i]):s.append(int(i))
 assert passes(QQ,s);print(key,'joint',len(s),'changes',changes,flush=True)
 bestpack=[]
 for restart in range(18):
  left=rng.permutation(n).tolist();pack=[]
  while left and not feasible(H,left):
   obstruction=left.copy()
   for i in list(obstruction):
    t=[j for j in obstruction if j!=i]
    if not feasible(H,t):obstruction=t
   pack.append(obstruction);left=[i for i in left if i not in obstruction]
  if len(pack)>len(bestpack):bestpack=pack
 for f in bestpack:
  assert not passes(QQ,f) and all(passes(QQ,[i for i in f if i!=v]) for v in f)
 assert all(set(f).isdisjoint(g) for f,g in itertools.combinations(bestpack,2))
 out[key]=dict(allowed=s,states_upper=2*n-len(s),state_lower=n+len(bestpack),packing=bestpack,local_exchanges=changes,feasible_pair_probes=trials,numeric_replay=reconstruct(H,s))
 print(key,out[key]['state_lower'],out[key]['states_upper'],[len(c) for c in bestpack],flush=True)
Path('local.json').write_text(json.dumps(out))

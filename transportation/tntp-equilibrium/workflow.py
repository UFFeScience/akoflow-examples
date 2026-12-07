#!/usr/bin/env python3
"""Runtime acquisition, Frank-Wolfe equilibrium solve, and result aggregation."""
from __future__ import annotations
import csv, hashlib, json, math, re, sys, time, urllib.request
from pathlib import Path

ROOT=Path(sys.argv[2] if len(sys.argv)>2 else '.')
COMMIT='d1639b4ef218c17928ba573e806ddf8ba5e7ae6d'
BASE=f'https://raw.githubusercontent.com/bstabler/TransportationNetworks/{COMMIT}'
CASES={
 'siouxfalls': {'dir':'SiouxFalls','prefix':'SiouxFalls','nodes':24,'links':76,'through':1,'objective':42.3133528710744,'link_count':76},
 'anaheim': {'dir':'Anaheim','prefix':'Anaheim','nodes':416,'links':914,'through':39,'objective':1_286_032.17109603,'link_count':914},
}
FILES={'siouxfalls':{'net':'SiouxFalls/SiouxFalls_net.tntp','trips':'SiouxFalls/SiouxFalls_trips.tntp','flow':'SiouxFalls/SiouxFalls_flow.tntp'},'anaheim':{'net':'Anaheim/Anaheim_net.tntp','trips':'Anaheim/Anaheim_trips.tntp','flow':'Anaheim/Anaheim_flow.tntp'}}
SHA={'siouxfalls':{'net':'ace99b24cec69c273ff0cf3d6d074110177f0cc0ae24b0c7a9f4f4cb5e27635c','trips':'56f9566857f3f66730fd5c4232258d7ee3ac2931a476526331afd062f4958de7','flow':'5d0b83a22ecc3ce79dabb2b2972162b78c5eda571dcb5b3687429d8397654fee'},'anaheim':{'net':'99933b415e9500b13907829c37a43cfa9141714fad5af279081e28e5f9356f9a','trips':'906893854cd0db4479c0b5f07678ce5616fa8e42e2b997f918c378309c66a94e','flow':'eecd21c2a908b6a1c6729045ea260e96df1de026f05281d341fc281f2552cebe'}}

def download(case,key):
 rel=FILES[case][key]; url=f'{BASE}/{rel}'; req=urllib.request.Request(url,headers={'User-Agent':'Akoflow-Community-Explorer/1.0'})
 with urllib.request.urlopen(req,timeout=60) as r: data=r.read()
 digest=hashlib.sha256(data).hexdigest()
 if digest!=SHA[case][key]: raise ValueError(f'{case}/{key} SHA-256 mismatch: {digest}')
 p=ROOT/'inputs'/case/(key+'.tntp'); p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
 return {'url':url,'sha256':digest,'sizeBytes':len(data)}

def parse_network(path):
 meta={}; edges=[]
 for line in path.read_text().splitlines():
  m=re.match(r'^\s*<([^>]+)>\s+([^\s]+)',line)
  if m: meta[m.group(1).strip().lower()]=m.group(2).strip(); continue
  if line.lstrip().startswith(('~','<')): continue
  vals=line.strip().rstrip(';').split()
  if len(vals)>=7:
   try:
    u,v=map(int,vals[:2]); cap,length,free,b,power=map(float,vals[2:7]);
    if cap<=0 or free<=0 or b<0 or power<=0: raise ValueError('invalid link params')
    edges.append((u,v,cap,free,b,power))
   except ValueError as e:
    if 'invalid link' in str(e): raise
 return meta,edges

def parse_trips(path):
 text=path.read_text(); total_match=re.search(r'<TOTAL OD FLOW>\s+([\d.]+)',text,re.I); declared=float(total_match.group(1)) if total_match else None
 trips=[]; origin=None
 for line in text.splitlines():
  m=re.search(r'Origin\s+(\d+)',line,re.I)
  if m: origin=int(m.group(1)); continue
  if origin is None or line.lstrip().startswith('<'): continue
  for d,q in re.findall(r'(\d+)\s*:\s*([\d.]+)',line):
   if float(q)>0: trips.append((origin,int(d),float(q)))
 return trips,declared

def parse_flow(path):
 d={}
 for line in path.read_text().splitlines()[1:]:
  v=line.split()
  if len(v)>=4:
   try:d[(int(v[0]),int(v[1]))]=float(v[2])
   except ValueError:pass
 return d

def prepare(case):
 import numpy as np
 root=ROOT/'inputs'/case; meta,edges=parse_network(root/'net.tntp'); trips,declared=parse_trips(root/'trips.tntp'); ref=parse_flow(root/'flow.tntp'); cfg=CASES[case]
 if int(meta['number of nodes'])!=cfg['nodes'] or int(meta['number of links'])!=cfg['links'] or len(edges)!=cfg['links']: raise ValueError(f'{case} network counts mismatch')
 if int(meta['first thru node'])!=cfg['through']: raise ValueError(f'{case} first-through mismatch')
 actual=sum(x[2] for x in trips)
 if declared is not None and abs(actual-declared)>1e-7*max(1,actual): raise ValueError(f'{case} OD total mismatch')
 if len(ref)!=len(edges): raise ValueError(f'{case} reference flow count mismatch')
 ids=sorted({u for u,*_ in edges}|{v for _,v,*_ in edges}); idx={n:i for i,n in enumerate(ids)}
 edge_idx=np.array([(idx[u],idx[v]) for u,v,*_ in edges],dtype=int)
 if not set((u,v) for u,v,*_ in edges)==set(ref): raise ValueError(f'{case} directed reference arc keys mismatch')
 arr=np.array([[cap,free,b,p] for _,_,cap,free,b,p in edges],float)
 demands=[(idx[o],idx[d],q,o,d) for o,d,q in trips]
 return {'case':case,'ids':ids,'idx':idx,'edge_idx':edge_idx,'arr':arr,'demands':demands,'ref':ref,'meta':meta,'declared':declared,'inputHashes':{k:hashlib.sha256((root/(k+'.tntp')).read_bytes()).hexdigest() for k in ('net','trips','flow')}}

def costs(data,x):
 import numpy as np
 cap,free,b,p=data['arr'].T
 ratio=np.maximum(x,0)/cap
 return free*(1+b*np.power(ratio,p))

def aon(data,c):
 import numpy as np
 from scipy.sparse import csr_matrix
 from scipy.sparse.csgraph import dijkstra
 n=len(data['ids']); u=data['edge_idx'][:,0]; v=data['edge_idx'][:,1]
 mat=csr_matrix((c,(u,v)),shape=(n,n)); flows=np.zeros(len(c)); costmat=dijkstra(mat,directed=True,return_predecessors=True)
 dist,pred=costmat
 for oi,di,q,o,d in data['demands']:
  if not np.isfinite(dist[oi,di]): raise ValueError(f'unreachable positive OD {o}->{d}')
  cur=di; guard=0
  while cur!=oi:
   par=int(pred[oi,cur]);
   if par<0: raise ValueError(f'no path for OD {o}->{d}')
   candidates=np.flatnonzero((u==par)&(v==cur))
   if len(candidates)!=1: raise ValueError('ambiguous directed arc key')
   flows[candidates[0]]+=q; cur=par; guard+=1
   if guard>n: raise ValueError('predecessor cycle')
 return flows,dist

def beckmann(data,x):
 import numpy as np
 cap,free,b,p=data['arr'].T; z=np.maximum(x,0)/cap
 return float(np.sum(free*(x + b*cap*np.power(z,p+1)/(p+1))))

def solve(case):
 import numpy as np
 from scipy.optimize import minimize_scalar
 t0=time.perf_counter(); data=prepare(case); cfg=CASES[case]; x,_=aon(data,costs(data,np.zeros(len(data['arr'])))); history=[]; max_iter=1200; tol=1e-5
 for it in range(1,max_iter+1):
  c=costs(data,x); y,_=aon(data,c); gap=max(0.0,float(np.dot(x-y,c))); denom=max(float(np.dot(x,c)),1e-30); rgap=gap/denom
  obj=beckmann(data,x); history.append({'iteration':it,'objective':obj,'relativeGap':rgap,'dualityGap':gap})
  if rgap<=tol: break
  delta=y-x
  res=minimize_scalar(lambda a:beckmann(data,x+a*delta),bounds=(0,1),method='bounded',options={'xatol':1e-12})
  alpha=float(res.x); x=x+alpha*delta
  if it%100==0:
   (ROOT/'outputs'/case).mkdir(parents=True,exist_ok=True); np.savez_compressed(ROOT/'outputs'/case/'checkpoint.npz',flow=x,iteration=it)
 c=costs(data,x); y,dist=aon(data,c); gap=max(0.0,float(np.dot(x-y,c))); rgap=gap/max(float(np.dot(x,c)),1e-30); obj=beckmann(data,x)
 cfg_obj=cfg['objective']; rel_obj=abs(obj-cfg_obj)/cfg_obj
 link_errors=[]
 for (u,v),flow in zip(data['edge_idx'],x):
  orig=(data['ids'][u],data['ids'][v]); rv=data['ref'][orig]; link_errors.append(abs(flow-rv))
 metrics={'instance':case,'nodes':cfg['nodes'],'links':cfg['links'],'firstThroughNode':cfg['through'],'odPairs':len(data['demands']),'totalDemand':sum(item[2] for item in data['demands']),'iterations':len(history),'converged':rgap<=tol,'relativeEquilibriumGap':rgap,'beckmannObjective':obj,'referenceBeckmannObjective':cfg_obj,'relativeObjectiveError':rel_obj,'meanAbsoluteLinkFlowError':float(np.mean(link_errors)),'maxAbsoluteLinkFlowError':float(np.max(link_errors)),'elapsedSeconds':time.perf_counter()-t0,'inputHashes':data['inputHashes'],'history':history,'flow':[float(v) for v in x],'arcKeys':[[data['ids'][u],data['ids'][v]] for u,v in data['edge_idx']]}
 metrics['totalDemand']=sum(item[2] for item in data['demands'])
 (ROOT/'outputs'/case).mkdir(parents=True,exist_ok=True); (ROOT/'outputs'/case/'result.json').write_text(json.dumps(metrics,indent=2)+'\n')
 with (ROOT/'outputs'/case/'flows.csv').open('w') as f:
  w=csv.writer(f); w.writerow(['from','to','flow','travel_time','reference_flow','absolute_error'])
  for j,((u,v),flow,err) in enumerate(zip(metrics['arcKeys'],x,link_errors)): w.writerow([u,v,float(flow),float(costs(data,x)[j]),data['ref'][(u,v)],err])
 return metrics

def acquire():
 manifest={'source':f'https://github.com/bstabler/TransportationNetworks/tree/{COMMIT}','commit':COMMIT,'cases':{}}
 for case in CASES:
  manifest['cases'][case]={k:download(case,k) for k in ('net','trips','flow')}
 (ROOT/'inputs/manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 print(json.dumps({'prepared':list(CASES),'manifest':manifest}))

def aggregate():
 import matplotlib.pyplot as plt
 rows=[json.loads((ROOT/'outputs'/case/'result.json').read_text()) for case in CASES]
 out={'cases':[{k:r[k] for k in ('instance','nodes','links','odPairs','totalDemand','iterations','converged','relativeEquilibriumGap','beckmannObjective','referenceBeckmannObjective','relativeObjectiveError','meanAbsoluteLinkFlowError','maxAbsoluteLinkFlowError','elapsedSeconds')} for r in rows], 'passed':all(r['converged'] and r['relativeEquilibriumGap']<=1e-5 and r['relativeObjectiveError']<=1e-4 for r in rows)}
 (ROOT/'outputs/summary.json').write_text(json.dumps(out,indent=2)+'\n')
 fig,ax=plt.subplots(1,2,figsize=(11,4.2))
 for a,r in zip(ax,rows):
  h=r['history']; a.plot([v['iteration'] for v in h],[v['relativeGap'] for v in h]); a.axhline(1e-5,color='r',ls='--'); a.set_yscale('log'); a.set_title(r['instance']); a.set_xlabel('Frank–Wolfe iteration'); a.set_ylabel('relative equilibrium gap')
 fig.tight_layout(); fig.savefig(ROOT/'outputs/equilibrium-convergence.png',dpi=160); plt.close(fig); print(json.dumps(out))

if __name__=='__main__':
 action=sys.argv[1]
 if action=='acquire': acquire()
 elif action=='solve':
  case=sys.argv[3]; shared=Path('.')/'inputs'/case; local=ROOT/'inputs'/case
  if shared.resolve()!=local.resolve():
   import shutil; shutil.copytree(shared,local,dirs_exist_ok=True)
  print(json.dumps(solve(case)))
 elif action=='aggregate':
  shared=Path('.')/'outputs'
  if shared.resolve()!=ROOT.resolve():
   import shutil; shutil.copytree(shared,ROOT,dirs_exist_ok=True)
  aggregate()
 else: raise SystemExit('action must be acquire, solve, or aggregate')

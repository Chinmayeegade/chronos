"""Synthetic liquidity stress, network propagation, and sample-average CVaR reserve allocation."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
import networkx as nx
from scipy.optimize import linprog
from scipy import sparse

REGIMES={"2008-inspired credit freeze":(1.35,.65,.24),"2020-inspired dash for cash":(1.6,.8,.18),"2022-inspired margin shock":(1.9,.5,.12)}

def load_network(path):
    banks=pd.read_csv(path/'institutions.csv').sort_values('institution')
    edges=pd.read_csv(path/'exposures.csv'); n=len(banks)
    graph=nx.DiGraph();graph.add_nodes_from(range(n));graph.add_weighted_edges_from(edges[['from','to','notional']].itertuples(index=False,name=None))
    weights=nx.to_numpy_array(graph,nodelist=list(range(n)),weight='weight'); weights/=np.maximum(weights.sum(axis=1,keepdims=True),1)
    base=100+0.02*banks.margin.to_numpy()+0.0002*banks.paid.to_numpy()
    snapshots=[]
    temporal=pd.read_csv(path/'temporal_exposures.csv')
    for _,window in temporal.groupby('window'):
        g=nx.DiGraph();g.add_nodes_from(range(n));g.add_weighted_edges_from(window[['from','to','notional']].itertuples(index=False,name=None))
        w=nx.to_numpy_array(g,nodelist=list(range(n)),weight='weight');w/=np.maximum(w.sum(axis=1,keepdims=True),1);snapshots.append(w)
    return base,np.stack(snapshots) if snapshots else weights[None,:,:]

def scenarios(base,weights,n,seed,regime):
    severity,loading,contagion=regime; rng=np.random.default_rng(seed)
    common=rng.standard_t(5,(n,1))/np.sqrt(5/3)
    idio=rng.normal(size=(n,len(base)))
    initial=severity*base*np.exp(np.clip(.40*(loading*common+np.sqrt(1-loading**2)*idio),-2,2))
    demands=initial.copy();weights=np.asarray(weights);weights=weights[None,:,:] if weights.ndim==2 else weights
    window=rng.integers(0,len(weights),n)
    # Each path uses three consecutive historical *synthetic* graph snapshots.
    for step in range(3):
        nxt=initial.copy()
        for j,w in enumerate(weights):
            idx=(window+step)%len(weights)==j
            nxt[idx]+=contagion*(demands[idx]@w)
        demands=nxt
    return demands

def cvar(loss,alpha=.95):
    loss=np.sort(np.asarray(loss))[::-1]; mass=(1-alpha)*len(loss); k=int(np.floor(mass+1e-10));return (loss[:k].sum()+((mass-k)*loss[k] if k<len(loss) else 0))/mass

def allocate(demand,budget,alpha=.95,beta=1.):
    """LP: min E[L]+beta*CVaR(L); L=sum_i max(d_si-x_i,0)."""
    s,n=demand.shape; ns=s*n
    # Variables reserves x[n], local shortages z[s*n], VaR eta, tail slacks u[s].
    I=sparse.eye(ns,format='csr'); X=sparse.vstack([sparse.eye(n)]*s,format='csr')
    top=sparse.hstack([-X,-I,sparse.csr_matrix((ns,1+s))],format='csr')
    group=sparse.kron(sparse.eye(s),np.ones((1,n)),format='csr')
    tail=sparse.hstack([sparse.csr_matrix((s,n)),group,-np.ones((s,1)),-sparse.eye(s)],format='csr')
    A=sparse.vstack([top,tail],format='csr'); b=np.r_[-demand.ravel(),np.zeros(s)]
    obj=np.r_[np.zeros(n),np.full(ns,1/s),beta,np.full(s,beta/((1-alpha)*s))]
    eq=sparse.csr_matrix(np.r_[np.ones(n),np.zeros(ns+1+s)][None,:]); res=linprog(obj,A_ub=A,b_ub=b,A_eq=eq,b_eq=[budget],bounds=(0,None),method='highs')
    if not res.success: raise RuntimeError(res.message)
    return res.x[:n]

def run(path,train=128,test=10000,seed=123):
    base,w=load_network(path); budget=float(base.sum()*1.5); rows=[]; allocations=[]
    for k,(name,regime) in enumerate(REGIMES.items()):
        calibration=scenarios(base,w,train,seed+2*k,regime); heldout=scenarios(base,w,test,seed+2*k+1,regime)
        policies={'equal':np.full(len(base),budget/len(base)),'exposure_proportional':base/base.sum()*budget,'cvar_optimized':allocate(calibration,budget)}
        for policy,x in policies.items():
            assert np.isclose(x.sum(),budget) and np.all(x>=-1e-8)
            loss=np.maximum(heldout-x,0).sum(axis=1)
            rows.append(dict(regime=name,policy=policy,training_scenarios=train,test_scenarios=test,budget=budget,mean_shortfall=loss.mean(),cvar95=cvar(loss),p95=np.quantile(loss,.95),full_funding_probability=np.mean(loss<1e-8)))
            allocations.extend(dict(regime=name,policy=policy,institution=i,reserve=v) for i,v in enumerate(x))
    pd.DataFrame(rows).to_csv(path/'risk_results.csv',index=False);pd.DataFrame(allocations).to_csv(path/'allocations.csv',index=False)
    print(pd.DataFrame(rows).to_string(index=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',type=Path,default=Path('results'));p.add_argument('--train',type=int,default=128);p.add_argument('--test',type=int,default=10000);p.add_argument('--seed',type=int,default=123);a=p.parse_args();run(a.results,a.train,a.test,a.seed)

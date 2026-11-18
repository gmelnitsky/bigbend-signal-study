"""2-light worked example of the corridor timing model (Michael's formulation).
All data are MADE UP for illustration."""
import numpy as np, json
from scipy.optimize import minimize

H=3600.0
D=dict(dist=400.0, v=13.4, L=8.0, gmin=10.0, Cmin=60.0, Cmax=150.0, xmax=0.9, p=0.8,
  # veh/h
  q={(1,'EB'):1200,(1,'WB'):1000,(1,'NB'):400,(1,'SB'):300,
     (2,'EB'):1200,(2,'WB'):1000,(2,'NB'):500,(2,'SB'):350},
  s_main=3600, s_side=1800)
tau=D['dist']/D['v']

def webster_terms(C,g,q,s):
    q=q/H; s=s/H; lam=g/C; x=q/(lam*s)
    if x>=0.999 or lam<=0: return 1e3,1e3,lam,x   # outside the model's valid range (only hit by solver trial steps)
    t1=C*(1-lam)**2/(2*(1-lam*x)); t2=x**2/(2*q*(1-x))
    return t1,t2,lam,x

def w_int(a,b,C,gd):
    """integral of wait w(t) over [a,b]. w=0 if t mod C<gd else C-(t mod C). Closed form, no loops."""
    gd=min(max(gd,0.0),C)
    W=lambda u: 0.0 if u<=gd else C*(u-gd)-(u*u-gd*gd)/2   # integral over [0,u] within one cycle
    F=lambda t: np.floor(t/C)*W(C)+W(t-np.floor(t/C)*C)
    return F(b)-F(a)

def dP(phi,C,gup,gd): return w_int(phi,phi+gup,C,gd)/gup

def evaluate(C,g1,g2,w2,detail=False):
    th={1:0.0,2:w2*C}; g={1:g1,2:g2}; rows=[]; total=0.0
    for i in (1,2):
        for a in ('EB','WB','NB','SB'):
            q=D['q'][(i,a)]; main=a in('EB','WB')
            gg=g[i] if main else C-D['L']-g[i]; s=D['s_main'] if main else D['s_side']
            t1,t2,lam,x=webster_terms(C,gg,q,s)
            platoon = (a=='EB' and i==2) or (a=='WB' and i==1)
            if platoon:
                up=1 if a=='EB' else 2
                phi=(th[up]+tau-th[i])%C
                dp=dP(phi,C,g[up],g[i])
                d=(1-D['p'])*t1+D['p']*dp+t2; kind='platoon'
            else:
                phi=dp=None; d=t1+t2; kind='Webster'
            vh=q*d/H; total+=vh
            rows.append(dict(i=i,a=a,q=q,g=gg,lam=lam,x=x,t1=t1,t2=t2,phi=phi,dp=dp,d=d,vh=vh,kind=kind))
    return (total,rows) if detail else total

if __name__=='__main__':
    out={'tau':tau}
    # sample plan
    C,g1,g2,w2=80.0,44.0,44.0,0.0
    tot,rows=evaluate(C,g1,g2,w2,True); out['sample']=dict(C=C,g1=g1,g2=g2,w2=w2,total=tot,rows=rows)
    # green-wave offset for EB: theta2 = tau
    w2wave=(tau/C)%1; out['wave']=dict(w2=w2wave,total=evaluate(C,g1,g2,w2wave),rows=evaluate(C,g1,g2,w2wave,True)[1])
    # sweep
    ws=np.linspace(0,1,201); out['sweep']=[evaluate(C,g1,g2,w) for w in ws]
    # constraints
    def cons(z):
        C,g1,g2,w2=z; c=[]
        for i,gi in ((1,g1),(2,g2)):
            c+= [gi-D['gmin'], C-D['L']-gi-D['gmin']]
            for a in('EB','WB','NB','SB'):
                main=a in('EB','WB'); gg=gi if main else C-D['L']-gi; s=D['s_main'] if main else D['s_side']
                c.append(D['xmax']*s*gg - D['q'][(i,a)]*C)
        return np.array(c)
    best=None; res_all=[]
    rng=np.random.default_rng(0)
    for k in range(30):
        z0=[rng.uniform(60,150)]; z0+= [z0[0]*0.5,z0[0]*0.5,rng.uniform(0,1)]
        r=minimize(lambda z:evaluate(*z),z0,method='SLSQP',
            bounds=[(D['Cmin'],D['Cmax']),(D['gmin'],None),(D['gmin'],None),(0,1)],
            constraints=[{'type':'ineq','fun':cons}],options=dict(maxiter=300,ftol=1e-10))
        if r.success and min(cons(r.x))>-1e-6:
            res_all.append((r.fun,list(r.x)))
            if best is None or r.fun<best[0]: best=(r.fun,list(r.x))
    out['best']=best; out['nsucc']=len(res_all)
    out['distinct']=sorted(set(round(f,2) for f,_ in res_all))
    from collections import Counter
    out['counts']={str(k):v for k,v in Counter(round(f,2) for f,_ in res_all).items()}
    out['best_rows']=evaluate(*best[1],True)[1]
    out['best_cons']=list(cons(best[1]))
    json.dump(out,open('results.json','w'),indent=1,default=float)
    print('tau',tau); print('sample total',tot); print('wave w2',w2wave,out['wave']['total'])
    print('sweep min/max',min(out['sweep']),max(out['sweep']))
    print('best',best); print('succ',len(res_all),'distinct',out['distinct'])
    for r in rows: print({k:(round(v,3) if isinstance(v,float) else v) for k,v in r.items()})

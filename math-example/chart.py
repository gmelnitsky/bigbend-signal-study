import numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from model import evaluate, tau
plt.rcParams.update({'font.family':'serif','font.serif':['CMU Serif','Latin Modern Roman','Palatino','Times'],'mathtext.fontset':'cm','font.size':10})
C,g1,g2=80.0,44.0,44.0
ws=np.linspace(0,1,401); f=[evaluate(C,g1,g2,w) for w in ws]
fig,ax=plt.subplots(figsize=(6.2,2.7))
ax.plot(ws,f,color='#1f3b73',lw=1.6)
wave=(tau/C)%1; ax.axvline(wave,color='#2a6f3a',ls='--',lw=1); ax.text(wave+0.01,max(f)-0.15,'eastbound\ngreen wave',color='#2a6f3a',fontsize=8,va='top')
i=int(np.argmin(f)); ax.plot(ws[i],f[i],'o',color='#a33',ms=4); ax.annotate('lowest point',(ws[i],f[i]),(ws[i]+0.06,f[i]+0.02),fontsize=8,color='#a33')
ax.set_xlabel(r'offset of light 2, $\omega_2$ (fraction of the cycle)'); ax.set_ylabel('total delay\n(veh-h per h)')
ax.set_xlim(0,1); ax.grid(alpha=.25)
fig.tight_layout(); fig.savefig('sweep.png',dpi=220)
print('min at',ws[i],f[i],'max',max(f),'wave',wave,evaluate(C,g1,g2,wave))

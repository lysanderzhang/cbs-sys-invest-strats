import sys, numpy as np, pandas as pd, openpyxl
from datetime import datetime
from sklearn.metrics import roc_auc_score
from sklearn.tree import DecisionTreeClassifier, export_text
CUT=datetime(2019,1,1)
wb=openpyxl.load_workbook(sys.argv[1],read_only=True,data_only=True)
def rd(ws,cols):
    it=ws.iter_rows(values_only=True); h=list(next(it)); ix=[h.index(c) for c in cols]; out=[]
    for r in it:
        if r[0] is None: continue
        if r[0]>=CUT: break
        out.append([r[0]]+[r[i] for i in ix])
    return pd.DataFrame(out,columns=['Date']+cols).set_index('Date')
d=rd(wb['project.data'],['SPY','VIX','VVIX','f30','f60','f30w_ret','F1','F1x','F2'])
s=rd(wb['project.sampleStrategy'],['SPY_ret','SPY_alloc','f30_alloc'])
num=lambda v: float(v) if isinstance(v,(int,float)) else np.nan
df=pd.concat([d,s],axis=1)
for c in ['SPY','VIX','VVIX','f30','f60','f30w_ret','F1','F2','SPY_ret','SPY_alloc','f30_alloc']: df[c]=df[c].map(num)
df['slope']=df.f60/df.f30-1; df['basis']=df.f30-df.VIX
df['trend200']=df.SPY/df.SPY.rolling(200).mean()-1; df['mom63']=df.SPY/df.SPY.shift(63)-1
df['dte']=(pd.to_datetime(df.F1x)-df.index).dt.days
df['rv21']=df.SPY_ret.rolling(21).std()*np.sqrt(252)
df['absf30_0']=df.f30w_ret.abs(); df['dVIX']=df.VIX.diff(); df['dslope']=df.slope.diff()
df['F2F1']=df.F2/df.F1-1
pos=np.arange(len(df)); n=len(df)
df=df[(df.index>=df.index[df.SPY_alloc.notna()].min())]
df=df.iloc[:len(df)-10]
df['held']=df.SPY_alloc.notna().astype(int)
h=df[df.held==1]
print('sign SPY_alloc vs sign slope agree:', (np.sign(h.SPY_alloc)==-np.sign(h.slope)).mean(), ' vs sign basis:', (np.sign(h.SPY_alloc)==-np.sign(h.basis)).mean(), 'vs F2/F1:', (np.sign(h.SPY_alloc)==-np.sign(h.F2F1)).mean())
mis=h[np.sign(h.SPY_alloc)!=-np.sign(h.basis)]; print('basis mismatches', len(mis)); print(mis[['SPY_alloc','f30_alloc','slope','basis']].head(10))
print('spearman f30_alloc vs basis', h[['f30_alloc','basis','slope','VIX']].corr('spearman').round(3))
r=h.f30_alloc/h.SPY_alloc; print('ratio==2/9 share', (abs(r-2/9)<1e-6).mean())
print(pd.concat([r.rename('ratio'),h.trend200,h.VIX,h.basis],axis=1).corr('spearman').round(3).iloc[0])
print('f30_alloc*VIX/basis stats'); x=h.f30_alloc/h.basis; print(x.describe().round(4))
print('held AUCs single ex-ante-ish features (all rows):')
for c in ['slope','basis','VIX','VVIX','trend200','mom63','dte','rv21','absf30_0','dVIX','dslope','F2F1']:
    g=df[df[c].notna()]; a=roc_auc_score(g.held,g[c]); a2=roc_auc_score(g.held,g[c].abs()); print(f'  {c:10s} AUC {a:.3f}  |x| AUC {a2:.3f}')
print('blank share by dte bucket'); print((1-df.groupby(pd.cut(df.dte,[-1,3,7,14,21,28,40])).held.mean()).round(3))
g=df[df.index<=datetime(2016,12,31)]
X=g[['slope','basis','VIX','VVIX','trend200','mom63']]
t=DecisionTreeClassifier(max_depth=3,min_samples_leaf=50,random_state=0).fit(X,g.held)
print(export_text(t,feature_names=list(X.columns)))
print('---- supplementary: blank vs relative basis')
df['rb']=(df.basis/df.VIX).abs(); df['rb_f30']=(df.basis/df.f30).abs()
for c in ['rb','rb_f30']:
    print(c,'AUC held', round(roc_auc_score(df.held,df[c]),4))
    for w,g in [('design',df[df.index<=datetime(2016,12,31)]),('validation',df[df.index>datetime(2016,12,31)])]:
        print('  ',w,'AUC',round(roc_auc_score(g.held,g[c]),4))
print((1-df.groupby(pd.qcut(df.rb,10)).held.mean()).round(3))
# past-return context for blank: held rate vs prior-day basis
df['rb_lag']=df.rb.shift(1)
print('AUC held vs rb lag1', round(roc_auc_score(df.held[1:],df.rb_lag[1:]),4))
h=df[df.held==1]
print('rank corr |f30_alloc| vs rb', h.f30_alloc.abs().corr(h.rb,method='spearman').round(3), ' |SPY_alloc| vs rb', h.SPY_alloc.abs().corr(h.rb,method='spearman').round(3))

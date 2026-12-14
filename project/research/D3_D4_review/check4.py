"""Run from project/ with course Python. Read D2 only for estimates. Compare to D4."""
from pathlib import Path
import numpy as np
import pandas as pd

base = Path("results/D2")
out = Path("results/D4_retro")
d = pd.read_csv(base/"daily_long_heldout.csv").query("portfolio=='P2' and data=='recon' and variant=='base'").reset_index(drop=True)
p = pd.read_csv(base/"daily_paired_heldout.csv")
assert len(d)==1363 and d.date.equals(p.date) and d.date.is_unique and d.date.is_monotonic_increasing
assert list(d.decision_date)==["2018-12-31",*d.date[:-1]]
cols=["w_f30","w_f90","w_spy"]
assert np.array_equal(d[cols+["ret"]],p["P2_base_"+pd.Index(cols+["ret"])])
r=p[["f30w_ret_recon","f90w_ret_recon","spy_ret"]].to_numpy()
w=d[cols].to_numpy()
a=w*r
e=5e-11
res=np.abs(a.sum(1)-d.ret.to_numpy())
bound=e*(1+np.abs(w).sum(1)+np.abs(r).sum(1))+3*e**2+1e-15
assert np.all(res<=bound)
m=res.argmax()
print("worst",d.date[m],res[m],bound[m],max(res/bound),min(bound),max(bound),sum(res>1e-12))
y=pd.to_datetime(d.date).dt.year.to_numpy()
ref=d.decision_action.eq("refresh").to_numpy()
cap=w[:,0]==-.25
assert np.all((w[:,0]<0)&(w[:,0]>=-.25)&(np.abs(w).sum(1)<2))
assert np.array_equal((np.diff(w,axis=0)!=0).any(1),ref[1:])
print("cap",cap.sum(),ref.sum(),sum(ref&cap),"max gross",np.abs(w).sum(1).max(),d.decision_action.value_counts())
print("daily archived targets",sum(d.target_f30_at_decision==-.25))
assert np.array_equal(w[ref,0],d.target_f30_at_decision[ref])
def ratios(x):
    mu=x.mean()*252
    sd=x.std(ddof=1)*np.sqrt(252)
    return [mu,sd,mu/sd,np.prod(1+x)-1,x.sum()]
sub=pd.read_csv(out/"subperiod_metrics.csv").set_index("window")
attr=pd.read_csv(out/"leg_attribution_subperiods.csv").set_index("window")
annual=pd.read_csv(base/"leg_attribution_annual.csv").query("portfolio=='P2' and variant=='base'").set_index("year")
masks={"full_heldout":y>0,"ex_2020":y!=2020,"only_2020":y==2020,"2019_2021":y<=2021,"2019_2021_ex_2020":(y==2019)|(y==2021),"2022-01_2024-05":y>=2022}
for k,b in {**masks,**{str(i):y==i for i in sorted(set(y))}}.items():
    x=d.ret.to_numpy()[b]
    v=ratios(x)
    legs=a[b].mean(0)*252
    print(k,len(x),*np.round(v+list(legs),9),sum(cap[b]),sum(ref[b]),sum(cap[b]&ref[b]))
    if k in masks:
        s=sub.loc[k]
        assert (s.start,s.end,s.n_days)==(d.date[b].iloc[0],d.date[b].iloc[-1],len(x))
        np.testing.assert_allclose(v+[min(x),max(x),cap[b].mean()],s.iloc[3:11].astype(float),rtol=0,atol=1e-13)
        np.testing.assert_allclose(legs,attr.loc[k,["contrib_f30_ann","contrib_f90_ann","contrib_spy_ann"]].astype(float),rtol=0,atol=1e-13)
    else:
        dif=abs(a[b].sum(0)-annual.loc[k,["contrib_f30","contrib_f90","contrib_spy"]].to_numpy(float))
        assert np.all(dif<=e+(e*(abs(w[b])+abs(r[b]))+e**2).sum(0)+1e-14)
        print("annual delta",max(dif))
for row in pd.read_csv(out/"concentration.csv").itertuples():
    x=d.ret[masks[row.window]].sort_values(ascending=False)
    n=row.top_n_days
    u=ratios(x.iloc[n:].values)
    np.testing.assert_allclose([x.iloc[:n].sum()/x.sum(),u[0],u[2],u[3]],[row.share_of_sum_daily_ret,row.ann_return_excl_top_n_arith,row.sharpe_excl_top_n_days_removed,row.compounded_return_excl_top_n],rtol=0,atol=1e-13)
print("2020 sum share",d.ret[y==2020].sum()/d.ret.sum())
# No trading. Estimate unit risk at known decisions, then assess raw target inequalities.
def slope(z,x):
    return np.polyfit(x,z,1)[0]
def risk(j,unit):
    return np.std(r[j-63:j]@unit,ddof=1)*np.sqrt(252)
def unitfit(j):
    f,b,s=r[j-126:j].T
    h=slope(f,b)
    return np.array([-1,h,-slope(h*b-f,s)])
J=np.arange(126,len(d))
U=np.array([unitfit(j) for j in J])
K=np.array([.1/risk(j,u) for j,u in zip(J,U)])
tgt=np.minimum.reduce([K,np.full(len(K),.25),2/abs(U).sum(1)])
print("daily full history",d.decision_date[126],d.decision_date.iloc[-1],len(K),sum(K>.25),min(abs(K-.25)),max(abs(tgt+d.target_f30_at_decision.to_numpy()[126:])))
assert max(abs(tgt+d.target_f30_at_decision.to_numpy()[126:]))<1e-8
print("refresh full history",sum(ref[J]),max(abs(U[ref[J]]*tgt[ref[J],None]-w[J][ref[J]]).flatten()))
I=np.flatnonzero(ref & (np.arange(len(d))>=63))
Z=w[I]/(-w[I,:1])
S=np.array([risk(j,u) for j,u in zip(I,Z)])
k=.1/S
g=abs(Z).sum(1)
print("refresh measured",len(I),d.decision_date[I[0]],sum(k>.25),sum(k*g>2),max(.25*g),max(abs(np.minimum(k,.25)+w[I,0])))
print("k, sigma, exante",np.quantile([k,S,-w[I,0]*S],[.1,.5,.9],axis=1))
rv=d.ret.rolling(63).std()*np.sqrt(252)
print("realized",rv.median(),sum(rv>.1),rv.count())
print("example",d.decision_date[I[-1]],Z[-1],k[-1],S[-1],w[I[-1]])
import hashlib
files=pd.read_csv(out/"inputs_sha256.csv")
assert len(files)==4
for f in files.itertuples():
    assert Path(f.input).parent==base and hashlib.sha256(Path(f.input).read_bytes()).hexdigest()==f.sha256
m=pd.read_csv(base/"metrics.csv").query("series=='P2 base'").iloc[0]
np.testing.assert_allclose(ratios(d.ret.values)[:3],[m.ann_return_arith,m.ann_vol,m.sharpe_rf0],rtol=0,atol=5e-9)
f=pd.read_csv(out/"refresh_level_derived.csv")
assert list(f.decision_date)==list(d.decision_date[ref])
assert list(f.sigma_derived.notna())==list(np.flatnonzero(ref)>=63)
F=f.dropna(subset=["sigma_derived"])
np.testing.assert_allclose(F[["sigma_derived","k_unconstrained","gross_unit","uncon_gross","exante_vol_at_refresh"]],np.column_stack([S,k,g,k*g,-w[I,0]*S]),rtol=0,atol=1e-13)
assert max(abs(U[ref[J]]*tgt[ref[J],None]-w[J][ref[J]]).flatten())<1e-8
assert (len(I),sum(k>.25),sum(k*g>2),sum(ref),sum(ref&cap),sum(cap),sum(K>.25))==(208,197,59,218,207,1295,1171)
c=pd.read_csv(out/"cap_binding.csv").iloc[0]
np.testing.assert_allclose(c.iloc[1:14].to_numpy(float),[len(d),len(d),cap.mean(),cap.mean(),0,min(-w[:,0]),ref.sum(),len(I),(k>.25).mean(),(k*g>2).mean(),0,cap[ref].mean(),0],rtol=0,atol=1e-13)
v=pd.read_csv(out/"vol_target_vs_realized.csv").query("section=='refresh_decisions'")
for i,x in enumerate([S,k,k/.25,k*g,-w[ref,0],-w[I,0]*S]):
    q=v.iloc[3*i:3*i+3]
    assert (q.n==len(x)).all()
    np.testing.assert_allclose(q.value,np.quantile(x,[.1,.5,.9]),rtol=0,atol=1e-13)
assert pd.read_csv(out/"checks.csv")["pass"].all()
print("PASS D4")

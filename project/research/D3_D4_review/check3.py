"""Run from project/. Independent P2 reconstruction on the design and validation prefix."""
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import openpyxl

path=Path("project.data.xlsx")
assert hashlib.sha256(path.read_bytes()).hexdigest()=="0dab75317bd5e8554a492f3171dd35bb98f1a6cf2c3cc428d7c2345a099f109e"
book=openpyxl.load_workbook(path,read_only=True,data_only=True)
rows=book["project.data"].iter_rows(max_row=3022,values_only=True)
d=pd.DataFrame(rows,columns=next(rows))
book.close()
dates=pd.DatetimeIndex(d.Date)
assert len(d)==3021 and dates.is_monotonic_increasing and dates.is_unique and dates[-1]==pd.Timestamp("2018-12-31")
n=len(d)
t=np.arange(n)
expiry=np.array([dates.searchsorted(x,side="right")-j-1 if x<=dates[-1] else len(pd.bdate_range(dates[j]+pd.Timedelta(days=1),x)) for j,x in enumerate(d.F1x)])
print("minimum beyond cutoff",expiry[d.F1x>dates[-1]].min())
def prices(i):
    return {d.at[i,f"F{k}x"]:float(d.at[i,f"F{k}"]) for k in range(1,10) if pd.notna(pd.to_numeric(d.at[i,f"F{k}"],errors="coerce"))}
def leg(tenor):
    x=pd.to_numeric(d[f"f{tenor}w_ret"],errors="coerce").fillna(0).to_numpy(copy=True)
    print(tenor,"flagged",sum(x==0))
    for j in np.flatnonzero(x==0):
        if j==0: continue
        i=j-1
        p,q=prices(i),prices(j)
        if expiry[i]<=2: p.pop(d.F1x[i],None)
        day=dates[i]+pd.Timedelta(days=tenor)
        if min(p)>day: continue
        l=max(dt for dt in p if dt<=day)
        h=min(dt for dt in p if dt>=day)
        if l not in q or h not in q or (p[l]==q[l] and p[h]==q[h]): continue
        b=(day-l)/(h-l) if h!=l else 0
        x[j]=((1-b)*q[l]+b*q[h])/((1-b)*p[l]+b*p[h])-1
        print("reconstructed",dates[j],x[j])
    return x
R=np.column_stack([leg(30),leg(90),d.SPY.pct_change(fill_method=None).fillna(0)])
assert np.isfinite(R).all()
week=dates.to_period("W")
we=np.flatnonzero(week[1:]!=week[:-1])
schedules={"weekly":we,"daily":t,"biweekly":we[we>126][::2]}
root=Path("results/D3_sensitivity")
daily=pd.read_csv(root/"daily_returns_variants.csv")
summary=pd.read_csv(root/"sensitivity_table.csv",dtype={"value":str})
assert len(daily)==11*(2265+503) and len(summary)==22
frozen=Path("results/D1b")
metrics=pd.read_csv(frozen/"metrics.csv")
def slope(y,x):
    z=x-x.mean()
    return z@(y-y.mean())/(z@z)
def stats(r,c):
    mu=252*r.mean()
    sd=np.sqrt(252)*r.std(ddof=1)
    nav=np.cumprod(np.r_[1,1+r])
    return [mu,sd,mu/sd,min(nav/np.maximum.accumulate(nav)-1),252*c.mean()]
names=["baseline"]+[k+"="+str(v) for k,values in dict(beta_h_window=[63,252],sigma_window=[21,126],cap_f30=[.15,.35],vol_target=[.08,.12],refresh=["daily","biweekly"]).items() for v in values]
print("variant sample return% vol% sharpe mdd% turnover daycap% cap/refresh skip minK maxDailyError")
for name in names:
    change=dict([name.split("=")]) if "=" in name else {}
    L=int(change.get("beta_h_window",126))
    V=int(change.get("sigma_window",63))
    cap=float(change.get("cap_f30",.25))
    target=float(change.get("vol_target",.10))
    start=max(126,L)
    slots=np.isin(t,schedules[change.get("refresh","weekly")])&(t>start)
    skip=slots & (expiry>=1)&(expiry<=3)
    refresh=slots&~skip
    H=np.zeros_like(R)
    k=np.zeros(n)
    for j in range(start+1,n):
        i=j-1
        if i!=start and not refresh[i]:
            H[j]=H[i]
            continue
        f,b,s=R[j-L:j].T
        h=slope(f,b)
        beta=slope(h*b-f,s)
        u=np.array([-1,h,-beta])
        k[i]=target/((R[j-V:j]@u).std(ddof=1)*np.sqrt(252))
        assert cap*abs(u).sum()<2
        H[j]=min(k[i],cap)*u
    pnl=(R*H).sum(1)
    drift=H[:-1]*(1+R[:-1])/(1+pnl[:-1,None])
    turn=np.r_[0,abs(H[1:]-drift).sum(1)]
    series=np.column_stack([pnl,H,turn])
    cols=["ret","w_f30","w_f90","w_spy","turnover_proxy_drift_adj"]
    for label,mask in [("design",dates.year<=2016),("validation",dates.year>=2017)]:
        if name=="baseline":
            z=pd.read_csv(frozen/f"daily_returns_weights_{label}.csv").query("portfolio=='P2' and data=='recon' and variant=='base'")
            a=np.flatnonzero(mask&(t>=127))
            assert list(z.date)==list(dates[a].strftime("%Y-%m-%d"))
            assert list(z.decision_action)==list(np.select([a==127,refresh[a-1],skip[a-1]],["entry","refresh","skip_expiry_hold"],"hold"))
            print("D1b",label,len(a),abs(series[a]-z[cols].to_numpy()).max())
            np.testing.assert_allclose(series[a],z[cols],rtol=0,atol=5.001e-11)
            m=metrics.query("series=='P2 base' and window==@label").iloc[0]
            np.testing.assert_allclose(stats(pnl[a],turn[a]),m[["ann_return_arith","ann_vol","sharpe_rf0","max_drawdown","turnover_proxy_drift_adj_annual"]].to_numpy(float),rtol=0,atol=5e-9)
        ix=np.flatnonzero(mask&(t>=253))
        z=daily.query("window==@label and variant==@name")
        assert list(z.date)==list(dates[ix].strftime("%Y-%m-%d"))
        err=abs(z[cols[:4]].to_numpy()-series[ix,:4]).max()
        assert err<5.1e-13
        dec=ix-1
        sel=dec[refresh[dec]]
        hits=sum(k[sel]>cap)
        share=np.mean(abs(H[ix,0]+cap)<=1e-12)
        vals=stats(pnl[ix],turn[ix])+[share,hits/len(sel),0,len(sel)]
        param,value=name.split("=") if change else ("baseline","base")
        row=summary.query("parameter==@param and value==@value and window==@label").iloc[0]
        assert (row.n_days,row.start,row.end)==(len(ix),z.date.iloc[0],z.date.iloc[-1])
        np.testing.assert_allclose(vals,row.iloc[7:].to_numpy(float),rtol=5.01e-10,atol=1e-14)
        print(name,label,*[f"{v*scale:.4f}" for v,scale in zip(vals,[100,100,1,100,1,100])],f"{hits}/{len(sel)}",sum(skip[dec]),round(min(k[sel]),5),f"{err:.2e}")

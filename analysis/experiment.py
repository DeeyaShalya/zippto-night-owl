"""Economics, experiment readout (user-level, 95% CI), habit test, forecast. Run after run.py from repo root."""
import duckdb, numpy as np, pandas as pd
from scipy import stats
f=pd.read_parquet('data/fact.parquet'); sn=pd.read_parquet('data/store_night.parquet')
a=pd.read_parquet('data/assignment.parquet'); c=pd.read_csv('raw/customers.csv')
f['band']=pd.cut(f.hr,[-1,0,1,2,3,5,11,17,21,23],labels=['00','01','02','03','04-05','06-11','12-17','18-21','22-23'])
f['vm']=f.net_rev-f.rider-f['pack']
post=f[f.post]
def p(t,x): print('\n=== '+t+' ===\n'+x.to_string())
g=post.groupby('band',observed=True)
p('hour band',g.agg(orders=('cm','size'),aov=('gmv','mean'),net_rev=('net_rev','mean'),rider=('rider','mean'),vm=('vm','mean'),store=('store_cost','mean'),cm=('cm','mean')).round(2))
p('band x city cm',post.pivot_table('cm','band','city',observed=True).round(1))
n=post[post.period=='night']
p('night buildup',n[['gmv','discount','delivery_fee','net_rev','rider','pack','vm','refund']].mean().round(2))
tot=n.vm.sum()-sn.cost.sum()
print('night total INR',tot.round(), 'vm total',n.vm.sum().round(),'store',sn.cost.sum(),'refund',n.refund.sum().round(),'with full refunds /order',round((tot-n.refund.sum())/len(n),2),'breakeven orders/store-night',round(2300/n.vm.mean(),1),'actual',round(len(n)/len(sn),1))
w=n.groupby('week').agg(orders=('vm','size'),vm=('vm','sum')); w['cm_per_order']=(w.vm-16*7*2300)/w.orders; p('weekly night',w.round(1))
s=sn.groupby(['city','store_id']).orders.mean().reset_index()
sm=n.groupby('store_id').vm.sum()/56-2300; p('store nightly profit',s.assign(profit=s.store_id.map(sm)).round(1))
p('fee scenario night by group',n.groupby('grp')[['gmv','net_rev','vm','delivery_fee']].mean().round(2))

# ---------- experiment ----------
u=a.merge(c,on='customer_id').set_index('customer_id'); u=u[u.index!='C_TEST_QA']
pre=f[~f.post].groupby('customer_id')
u['pre_orders']=pre.size(); u['pre_gmv']=pre.gmv.sum()
u=u.fillna({'pre_orders':0,'pre_gmv':0})
pn=post[post.period=='night'].groupby('customer_id'); pdy=post[post.period=='day'].groupby('customer_id')
u['night_orders']=pn.size(); u['day_orders']=pdy.size()
u['night_vm']=pn.vm.sum(); u['total_vm']=post.groupby('customer_id').vm.sum(); u['night_gmv']=pn.gmv.sum()
u=u.fillna(0); u['converted']=(u.night_orders>0).astype(float)
T=u.experiment_group=='free_delivery'
cnt=u.experiment_group.value_counts(); print('\nSRM p',stats.chisquare(cnt.values).pvalue, cnt.to_dict())
print('city balance p',stats.chi2_contingency(pd.crosstab(u.city,u.experiment_group)).pvalue)
u['signup_days']=(pd.to_datetime(u.signup_date)-pd.Timestamp('2026-01-01')).dt.days
print('late signups',(pd.to_datetime(u.signup_date)>='2026-09-28').sum())
def diff(col,d=u):
    t,k=d[d.experiment_group=='free_delivery'][col],d[d.experiment_group=='control'][col]
    e=t.mean()-k.mean(); se=np.sqrt(t.var()/len(t)+k.var()/len(k))
    return dict(metric=col,control=k.mean(),free=t.mean(),diff=e,lo=e-1.96*se,hi=e+1.96*se,lift_pct=100*e/k.mean(),p=2*stats.norm.sf(abs(e/se)))
p('balance',pd.DataFrame([diff(x) for x in ['pre_orders','pre_gmv','signup_days']]).round(4))
def ratio(num,den):  # per-order metric, delta method, clustered by user
    r={}
    for name,d in [('control',u[~T]),('free',u[T])]:
        R=d[num].sum()/d[den].sum(); z=d[num]-R*d[den]; r[name]=(R,z.var()/len(d)/d[den].mean()**2)
    e=r['free'][0]-r['control'][0]; se=np.sqrt(r['free'][1]+r['control'][1])
    return dict(metric=num+'/'+den,control=r['control'][0],free=r['free'][0],diff=e,lo=e-1.96*se,hi=e+1.96*se,lift_pct=100*e/r['control'][0],p=2*stats.norm.sf(abs(e/se)))
res=pd.DataFrame([diff(x) for x in ['converted','night_orders','day_orders','night_vm','total_vm']]+[ratio('night_gmv','night_orders'),ratio('night_vm','night_orders')])
p('effects',res.round(4)); res.to_csv('data/experiment_effects.csv',index=False)
# CUPED on night orders
th=np.cov(u.night_orders,u.pre_orders)[0,1]/u.pre_orders.var(); u['night_cuped']=u.night_orders-th*(u.pre_orders-u.pre_orders.mean())
p('cuped',pd.DataFrame([diff('night_cuped')]).round(4))
wk=[]
for i,(k,d) in enumerate(post[post.period=='night'].groupby('week'),1):
    u['x']=d.groupby('customer_id').size().reindex(u.index).fillna(0); wk.append(dict(week=i,**diff('x')))
wk=pd.DataFrame(wk); p('weekly lift',wk[['week','control','free','lift_pct','diff','lo','hi','p']].round(4)); wk.to_csv('data/experiment_weekly.csv',index=False)
sl=stats.linregress(wk.week,wk.lift_pct); print('lift trend pts/week',sl.slope,'p',sl.pvalue)
p('by city',pd.DataFrame([dict(city=k,**diff('night_orders',d)) for k,d in u.groupby('city')]).round(4))

# ---------- habit: do night adopters order more by day? ----------
u['pre_w']=f[(~f.post)&(f.period=='day')].groupby('customer_id').size().reindex(u.index).fillna(0)/8
u['post_w']=u.day_orders/8; u['chg']=u.post_w-u.pre_w
p('day orders/week (association, self-selected)',u.groupby('converted')[['pre_w','post_w','chg']].mean().round(4))

# ---------- 4-week night demand forecast: day-of-week mean of last 4 weeks ----------
d=post[post.period=='night'].groupby(post.ts_ist.dt.normalize()).size()
def fc(hist,h): m=hist.tail(28).groupby(hist.tail(28).index.dayofweek).mean(); i=pd.date_range(hist.index[-1]+pd.Timedelta('1D'),periods=h); return pd.Series([m[x.dayofweek] for x in i],index=i)
bt=fc(d[:-14],14); mape=(abs(bt-d[-14:])/d[-14:]).mean()*100
out=fc(d,28); sd=(bt-d[-14:]).std()
o=pd.DataFrame({'date':out.index,'forecast':out.values.round(),'lo':(out.values-1.96*sd).round(),'hi':(out.values+1.96*sd).round()}); o.to_csv('data/forecast.csv',index=False)
print('\nbacktest MAPE',mape,'sd',sd); p('forecast weekly',o.groupby(np.arange(28)//7).forecast.sum()); p('actual weekly',d.resample('7D').sum())

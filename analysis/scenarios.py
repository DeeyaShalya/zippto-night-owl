"""Weekly night P&L at the last-4-week run rate, plus an independent pandas cross-check of headline numbers."""
import pandas as pd, numpy as np
f=pd.read_parquet('data/fact.parquet'); a=pd.read_parquet('data/assignment.parquet')
n=f[f.post&(f.period=='night')]; last=n[n.ts_ist>='2026-10-26']
vm=lambda d:d.net_rev-d.rider-d['pack']
paid=vm(n[n.grp=='control']).mean(); r=[]
for city,d in last.groupby('city'):
    orders=len(d)/4; fixed=4*7*2300
    # demand at Rs25 = control group's per-user rate applied to all users
    share=a[a.experiment_group=='control'].shape[0]/len(a)
    paid_orders=(d.grp=='control').sum()/4/share
    r.append(dict(city=city,orders_wk=orders,now=vm(d).sum()/4-fixed,all_pay_25=paid_orders*paid-fixed,breakeven_orders_per_store_night=2300/paid,paid_orders_per_store_night=paid_orders/28))
r=pd.DataFrame(r); print(r.round(1).to_string(index=False)); print(r[['now','all_pay_25']].sum().round(), 'BLR+MUM paid', r[r.city.isin(['Bengaluru','Mumbai'])].all_pay_25.sum())
r.to_csv('data/scenarios.csv',index=False)

# independent cross-check without the SQL pipeline
o=pd.read_csv('raw/orders.csv',low_memory=False)
o['t']=pd.to_datetime(o.created_at.str[:19].str.replace('T',' '))+pd.to_timedelta(np.where(o.source_system=='legacy_pos',330,0),'m')
o=o.drop_duplicates(['order_id','status']); o=o[(~o.is_test)&(o.status=='DELIVERED')]
p=o[o.t>='2026-09-28']; x=p[p.t.dt.hour<4]
cm=(.22*(x.gmv-x.discount)+x.delivery_fee-58-7).sum()-16*56*2300
print('check Q1',len(o),'Q3',round(100*len(x)/len(p),2),'Q6 night',round(cm/len(x),2))
g=x.merge(a,on='customer_id').experiment_group.value_counts()/a.experiment_group.value_counts(); print(g, g.free_delivery/g.control-1)

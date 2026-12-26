"""Extra experiment checks, then all 12 answers rebuilt in pandas and asserted against the SQL."""
import duckdb, json, numpy as np, pandas as pd
from scipy import stats

# ---- SQL answers
con = duckdb.connect(); con.execute(open('sql/01_clean.sql', encoding='utf-8').read())
blocks = [b for b in open('sql/02_questions.sql', encoding='utf-8').read().split('-- Q') if b.strip()]
q = [con.execute('-- Q' + b).df() for b in blocks]

# ---- independent pandas rebuild
o = pd.read_csv('raw/orders.csv', low_memory=False)
utc = o.source_system == 'legacy_pos'
o['t'] = pd.to_datetime(o.created_at.str[:19].str.replace('T', ' ')) + pd.to_timedelta(np.where(utc, 330, 0), 'm')
raw_n = len(o); o = o.drop_duplicates('order_id')
valid = o[~o.is_test]; d = valid[valid.status == 'DELIVERED'].copy(); r = valid[valid.status == 'REFUNDED']
d['refund'] = d.order_id.map(pd.Series(-r.gmv.values, index=r.order_id.str[:-2])).fillna(0)
canon = {'bombay':'Mumbai','mumbai':'Mumbai','blr':'Bengaluru','bangalore':'Bengaluru','bengaluru':'Bengaluru',
         'gurgaon':'Gurugram','gurugram':'Gurugram','hyd':'Hyderabad','hyderabad':'Hyderabad'}
d['city'] = d.city.str.strip().str.lower().map(canon)
p = d[d.t >= '2026-09-28'].copy(); p['night'] = p.t.dt.hour < 4
rider = dict(pd.read_csv('raw/cost_rider_by_hour.csv').values)
p['v'] = .22*(p.gmv-p.discount) + p.delivery_fee - 7 - p.t.dt.hour.map(rider)
n, day = p[p.night], p[~p.night]
s = pd.read_csv('raw/stores.csv'); nights = p.t.dt.normalize().nunique()
stores = s[s.night_enabled].groupby('city').size()
cost = stores * nights * 2300
city_cm = (n.groupby('city').v.sum() - cost) / n.groupby('city').size()
a = pd.read_csv('raw/experiment_assignment.csv')
per_user = n.merge(a, on='customer_id').experiment_group.value_counts() / a.experiment_group.value_counts()
net = (p.gmv - p.refund).groupby(p.city).sum()

def same(name, x, y, tol=0.011):
    assert np.allclose(np.asarray(x, float), np.asarray(y, float), atol=tol, rtol=0), f'{name} mismatch: {x} vs {y}'
    print('OK', name)
same('Q1', len(d), q[0].iloc[0, 0])
same('Q2', net.sort_values(ascending=False), q[1].net_gmv)
same('Q3', 100*p.night.mean(), q[2].iloc[0, 0])
same('Q4', [day.gmv.mean(), n.gmv.mean()], q[3].aov)
on = lambda x: 100*(x.delivered_minutes <= x.promised_minutes).mean()
same('Q5', [on(day), on(n)], q[4].on_time_pct)
same('Q6', [day.v.mean(), (n.v.sum()-cost.sum())/len(n)], q[5].cm_per_order)
same('Q7', city_cm.sort_values(), q[6].night_cm_per_order)
same('Q8', 100*(n.customer_id.value_counts() >= 2).mean(), q[7].night_repeat_pct.iloc[0])
same('Q9', [100*x.refund.sum()/x.gmv.sum() for x in (day, n)], q[8].refund_rate_pct, 0.001)
same('Q10', raw_n-len(o), q[9].iloc[0, 0])
same('Q11', utc.sum(), q[10].iloc[0, 0])
same('Q12', [per_user['control'], per_user['free_delivery']], q[11].per_user, 1e-9)

# ---- experiment: pre-launch activity balance and post-stratified night frequency
u = a.merge(pd.read_csv('raw/customers.csv')[['customer_id','signup_date']], on='customer_id')
u['pre'] = u.customer_id.map(d[d.t < '2026-09-28'].customer_id.value_counts()).fillna(0)
u['night'] = u.customer_id.map(n.customer_id.value_counts()).fillna(0)
T = u.experiment_group == 'free_delivery'
active = u.pre > 0
p_active = stats.chi2_contingency(pd.crosstab(T, active))[1]
signup = pd.to_datetime(u.signup_date)
p_signup = stats.ttest_ind(signup[T].astype('int64'), signup[~T].astype('int64'), equal_var=False).pvalue
u['sm'], u['bucket'] = signup.dt.strftime('%Y-%m'), u.pre.clip(upper=8)
g = u.groupby(['sm','bucket','experiment_group']).night.agg(['mean','var','count']).unstack().dropna()
w = g['count'].sum(axis=1); w /= w.sum()
diff = (w*(g['mean'].free_delivery-g['mean'].control)).sum()
se = np.sqrt((w**2*(g['var']/g['count']).sum(axis=1)).sum())
out = dict(active_free=active[T].mean(), active_control=active[~T].mean(), p_active=p_active, p_signup=p_signup,
           strat_diff=diff, strat_lo=diff-1.96*se, strat_hi=diff+1.96*se,
           strat_lift=100*diff/(w*g['mean'].control).sum())
json.dump({k: float(v) for k, v in out.items()}, open('data/checks.json', 'w'), indent=1)
print(out)

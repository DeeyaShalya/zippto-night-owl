import pandas as pd, streamlit as st
st.set_page_config(page_title="Zippto Night Owl", layout="wide")
@st.cache_data
def load():
    f = pd.read_parquet("data/fact.parquet")
    f["band"] = pd.cut(f.hr, [-1,0,1,2,3,5,11,17,21,23], labels=["00","01","02","03","04-05","06-11","12-17","18-21","22-23"]).astype(str)
    f["week"] = pd.to_datetime(f.week).dt.strftime("%Y-%m-%d")
    return f
f = load()
st.title("Zippto Night Owl")
night = f[f.post & (f.period == "night")]
st.error(f"**Verdict since launch: each night order loses ₹{-night.cm.mean():,.2f}.** End free night delivery, close Gurugram and Hyderabad nights, trial Bengaluru and Mumbai at ₹25.")
st.caption("Cleaned delivered orders, IST. Margin includes the night store cost, spread over each store-night’s orders.")
for col, label in [("city","City"),("band","Hour band (hour)"),("week","Week (Monday)"),("grp","Experiment group")]:
    sel = st.sidebar.multiselect(label, sorted(f[col].unique()))
    if sel: f = f[f[col].isin(sel)]
if st.sidebar.checkbox("Since launch only (28 Sep)", True): f = f[f.post]
if f.empty: st.warning("No orders match these filters."); st.stop()
rep = f.groupby("customer_id").size()
k = st.columns(6)
for c, (name, val) in zip(k, [("Orders", f"{len(f):,}"), ("GMV", f"₹{f.gmv.sum()/1e5:,.1f} L"), ("AOV", f"₹{f.gmv.mean():,.0f}"),
        ("Margin / order", f"₹{f.cm.mean():,.2f}"), ("Repeat rate", f"{(rep>=2).mean():.1%}"), ("On-time", f"{f.on_time.mean():.1%}")]):
    c.metric(name, val)
def table(by):
    g = f.groupby(by)
    t = g.agg(orders=("gmv","size"), gmv=("gmv","sum"), aov=("gmv","mean"), margin_per_order=("cm","mean"), on_time=("on_time","mean"))
    n = f.groupby([by, "customer_id"]).size()
    t["repeat_pct"] = (n >= 2).groupby(level=0).mean() * 100
    t["on_time"] *= 100
    return t.round(2)
over, drill, exp = st.tabs(["Trends", "Drill-down", "Experiment"])
with over:
    metric = st.selectbox("Metric", ["orders","gmv","aov","margin_per_order","repeat_pct","on_time"], index=3)
    split = st.radio("Split by", ["period","city","grp"], horizontal=True)
    cols = {str(v): d.pipe(lambda x: x.groupby("week").agg(orders=("gmv","size"), gmv=("gmv","sum"), aov=("gmv","mean"), margin_per_order=("cm","mean"), on_time=("on_time","mean")))
            for v, d in f.groupby(split)}
    for v, d in f.groupby(split):
        n = d.groupby(["week","customer_id"]).size()
        cols[str(v)]["repeat_pct"] = (n >= 2).groupby(level=0).mean() * 100
        cols[str(v)]["on_time"] *= 100
    st.line_chart(pd.DataFrame({v: t[metric] for v, t in cols.items()}))
    st.caption("Weekly repeat = share of that week’s customers with 2+ orders in the week.")
    st.dataframe(table("band"), width="stretch")
with drill:
    st.subheader("City → store → orders"); st.dataframe(table("city"), width="stretch")
    city = st.selectbox("City", sorted(f.city.unique()))
    c = f[f.city == city]; f = c
    st.dataframe(table("store_id"), width="stretch")
    store = st.selectbox("Store", sorted(c.store_id.unique()))
    st.dataframe(c[c.store_id == store].sort_values("ts_ist").tail(500)[["ts_ist","customer_id","period","grp","gmv","discount","delivery_fee","refund","store_cost","cm","on_time"]], hide_index=True)
with exp:
    st.caption("Whole experiment since launch (sidebar filters do not apply). 95% CIs, per assigned user.")
    st.dataframe(pd.read_csv("data/experiment_effects.csv"), hide_index=True)
    st.subheader("Night orders: lift of free delivery by week (%)")
    st.line_chart(pd.read_csv("data/experiment_weekly.csv").set_index("week")["lift_pct"])
    st.subheader("Weekly night profit at run rate (₹)")
    st.dataframe(pd.read_csv("data/scenarios.csv"), hide_index=True)
    st.subheader("4-week night demand forecast")
    st.line_chart(pd.read_csv("data/forecast.csv").set_index("date"))

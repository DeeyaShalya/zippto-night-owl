"""Builds report.pdf and cfo_memo.pdf from the data."""
import json, os, duckdb, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.fonts import addMapping
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import *

fonts = os.path.join(matplotlib.get_data_path(), 'fonts', 'ttf')  # Windows, Mac and Linux
for name, file in [('D', 'DejaVuSans'), ('DB', 'DejaVuSans-Bold'), ('M', 'DejaVuSansMono')]:
    pdfmetrics.registerFont(TTFont(name, os.path.join(fonts, file + '.ttf')))
addMapping('D', 0, 0, 'D'); addMapping('D', 1, 0, 'DB')
S = getSampleStyleSheet()
for st in S.byName.values():
    if hasattr(st, 'fontName'):
        st.fontName = 'DB' if st.name.startswith(('Heading', 'Title')) else 'D'
S['BodyText'].fontSize, S['BodyText'].leading = 9, 12.5
S['Code'].fontName, S['Code'].fontSize, S['Code'].leading, S['Code'].leftIndent = 'M', 6.6, 8, 0
P = lambda t, s='BodyText': Paragraph(t, S[s])
H = lambda t: P(t, 'Heading2')

def T(rows, widths=None):
    t = Table([[P(str(c)) for c in r] for r in rows], colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), .4, colors.lightgrey),
                           ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e8eef7')), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    return t

def build(file, story, margin=42):
    SimpleDocTemplate('report/' + file, pagesize=A4, leftMargin=margin, rightMargin=margin,
                      topMargin=margin, bottomMargin=margin).build(story)

def inr(x, d=2):
    return ('−' if x < 0 else '') + f'₹{abs(x):,.{d}f}'
pv = lambda p: '&lt;0.001' if p < .001 else f'{p:.3f}'

con = duckdb.connect()
con.execute(open('sql/01_clean.sql', encoding='utf-8').read())
sql = ['-- Q' + b.strip() for b in open('sql/02_questions.sql', encoding='utf-8').read().split('-- Q') if b.strip()]
q = [con.execute(x).df() for x in sql]
f = pd.read_parquet('data/fact.parquet'); post = f[f.post]
night, day = post[post.period == 'night'], post[post.period == 'day']
sn = pd.read_parquet('data/store_night.parquet')
wk, eff, sc, fc = (pd.read_csv(f'data/{n}.csv') for n in ['experiment_weekly', 'experiment_effects', 'scenarios', 'forecast'])
ck = json.load(open('data/checks.json'))
E = eff.set_index('metric')
pre_store = (night.net_rev - night.rider - night['pack']).mean()
cm_n, cm_d = pre_store - sn.cost.sum() / len(night), day.cm.mean()
need, have = 2300 / pre_store, len(night) / len(sn)
need_paid = sc.breakeven_orders_per_store_night.iloc[0]
year_now = sc.now.sum() * 52
year_plan = sc[sc.city.isin(['Bengaluru', 'Mumbai'])].all_pay_25.sum() * 52
lakh = lambda x: inr(x / 1e5, 1) + ' lakh'

city_rows = [['City', 'Orders per store-night at ₹25', 'Weekly night profit now', 'Weekly profit, all paying ₹25']] + [
    [r.city, f'{r.paid_orders_per_store_night:.1f}', inr(r.now, 0), inr(r.all_pay_25, 0)] for r in sc.itertuples()]
memo = [
    P('CFO memo: Zippto Night Owl', 'Title'),
    P('Night = 00:00–04:00 IST. Night delivery live since 28 September 2026; data to 22 November.'),
    H('Decision'),
    P('<b>Do not keep night delivery in its current form.</b> End free night delivery now. Close night operations in '
      'Gurugram and Hyderabad. Run Bengaluru and Mumbai for 8 more weeks at ₹25, and keep a city only if it averages '
      f'at least {need_paid:.0f} orders per store-night (break-even at ₹25).'),
    H('Evidence'),
    P(f'<b>1. Nights lose money.</b> Each night order contributes <b>{inr(cm_n)}</b> against {inr(cm_d)} by day. '
      f'At today’s mix of fees, a store-night needs {need:.0f} orders to cover its ₹2,300 and gets {have:.1f}.'),
    P(f'<b>2. The free-delivery bump fades.</b> Night orders per user rose {E.lift_pct["night_orders"]:.1f}% over 8 weeks, '
      f'but the weekly lift fell from {wk.lift_pct.iloc[0]:.1f}% to {round(wk.lift_pct.iloc[-1], 1) + 0:.1f}%. All-day variable contribution '
      f'per user changed by {inr(E["diff"]["total_vm"])} (95% CI {inr(E.lo["total_vm"])} to {inr(E.hi["total_vm"])}).'),
    P(f'<b>3. No growth habit yet.</b> {q[7].night_repeat_pct[0]:.1f}% of night customers ordered at night twice or more, but '
      f'control users’ weekly night orders stayed flat ({wk.control.iloc[0]:.3f} to {wk.control.iloc[-1]:.3f}) and free delivery '
      f'did not significantly raise day orders (p = {E.p["day_orders"]:.2f}).'),
    H('What the plan is worth'), T(city_rows, [110, 135, 125, 130]),
    P(f'Today nights lose about {lakh(-year_now)} a year. Bengaluru and Mumbai at ₹25 project to about {lakh(year_plan)} '
      'a year. This is a projection from control-group demand in the last four weeks, not a measured result.'),
    H('Risks'),
    P('• Mumbai is at break-even, so it is on probation rather than proven.<br/>'
      '• Users who lose a waiver may cut orders more than users who never had it.<br/>'
      '• The test varied the fee, not night availability, so lost loyalty in closed cities is unmeasured.<br/>'
      '• Only 8 weeks, in a festive season. The ₹2,300 is assumed avoidable on closure.<br/>'
      '• Day margin excludes day store costs, so day and night are not like for like.')]
build('cfo_memo.pdf', memo, 48)

plt.figure(figsize=(7, 2.6))
plt.errorbar(wk.week, wk['diff'], yerr=[wk['diff'] - wk.lo, wk.hi - wk['diff']], marker='o', capsize=3)
plt.axhline(0, color='grey', lw=.8)
plt.title('Free minus control: night orders per user (95% CI)'); plt.xlabel('week since launch')
plt.tight_layout(); plt.savefig('report/weekly_lift.png', dpi=160); plt.close()

bands = post.assign(band=pd.cut(post.hr, [-1, 3, 5, 11, 17, 21, 23], labels=['00-04', '04-06', '06-12', '12-18', '18-22', '22-24']))
grid = bands.pivot_table('cm', 'band', 'city', observed=True)
n_rows = [con.execute(f'select count(*) from {t}').fetchone()[0] for t in ['raw', 'dedup', 'notest', 'base']]
count = lambda where: con.execute(f'select count(*) from raw where {where}').fetchone()[0]
nonstandard_city_count = count("city not in ('Mumbai','Bengaluru','Gurugram','Hyderabad')")
refund_row_count = count("status='REFUNDED'")
utc = int(q[10].iloc[0, 0])
mins = con.execute("""select hour(ts_ist)<4 n, avg(delivered_minutes) m, avg(promised_minutes) p from std
    where status='DELIVERED' and not is_test and ts_ist>='2026-09-28' group by 1""").df().set_index('n')
refund = q[8].set_index('period').refund_rate_pct
answers = [
    ('Delivered orders after cleaning', f'{q[0].iloc[0, 0]:,}'),
    ('Net GMV by city since launch', '; '.join(f'{i+1}. {r.city} {inr(r.net_gmv, 0)}' for i, r in enumerate(q[1].itertuples()))),
    ('Night share of orders', f'{q[2].night_share_pct[0]:.2f}%'),
    ('AOV night / day', f'{inr(night.gmv.mean())} / {inr(day.gmv.mean())}'),
    ('On-time night / day', f'{100*night.on_time.mean():.2f}% / {100*day.on_time.mean():.2f}%'),
    ('Contribution per order night / day', f'{inr(cm_n)} / {inr(cm_d)}'),
    ('Most negative city per night order', f'{q[6].city[0]} ({inr(q[6].night_cm_per_order[0])})'),
    ('Night repeat rate', f'{q[7].night_repeat_pct[0]:.2f}%'),
    ('Refund rate night / day', f'{refund["night"]:.2f}% / {refund["day"]:.2f}%'),
    ('Duplicate rows removed', f'{q[9].iloc[0, 0]:,}'),
    ('Raw rows in UTC', f'{utc:,}'),
    ('Night orders per user: free / control / lift',
     f'{E.free["night_orders"]:.4f} / {E.control["night_orders"]:.4f} / +{E.lift_pct["night_orders"]:.2f}%')]
effect_rows = [['Metric', 'Control', 'Free', 'Difference (95% CI)', 'p']] + [
    [m, f'{x.control:.3f}', f'{x.free:.3f}', f'{x["diff"]:.3f} ({x.lo:.3f}, {x.hi:.3f})', pv(x.p)] for m, x in E.iterrows()]
judgment = open('AI_JUDGMENT.md', encoding='utf-8').read().replace('**', '').split('\n\n')[1:]

r = [P('Zippto Night Owl: analysis report', 'Title'),
     P(f'<b>Night orders are not margin-positive ({inr(cm_n)} each), and the free-delivery effect faded to about zero within 8 weeks.</b>'),
     H('M1. Data quality'),
     T([['Issue', 'Raw rows', 'Fix'],
        ['Duplicate order_id and status', f'{n_rows[0] - n_rows[1]:,}', 'Keep one'],
        ['Non-standard city spellings', f'{nonstandard_city_count:,}', 'Map to 4 cities'],
        ['legacy_pos timestamps in UTC', f'{utc:,}', 'Add 5h30m'],
        ['Refunds as negative rows (id ends -R)', f'{refund_row_count:,}', 'Attach to the original order, date and hour'],
        ['Test orders', f'{count("is_test"):,}', 'Remove']], [220, 80, 200]),
     Spacer(1, 6),
     T([['Stage', 'Rows'], ['Raw', f'{n_rows[0]:,}'], ['After de-duplication', f'{n_rows[1]:,}'],
        ['After removing test orders', f'{n_rows[2]:,}'], ['Delivered (clean)', f'{n_rows[3]:,}']], [220, 90]),
     H('M2. Unit economics since launch'),
     P('Net revenue = 22% × (GMV − discount) + delivery fee. Subtract rider cost by hour, ₹7 packaging and ₹2,300 per night store per night.'),
     T([['Per order', 'Night', 'Day']] + [[lab, inr(night[c].mean()), inr(day[c].mean())] for lab, c in
        [('GMV', 'gmv'), ('Net revenue', 'net_rev'), ('Rider', 'rider'), ('Packaging', 'pack'), ('Night store', 'store_cost')]] +
       [['Contribution', inr(cm_n), inr(cm_d)],
        ['Sensitivity: refunds also deducted in full', inr(cm_n - night.refund.mean()), inr(cm_d - day.refund.mean())]], [220, 90, 90]),
     Spacer(1, 6), P('<b>Contribution per order by hour band and city (₹)</b>'),
     T([['Band', *grid.columns]] + [[i, *[f'{v:.1f}' for v in x]] for i, x in grid.iterrows()], [100] + [85] * len(grid.columns)),
     P(f'Night on-time is flattered by a longer promise: {mins.p[True]:.0f} minutes against {mins.p[False]:.0f} by day. '
       f'Actual night deliveries average {mins.m[True]:.1f} minutes against {mins.m[False]:.1f}.'),
     H('M4. Experiment: free night delivery vs control'),
     P(f'<b>Randomisation.</b> Group sizes and city mix pass. <b>Two checks fail:</b> {100*ck["active_free"]:.1f}% of the free group '
       f'had ordered before launch against {100*ck["active_control"]:.1f}% of control (p = {pv(ck["p_active"])}), and signup dates '
       f'differ (p = {pv(ck["p_signup"])}). Post-stratifying on signup month and pre-launch orders gives a night-frequency lift of '
       f'{ck["strat_lift"]:.1f}% (difference {ck["strat_diff"]:.3f}, CI {ck["strat_lo"]:.3f} to {ck["strat_hi"]:.3f}), so the conclusion holds.'),
     T(effect_rows, [140, 65, 65, 165, 55]), Spacer(1, 6), Image('report/weekly_lift.png', width=480, height=178),
     P('<b>Novelty effect.</b> Weekly lift: ' + ', '.join(f'{v:.1f}%' for v in wk.lift_pct.round(1) + 0) +
       '. The 8-week average overstates the lasting effect. Intervals are not adjusted for multiple metrics.'),
     H('Bonus: habit and 4-week night forecast'),
     P(f'The randomised effect on day orders is not significant (p = {E.p["day_orders"]:.2f}). Forecast: about '
       f'{fc.forecast.sum()/4:,.0f} night orders a week for the next 4 weeks under the current policy, from a day-of-week '
       'profile of the last 4 weeks.'),
     H('M7. AI judgment')] + [P(x) for x in judgment] + [
     PageBreak(), H('M3. The 12 questions'),
     T([['#', 'Question', 'Answer']] + [[i + 1, *x] for i, x in enumerate(answers)], [25, 200, 285]),
     H('Queries'), P('Run on the tables built by sql/01_clean.sql.')] + [Preformatted(x, S['Code'], maxLineLength=115) for x in sql]
build('report.pdf', r)
print('Wrote report/report.pdf and report/cfo_memo.pdf')

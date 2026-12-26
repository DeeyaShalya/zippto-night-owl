"""Build the clean tables, answer the 12 questions, export dashboard data. Raw CSVs go in raw/."""
import duckdb, re, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
if not os.path.exists('raw/orders.csv'): sys.exit('Copy the dataset CSV files into the raw/ folder first.')
for d in ('data','report'): os.makedirs(d, exist_ok=True)
con = duckdb.connect()
con.execute(open('sql/01_clean.sql', encoding='utf-8').read())
out = ['# Answer table']
for block in re.split(r'(?=^-- Q\d)', open('sql/02_questions.sql', encoding='utf-8').read(), flags=re.M):
    if not block.strip(): continue
    title = block.split('\n')[0][3:]
    res = con.execute(block).df()
    print(title); print(res.to_string(index=False))
    out += [f'\n## {title}', '```', res.to_string(index=False), '```', '```sql', block.strip(), '```']
open('report/answers.md','w', encoding='utf-8').write('\n'.join(out))
con.execute("COPY (SELECT * EXCLUDE(order_id) FROM fact) TO 'data/fact.parquet' (COMPRESSION zstd)")
con.execute("COPY store_night TO 'data/store_night.parquet'")
con.execute("COPY exp TO 'data/assignment.parquet'")

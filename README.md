# Zippto Night Owl

**Verdict: each night order loses ₹21.52, and the free-delivery lift faded to about zero by week 8.**

| Deliverable | Link |
|---|---|
| Live dashboard | [ADD LINK](https://zippto-night-owl-analysis-dashboard.streamlit.app/) |
| Report | [report/report.pdf](report/report.pdf) |
| CFO memo (1 page) | [report/cfo_memo.pdf](report/cfo_memo.pdf) |
| 12 answers with queries | [report/answers.md](report/answers.md) |
| SQL | [sql/](sql) and [zippto_night_owl.sql](zippto_night_owl.sql) |
| Notebook | [notebooks/zippto_night_owl.ipynb](notebooks/zippto_night_owl.ipynb) |
| AI judgment | [AI_JUDGMENT.md](AI_JUDGMENT.md) |

## Run
Put the dataset CSV files in `raw/`, then:

    pip install -r requirements.txt
    python run_all.py
    python -m streamlit run app.py

`run_all.py` stops with an error if any of the 12 answers fails the independent pandas cross-check.

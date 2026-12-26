# Run in VS Code (Windows)

1. Install Python 3.12 (tick "Add python.exe to PATH"), VS Code, and the VS Code extensions "Python" and "Jupyter".
2. Unzip, then in VS Code: File > Open Folder > `zippto-night-owl`.
3. Copy the dataset CSV files and cost_sheet.json into `raw/`.
4. Terminal > New Terminal, then run one line at a time:

        python -m venv .venv
        .venv\Scripts\python -m pip install -r requirements.txt
        .venv\Scripts\python run_all.py
        .venv\Scripts\python -m streamlit run app.py

   Mac/Linux: use `python3` for the first line and `.venv/bin/python` for the rest.
5. Notebook (optional): `.venv\Scripts\python -m pip install -r requirements-dev.txt`, open
   `notebooks/zippto_night_owl.ipynb`, Select Kernel > `.venv`, Run All.

Success looks like: 12 lines starting `OK Q`, then `Wrote report/report.pdf and report/cfo_memo.pdf`.

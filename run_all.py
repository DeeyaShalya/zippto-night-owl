"""One command: cleaning + 12 answers, analysis, cross-check, PDF report and memo."""
import subprocess, sys, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
for script in ['run.py','analysis/experiment.py','analysis/scenarios.py','analysis/checks.py','report/make_report.py']:
    print(f'\n>>> {script}', flush=True)
    subprocess.run([sys.executable, script], check=True)
print('\nDone. Start the dashboard with:  python -m streamlit run app.py')

"""Rebuild every document in docs/ in the right order: figures, slides, report.

    python docs/build/build_all.py
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

for script in ("diagrams.py", "build_ppt.py", "build_report.py"):
    print(f"--- {script}")
    subprocess.run([sys.executable, str(HERE / script)], check=True, cwd=HERE.parents[1])

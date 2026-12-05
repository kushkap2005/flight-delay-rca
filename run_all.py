"""
run_all.py - runs the whole pipeline in order:

  src/01_setup_database.py   create DB + tables, load CSVs, build clean views
  src/02_run_analysis.py     run sql/03-09, save results to outputs/tables/
  src/03_make_charts.py      draw charts to outputs/charts/
  src/04_stats_checks.py     chi-square tests
  src/05_export_tableau.py   export summary CSVs to data/processed/
  src/06_build_deck.py       build outputs/deck/Flight_Delay_RCA.pptx

Usage (from the project folder, with the virtual environment active):
    python run_all.py
It stops at the first script that fails.
"""

import subprocess
import sys
import time
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
STEPS = [
    "01_setup_database.py",
    "02_run_analysis.py",
    "03_make_charts.py",
    "04_stats_checks.py",
    "05_export_tableau.py",
    "06_build_deck.py",
]


def main():
    start = time.time()
    for step in STEPS:
        print(f"\n{'=' * 70}\nRunning src/{step}\n{'=' * 70}", flush=True)
        t0 = time.time()
        # Run each script with the same Python interpreter, from inside src/
        # so that `from db import ...` works.
        result = subprocess.run([sys.executable, step], cwd=SRC_DIR)
        if result.returncode != 0:
            sys.exit(f"\nStopped: src/{step} failed (exit code {result.returncode}).")
        print(f"-> src/{step} finished in {time.time() - t0:.0f}s", flush=True)
    print(f"\nPipeline finished in {time.time() - start:.0f}s.")


if __name__ == "__main__":
    main()

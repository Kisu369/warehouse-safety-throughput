"""One command to reproduce everything: data -> SQL -> figures -> Excel."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for step in ["generate_data.py", "run_sql.py", "bootstrap_ci.py", "make_figures.py", "build_excel.py"]:
    print(f"\n>>> {step}")
    subprocess.run([sys.executable, str(HERE / step)], check=True, stdout=subprocess.DEVNULL if step == "run_sql.py" else None)
print("\nDone. Open excel/safety_throughput_model.xlsx (recalculates on open).")

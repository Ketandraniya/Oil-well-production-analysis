"""
Run the whole pipeline in order:  python run_all.py
"""
import runpy
from pathlib import Path

SCRIPTS = Path(__file__).parent / "scripts"
STEPS = ["01_load_raw_data.py", "02_clean_data.py", "03_analysis.py", "04_forecast_decline.py"]

if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(SCRIPTS))
    for step in STEPS:
        print("\n" + "=" * 70 + f"\n{step}\n" + "=" * 70)
        runpy.run_path(str(SCRIPTS / step), run_name="__main__")
    print("\nAll steps finished. Open Power BI next (see powerbi/POWERBI_GUIDE.md).")

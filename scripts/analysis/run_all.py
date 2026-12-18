"""Run all Procurely Phase 1 EDA scripts sequentially and optionally export JSON reports."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent

SCRIPTS = [
    ("01_explore_overview.py", "01_overview.json"),
    ("02_data_quality.py", "02_quality.json"),
    ("03_statistical_analysis.py", "03_stats.json"),
    ("04_business_rules_check.py", "04_rules.json"),
    ("04b_forensic_checks.py", "04b_forensic.json"),
    ("05_benchmark_queries.py", "05_benchmarks.json"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full Phase 1 EDA suite.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Optional directory to save machine-readable JSON outputs.",
    )
    args = parser.parse_args()

    for script_name, json_name in SCRIPTS:
        script_path = SCRIPTS_DIR / script_name
        cmd = [sys.executable, str(script_path)]
        if args.output_dir is not None:
            args.output_dir.mkdir(parents=True, exist_ok=True)
            cmd.extend(["--output-json", str(args.output_dir / json_name)])
        print(f"\n{'=' * 70}\nRunning {script_name}...\n{'=' * 70}")
        subprocess.run(cmd, check=True)

    print("\nAll Phase 1 EDA scripts completed successfully.")


if __name__ == "__main__":
    main()

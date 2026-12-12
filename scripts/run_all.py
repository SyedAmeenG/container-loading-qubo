"""End-to-end reproduction script for the 5-day container-loading PoC."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_step(cmd: list[str], label: str) -> None:
    print(f"\n>>> [{label}] {' '.join(cmd)}")
    subprocess.run(cmd, cwd=REPO_ROOT, check=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run full end-to-end pipeline.")
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Fast development smoke run (fewer seeds/reads/timeout; preserves existing full CSVs if present).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    py = sys.executable

    res_dir = REPO_ROOT / "experiments" / "results"
    fig_dir = REPO_ROOT / "experiments" / "figures"
    results_md = REPO_ROOT / "docs" / "results.md"
    preserve_full = args.quick and (res_dir / "hybrid_results.csv").exists()
    backup_root: Path | None = None

    if preserve_full:
        backup_root = Path(tempfile.mkdtemp(prefix="container_opt_backup_"))
        shutil.copytree(res_dir, backup_root / "results")
        shutil.copytree(fig_dir, backup_root / "figures")
        if results_md.exists():
            shutil.copy2(results_md, backup_root / "results.md")

    try:
        processed = [
            REPO_ROOT / "data" / "processed" / f"{name}.json"
            for name in ("small", "medium", "large", "large_weight_stress")
        ]
        if not all(p.exists() for p in processed):
            _run_step([py, "scripts/build_datasets.py"], "Build processed datasets")

        _run_step(
            [py, "-m", "scripts.run_baseline", "--repeats", "2" if args.quick else "5"],
            "Baseline EP + PNG/HTML",
        )
        _run_step(
            [py, "-m", "src.exact", "--time-limit", "15" if args.quick else "60", "--workers", "8"],
            "Exact CP-SAT upper bound",
        )
        _run_step(
            [py, "-m", "scripts.run_experiments"] + (["--quick"] if args.quick else []),
            "Hybrid experiments",
        )
        _run_step(
            [py, "-m", "scripts.run_lambda_sweep"] + (["--quick"] if args.quick else []),
            "Lambda penalty sweep",
        )
        _run_step(
            [py, "-m", "scripts.run_embedding"] + (["--quick"] if args.quick else []),
            "Pegasus(16) embedding",
        )
        _run_step([py, "-m", "scripts.make_figures"], "Generate PNG/GIF figures")
        _run_step([py, "-m", "scripts.make_tables"], "Generate markdown tables")
        _run_step(
            [py, "-m", "src.qaoa_demo"] + (["--quick"] if args.quick else []),
            "QAOA interface demo",
        )
    finally:
        if backup_root is not None:
            shutil.rmtree(res_dir)
            shutil.copytree(backup_root / "results", res_dir)
            shutil.rmtree(fig_dir)
            shutil.copytree(backup_root / "figures", fig_dir)
            if (backup_root / "results.md").exists():
                shutil.copy2(backup_root / "results.md", results_md)
            shutil.rmtree(backup_root, ignore_errors=True)
            print("\nRestored full 5-seed results/figures/tables after --quick smoke verification.")

    print("\nEnd-to-end reproduction completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

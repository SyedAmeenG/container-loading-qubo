"""Build processed JSON test instances from raw OR-Library datasets."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.dataset import (
    load_instance_json,
    parse_wtpack,
    sample_instance,
    save_instance_json,
    scale_instance,
    verify_weight_rule,
)
from src.model import Container

SEED = 42
PROBLEM_INDEX = 0
TARGET_FILL = 1.2

SPECS = [
    ("small", "wtpack1.txt", 10),
    ("medium", "wtpack3.txt", 15),
    ("large", "wtpack6.txt", 20),
]


def main() -> int:
    raw_dir = REPO_ROOT / "data" / "raw"
    processed_dir = REPO_ROOT / "data" / "processed"
    container = Container()  # Illustrative brief defaults: 590 x 235 x 239 cm, 21700 kg

    # Verify weight rule across all raw files used (and all wtpack1..7 present).
    all_raw_problems = []
    for raw_file in sorted(raw_dir.glob("wtpack*.txt")):
        all_raw_problems.extend(parse_wtpack(raw_file))
    weight_check = verify_weight_rule(all_raw_problems)
    print(
        f"Raw weight rule check (weight_kg = volume_cm3 / 1000): "
        f"checked={weight_check['n_checked']} rows, "
        f"max_abs_diff={weight_check['max_abs_diff']:.6f} kg, "
        f"passes={weight_check['passes']} (tol={weight_check['tolerance']} kg)"
    )
    if not weight_check["passes"]:
        raise RuntimeError(f"Weight rule verification failed: {weight_check['worst_detail']}")

    today = datetime.now().strftime("%Y-%m-%d")
    summary_rows: list[dict[str, object]] = []

    for name, raw_filename, n_boxes in SPECS:
        problems = parse_wtpack(raw_dir / raw_filename)
        problem = problems[PROBLEM_INDEX]
        sampled = sample_instance(problem, n_boxes=n_boxes, seed=SEED)
        scaled, scale_factor = scale_instance(sampled, container, target_fill=TARGET_FILL)

        out_path = processed_dir / f"{name}.json"
        provenance = {
            "source_file": f"data/raw/{raw_filename}",
            "problem_index": PROBLEM_INDEX,
            "sample_seed": SEED,
            "n_boxes": len(scaled),
            "scale_factor": round(scale_factor, 6),
            "target_fill": TARGET_FILL,
            "date": today,
        }
        save_instance_json(out_path, container, scaled, provenance)

        # Reload from JSON to report exact persisted values.
        loaded_container, loaded_pkgs, _ = load_instance_json(out_path)
        n_types_sampled = len({pkg.id.split("-", 1)[0] for pkg in loaded_pkgs})
        all_dims = [d for pkg in loaded_pkgs for d in (pkg.length, pkg.width, pkg.height)]
        total_vol_m3 = sum(pkg.volume for pkg in loaded_pkgs) / 1_000_000.0
        total_weight_kg = sum(pkg.weight for pkg in loaded_pkgs)
        fill_pct = (total_vol_m3 / loaded_container.volume_m3) * 100.0
        density_kg_m3 = total_weight_kg / total_vol_m3
        max_payload_vol_m3 = loaded_container.max_weight / density_kg_m3
        max_util_payload_pct = (max_payload_vol_m3 / loaded_container.volume_m3) * 100.0
        weight_binds_before_vol = max_util_payload_pct < 100.0

        summary_rows.append(
            {
                "dataset": name,
                "source": raw_filename,
                "n_boxes": len(loaded_pkgs),
                "n_types": n_types_sampled,
                "scale_s": round(scale_factor, 4),
                "min_dim_cm": min(all_dims),
                "max_dim_cm": max(all_dims),
                "total_vol_m3": round(total_vol_m3, 3),
                "fill_pct": round(fill_pct, 2),
                "total_weight_kg": round(total_weight_kg, 2),
                "max_util_payload_pct": round(max_util_payload_pct, 2),
                "weight_binds_first": "YES" if weight_binds_before_vol else "NO",
            }
        )

    df = pd.DataFrame(summary_rows)
    print(
        f"\nContainer (illustrative brief values): "
        f"{container.length} x {container.width} x {container.height} cm "
        f"({container.volume_m3:.4f} m^3), max payload = {container.max_weight:.1f} kg\n"
    )
    print(df.to_string(index=False))

    if any(row["weight_binds_first"] == "YES" for row in summary_rows):
        print(
            "\nFLAG: Payload limit (21,700 kg) binds BEFORE 100% geometric volume in all sets "
            f"(at {summary_rows[0]['max_util_payload_pct']:.2f}% container volume under "
            "1,000 kg/m^3 box density). All-box total weight also exceeds 21,700 kg."
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

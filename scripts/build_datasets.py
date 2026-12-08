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
    DEFAULT_DENSITY_KG_M3,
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
DENSITY_KG_M3 = DEFAULT_DENSITY_KG_M3  # 500.0 kg/m^3
STRESS_PAYLOAD_KG = 12000.0

SPECS = [
    ("small", "wtpack1.txt", 10),
    ("medium", "wtpack3.txt", 15),
    ("large", "wtpack6.txt", 20),
]


def _summarise_instance(name: str, json_path: Path, scale_factor: float) -> dict[str, object]:
    container, pkgs, prov = load_instance_json(json_path)
    n_types_sampled = len({pkg.id.split("-", 1)[0] for pkg in pkgs})
    all_dims = [d for pkg in pkgs for d in (pkg.length, pkg.width, pkg.height)]
    total_vol_m3 = sum(pkg.volume for pkg in pkgs) / 1_000_000.0
    total_weight_kg = sum(pkg.weight for pkg in pkgs)
    fill_pct = (total_vol_m3 / container.volume_m3) * 100.0
    density_kg_m3 = total_weight_kg / total_vol_m3
    max_payload_vol_m3 = container.max_weight / density_kg_m3
    max_util_payload_pct = (max_payload_vol_m3 / container.volume_m3) * 100.0
    weight_binds_before_vol = max_util_payload_pct < 100.0
    return {
        "dataset": name,
        "source": Path(str(prov["source_file"])).name,
        "n_boxes": len(pkgs),
        "n_types": n_types_sampled,
        "scale_s": round(scale_factor, 4),
        "min_dim_cm": min(all_dims),
        "max_dim_cm": max(all_dims),
        "total_vol_m3": round(total_vol_m3, 3),
        "fill_pct": round(fill_pct, 2),
        "total_weight_kg": round(total_weight_kg, 2),
        "max_payload_kg": round(container.max_weight, 1),
        "max_util_payload_pct": round(max_util_payload_pct, 2),
        "weight_binds_first": "YES" if weight_binds_before_vol else "NO",
    }


def main() -> int:
    raw_dir = REPO_ROOT / "data" / "raw"
    processed_dir = REPO_ROOT / "data" / "processed"
    container = Container()  # Illustrative brief defaults: 590 x 235 x 239 cm, 21700 kg

    # Verify raw dataset weight rule across all raw files (1000 kg/m^3 in source data).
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
    large_scaled = None
    large_scale_factor = 1.0

    for name, raw_filename, n_boxes in SPECS:
        problems = parse_wtpack(raw_dir / raw_filename)
        problem = problems[PROBLEM_INDEX]
        sampled = sample_instance(problem, n_boxes=n_boxes, seed=SEED)
        scaled, scale_factor = scale_instance(
            sampled,
            container,
            target_fill=TARGET_FILL,
            density_kg_m3=DENSITY_KG_M3,
        )

        out_path = processed_dir / f"{name}.json"
        provenance = {
            "source_file": f"data/raw/{raw_filename}",
            "problem_index": PROBLEM_INDEX,
            "sample_seed": SEED,
            "n_boxes": len(scaled),
            "scale_factor": round(scale_factor, 6),
            "target_fill": TARGET_FILL,
            "density_kg_m3": DENSITY_KG_M3,
            "max_payload_kg": float(container.max_weight),
            "date": today,
        }
        save_instance_json(out_path, container, scaled, provenance)
        summary_rows.append(_summarise_instance(name, out_path, scale_factor))

        if name == "large":
            large_scaled = scaled
            large_scale_factor = scale_factor

    assert large_scaled is not None
    stress_container = Container(
        length=container.length,
        width=container.width,
        height=container.height,
        max_weight=STRESS_PAYLOAD_KG,
    )
    stress_path = processed_dir / "large_weight_stress.json"
    stress_provenance = {
        "source_file": "data/raw/wtpack6.txt",
        "base_instance": "data/processed/large.json",
        "problem_index": PROBLEM_INDEX,
        "sample_seed": SEED,
        "n_boxes": len(large_scaled),
        "scale_factor": round(large_scale_factor, 6),
        "target_fill": TARGET_FILL,
        "density_kg_m3": DENSITY_KG_M3,
        "max_payload_kg": float(STRESS_PAYLOAD_KG),
        "note": "Weight-limit stress test: identical boxes to large.json with reduced max_payload_kg=12000.0.",
        "date": today,
    }
    save_instance_json(stress_path, stress_container, large_scaled, stress_provenance)
    summary_rows.append(_summarise_instance("large_weight_stress", stress_path, large_scale_factor))

    df = pd.DataFrame(summary_rows)
    print(
        f"\nContainer (illustrative brief values): "
        f"{container.length} x {container.width} x {container.height} cm "
        f"({container.volume_m3:.4f} m^3), default max payload = {container.max_weight:.1f} kg, "
        f"processed density = {DENSITY_KG_M3:.1f} kg/m^3\n"
    )
    print(df.to_string(index=False))

    print(
        "\nNote: At 500 kg/m^3 (below the ~655 kg/m^3 break-even density), small/medium/large "
        "cube out (volume binds first). Only large_weight_stress (12,000 kg payload) is weight-bound "
        f"(max payload volume = {STRESS_PAYLOAD_KG / DENSITY_KG_M3:.1f} m^3 = "
        f"{(STRESS_PAYLOAD_KG / DENSITY_KG_M3) / container.volume_m3 * 100:.2f}% of container)."
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

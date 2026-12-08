"""Unit tests for OR-Library parsing, sampling, scaling, and JSON round trip."""

from pathlib import Path

from src.dataset import (
    expand_types,
    load_instance_json,
    parse_wtpack,
    sample_instance,
    save_instance_json,
    scale_instance,
    verify_weight_rule,
)
from src.model import Container

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def test_parse_wtpack1_counts() -> None:
    problems = parse_wtpack(RAW_DIR / "wtpack1.txt")
    assert len(problems) == 100
    assert all(p.n_types == 3 for p in problems)
    assert all(len(p.box_types) == 3 for p in problems)
    assert (
        problems[0].container_length,
        problems[0].container_width,
        problems[0].container_height,
    ) == (587, 233, 220)


def test_weight_rule_on_raw_data() -> None:
    all_problems = []
    for path in sorted(RAW_DIR.glob("wtpack*.txt")):
        all_problems.extend(parse_wtpack(path))
    assert len(all_problems) == 700
    check = verify_weight_rule(all_problems, tolerance=0.01)
    assert check["n_checked"] == 7300
    assert check["passes"] is True
    assert check["max_abs_diff"] <= 0.005 + 1e-9


def test_expand_types_ids_and_sample_reproducibility() -> None:
    prob = parse_wtpack(RAW_DIR / "wtpack1.txt")[0]
    expanded = expand_types(prob)
    expected_total = sum(bt.count for bt in prob.box_types)
    assert len(expanded) == expected_total
    assert any(pkg.id == "T3-07" for pkg in expanded)

    sample_a = sample_instance(prob, n_boxes=10, seed=42)
    sample_b = sample_instance(prob, n_boxes=10, seed=42)
    assert sample_a == sample_b
    assert len(sample_a) == 10
    # At least one box from each of the 3 types when n_boxes >= n_types
    prefixes = {pkg.id.split("-", 1)[0] for pkg in sample_a}
    assert prefixes == {"T1", "T2", "T3"}


def test_scale_instance_fits_and_recomputes_weight() -> None:
    prob = parse_wtpack(RAW_DIR / "wtpack6.txt")[0]
    sampled = sample_instance(prob, n_boxes=20, seed=42)
    container = Container()
    scaled, scale_s = scale_instance(sampled, container, target_fill=1.2)
    assert scale_s > 0
    assert len(scaled) == 20
    for pkg in scaled:
        assert abs(pkg.weight - (pkg.volume / 1_000_000.0) * 500.0) < 1e-9
        assert any(
            dx <= container.length and dy <= container.width and dz <= container.height
            for dx, dy, dz in pkg.orientations()
        )


def test_scale_instance_reduces_s_when_box_exceeds_container() -> None:
    from src.model import Package

    container = Container(length=100, width=50, height=50, max_weight=1000.0)
    # Only one skinny box: target_fill=1.2 would demand volume 300,000 cm^3 -> s ~ 3.107,
    # making length ~ 311 > 100. Must clamp s so length <= 100.
    pkg = Package(
        id="T1-01",
        length=100,
        width=10,
        height=10,
        weight=10.0,
        vertical_allowed=(False, False, True),
    )
    scaled, scale_s = scale_instance([pkg], container, target_fill=1.2)
    assert scale_s <= 1.0 + 1e-9
    assert scaled[0].length <= container.length
    assert scaled[0].width <= container.width
    assert scaled[0].height <= container.height


def test_json_round_trip_identical(tmp_path: Path) -> None:
    prob = parse_wtpack(RAW_DIR / "wtpack3.txt")[0]
    sampled = sample_instance(prob, n_boxes=15, seed=42)
    container = Container()
    scaled, scale_s = scale_instance(sampled, container, target_fill=1.2)
    provenance = {
        "source_file": "data/raw/wtpack3.txt",
        "problem_index": 0,
        "sample_seed": 42,
        "n_boxes": 15,
        "scale_factor": scale_s,
        "target_fill": 1.2,
        "date": "2026-12-09",
    }

    out_file = tmp_path / "roundtrip.json"
    save_instance_json(out_file, container, scaled, provenance)
    loaded_c, loaded_pkgs, loaded_prov = load_instance_json(out_file)

    assert loaded_c == container
    assert loaded_pkgs == scaled
    assert loaded_prov == provenance


def test_processed_datasets_density_and_stress_case() -> None:
    processed_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    expected_names = ("small", "medium", "large", "large_weight_stress")
    for name in expected_names:
        path = processed_dir / f"{name}.json"
        assert path.exists(), f"Missing processed dataset: {path}"
        container, pkgs, prov = load_instance_json(path)
        assert prov["density_kg_m3"] == 500.0
        assert prov["max_payload_kg"] == container.max_weight
        for pkg in pkgs:
            expected_wt = (pkg.volume / 1_000_000.0) * 500.0
            assert abs(pkg.weight - expected_wt) < 1e-6

    large_c, large_pkgs, _ = load_instance_json(processed_dir / "large.json")
    stress_c, stress_pkgs, _ = load_instance_json(processed_dir / "large_weight_stress.json")
    assert stress_c.max_weight == 12000.0
    assert (stress_c.length, stress_c.width, stress_c.height) == (
        large_c.length,
        large_c.width,
        large_c.height,
    )
    assert stress_pkgs == large_pkgs


def test_raw_files_match_checksums() -> None:
    import hashlib

    checksum_file = RAW_DIR / "CHECKSUMS.txt"
    assert checksum_file.exists(), "Missing data/raw/CHECKSUMS.txt"
    lines = [ln.strip() for ln in checksum_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 7
    for line in lines:
        expected_hex, filename = line.split()
        actual_hex = hashlib.sha256((RAW_DIR / filename).read_bytes()).hexdigest()
        assert actual_hex == expected_hex, f"Checksum mismatch for {filename}"


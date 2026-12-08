"""Download OR-Library 3D container-loading benchmark files (wtpack1..wtpack7).

Raw files are write-once: existing wtpack*.txt files are never overwritten.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import re
import sys
from typing import Iterable

import requests

BASE_PATHS = (
    "http://people.brunel.ac.uk/~mastjjb/jeb/orlib/files/",
    "https://people.brunel.ac.uk/~mastjjb/jeb/orlib/files/",
)
FILES = [f"wtpack{i}" for i in range(1, 8)]
MANUAL_URL = "http://people.brunel.ac.uk/~mastjjb/jeb/orlib/conloadinfo.html"
CITATION = (
    'M.S.W. Ratcliff and E.E. Bischoff, "Allowing for weight considerations in '
    'container loading", OR Spektrum 20 (1998) 65-71; data from J.E. Beasley\'s '
    "OR-Library."
)

HTML_MARKERS = ("<!doctype", "<html", "<head", "<body", "<title", "<script", "<div")
NUMERIC_TOKEN_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def candidate_urls(stem: str) -> list[str]:
    """Return candidate URLs trying '.txt' first, then without extension, http then https."""
    urls: list[str] = []
    for suffix in (".txt", ""):
        for base in BASE_PATHS:
            urls.append(f"{base}{stem}{suffix}")
    return urls


def validate_orlib_content(raw_bytes: bytes, content_type: str = "") -> tuple[bool, str, str]:
    """Validate that downloaded bytes represent plain text starting with numbers."""
    if not raw_bytes or not raw_bytes.strip():
        return False, "", "empty response"

    if b"\x00" in raw_bytes:
        return False, "", "binary content (null bytes present)"

    if "text/html" in content_type.lower():
        return False, "", f"HTML content-type ({content_type})"

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = raw_bytes.decode("latin-1")
        except UnicodeDecodeError as exc:
            return False, "", f"unable to decode text ({exc})"

    head_lower = text[:4096].lower()
    for marker in HTML_MARKERS:
        if marker in head_lower:
            return False, "", f"looks like HTML (found '{marker}')"

    non_empty_lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not non_empty_lines:
        return False, "", "no non-empty lines"

    first_tokens = non_empty_lines[0].split()
    if not first_tokens or not all(NUMERIC_TOKEN_RE.match(tok) for tok in first_tokens):
        return False, "", f"first line is not numeric: {non_empty_lines[0][:60]!r}"

    for idx, line in enumerate(non_empty_lines[:5], start=1):
        tokens = line.split()
        if not all(NUMERIC_TOKEN_RE.match(tok) for tok in tokens):
            return False, "", f"line {idx} is not numeric: {line[:60]!r}"

    normalized = "\n".join(text.splitlines()) + "\n"
    return True, normalized, "ok"


def download_file(
    stem: str,
    dest_path: Path,
    timeout: float = 30.0,
) -> tuple[bool, str | None, str]:
    """Attempt to download and validate a single wtpack file without overwriting existing files."""
    if dest_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing raw file: {dest_path}")

    errors: list[str] = []
    headers = {"User-Agent": "container-opt-poc/0.1"}

    for url in candidate_urls(stem):
        try:
            resp = requests.get(url, timeout=timeout, headers=headers)
            if resp.status_code != 200:
                errors.append(f"{url} -> HTTP {resp.status_code}")
                continue
            content_type = resp.headers.get("Content-Type", "")
            ok, text, reason = validate_orlib_content(resp.content, content_type)
            if not ok:
                errors.append(f"{url} -> rejected ({reason})")
                continue
            # Exclusive create mode ('x') guarantees an existing file can never be overwritten.
            with dest_path.open("x", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            used_url = resp.url or url
            return True, used_url, f"saved ({len(text.splitlines())} lines)"
        except requests.RequestException as exc:
            errors.append(f"{url} -> {exc}")

    return False, None, "; ".join(errors)


def sha256_file(path: Path) -> str:
    """Return lowercase SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_checksums(raw_dir: Path) -> Path:
    """Write SHA-256 checksums of available wtpack*.txt files to data/raw/CHECKSUMS.txt."""
    checksum_path = raw_dir / "CHECKSUMS.txt"
    lines: list[str] = []
    for stem in FILES:
        fpath = raw_dir / f"{stem}.txt"
        if fpath.exists():
            lines.append(f"{sha256_file(fpath)}  {fpath.name}")
    checksum_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return checksum_path


def write_source_md(
    source_path: Path,
    records: Iterable[tuple[str, str, str]],
    download_date: str,
) -> None:
    """Write data/raw/SOURCE.md with URLs used, download date, citation, and checksums link."""
    lines = [
        "# Raw Data Source",
        "",
        f"- **Download date:** {download_date}",
        f"- **Citation:** {CITATION}",
        f"- **OR-Library page:** {MANUAL_URL}",
        "- **Integrity checksums (SHA-256):** [CHECKSUMS.txt](CHECKSUMS.txt)",
        "",
        "## Files",
        "",
        "| File | Status | Source URL |",
        "| --- | --- | --- |",
    ]
    for filename, status, url in records:
        url_cell = url if url else "N/A"
        lines.append(f"| `{filename}` | {status} | {url_cell} |")
    lines.append("")
    source_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download missing wtpack1..wtpack7 files from J.E. Beasley's OR-Library."
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    parse_args(argv)
    repo_root = Path(__file__).resolve().parent.parent
    raw_dir = repo_root / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    results: list[tuple[str, str, str, str]] = []
    source_records: list[tuple[str, str, str]] = []

    for stem in FILES:
        filename = f"{stem}.txt"
        dest_path = raw_dir / filename
        if dest_path.exists():
            results.append((filename, "SKIPPED", "", "already exists (never overwritten)"))
            source_records.append(
                (
                    filename,
                    "present (existing)",
                    f"https://people.brunel.ac.uk/~mastjjb/jeb/orlib/files/{filename}",
                )
            )
            continue

        ok, used_url, detail = download_file(stem, dest_path)
        if ok and used_url:
            results.append((filename, "OK", used_url, detail))
            source_records.append((filename, "downloaded", used_url))
        else:
            results.append((filename, "FAILED", "", detail))
            source_records.append((filename, "failed", ""))

    today = datetime.now().strftime("%Y-%m-%d")
    if any(r[1] == "OK" for r in results) or not (raw_dir / "SOURCE.md").exists():
        write_source_md(raw_dir / "SOURCE.md", source_records, today)
    if not (raw_dir / "CHECKSUMS.txt").exists():
        write_checksums(raw_dir)

    print("\n=== OR-Library Download Summary ===")
    succeeded = [r for r in results if r[1] in ("OK", "SKIPPED")]
    failed = [r for r in results if r[1] == "FAILED"]

    for filename, status, used_url, detail in results:
        if used_url:
            print(f"  [{status}] {filename}: {used_url} ({detail})")
        else:
            print(f"  [{status}] {filename}: {detail}")

    print(
        f"\nSummary: {len(succeeded)}/{len(results)} available "
        f"({sum(1 for r in results if r[1] == 'OK')} downloaded, "
        f"{sum(1 for r in results if r[1] == 'SKIPPED')} skipped, "
        f"{len(failed)} failed)."
    )
    print(f"Source metadata: {raw_dir / 'SOURCE.md'}")
    print(f"Checksums:       {raw_dir / 'CHECKSUMS.txt'}")

    if failed:
        print("\nManual download instructions for failed files:")
        print(f"  1. Visit {MANUAL_URL}")
        print("  2. Download the missing wtpack1..wtpack7 files manually.")
        print(f"  3. Save them as wtpackN.txt inside: {raw_dir}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())

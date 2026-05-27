r"""
Unified entrypoint for the NMPA medical-device registration crawler.

Examples:
  python run.py phase1 "重组" 1 50 --out-root D:\work\crawler-output
  python run.py phase2 D:\work\crawler-output\重组\p1-50\_urls_chongzu_P001-050.json
  python run.py merge D:\work\crawler-output\重组\p1-50
  python run.py validate D:\work\crawler-output\重组\p1-50
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"


def run_script(name: str, *args: str, env: dict[str, str] | None = None) -> int:
    cmd = [sys.executable, str(SCRIPTS / name), *args]
    return subprocess.call(cmd, env=env)


def find_missing_positions(url_file: Path) -> list[str]:
    base_dir = url_file.resolve().parent
    detail_dir = base_dir / "detail"
    temp_detail_dir = base_dir / "temp_detail"

    with url_file.open("r", encoding="utf-8") as f:
        url_data = json.load(f)

    missing: list[str] = []
    for page_text, items in sorted(url_data.items(), key=lambda x: int(x[0])):
        page = int(page_text)
        for item in items:
            row = int(item["row"])
            expected = f"P{page:03d}R{row:02d}.json"
            detail_path = detail_dir / expected
            temp_path = temp_detail_dir / expected
            found_path = detail_path if detail_path.exists() else temp_path

            if not found_path.exists():
                missing.append(f"P{page}R{row}")
                continue

            try:
                with found_path.open("r", encoding="utf-8") as f:
                    rec = json.load(f)
                if int(rec.get("filled", rec.get("_filled", 0)) or 0) == 0:
                    missing.append(f"P{page}R{row}")
            except Exception:
                missing.append(f"P{page}R{row}")

    return missing


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="NMPA medical-device crawler entrypoint")
    parser.add_argument("--cdp-url", default=os.getenv("NMPA_CDP_URL", "http://127.0.0.1:18800"))
    sub = parser.add_subparsers(dest="command", required=True)

    phase1 = sub.add_parser("phase1", help="extract result-page URLs")
    phase1.add_argument("keyword")
    phase1.add_argument("start_page")
    phase1.add_argument("end_page")
    phase1.add_argument("--out-root", default=os.getenv("NMPA_OUT_ROOT", "outputs"))

    phase2 = sub.add_parser("phase2", help="batch extract detail pages")
    phase2.add_argument("url_file")

    check = sub.add_parser("check", help="list missing or empty positions")
    check.add_argument("url_file")

    fill = sub.add_parser("fill", help="fill missing positions one by one")
    fill.add_argument("url_file")
    fill.add_argument("--positions", nargs="+")

    fill_fast = sub.add_parser("fill-fast", help="fill missing positions with one CDP connection")
    fill_fast.add_argument("url_file")
    fill_fast.add_argument("--positions", nargs="+")

    merge = sub.add_parser("merge", help="merge detail/*.json into detail_Pxxx.json")
    merge.add_argument("folder")

    validate = sub.add_parser("validate", help="validate merged detail_Pxxx.json files")
    validate.add_argument("folder")

    status = sub.add_parser("status", help="show missing positions and validation summary")
    status.add_argument("folder")

    all_cmd = sub.add_parser("all", help="run phase1, phase2 and merge")
    all_cmd.add_argument("keyword")
    all_cmd.add_argument("start_page")
    all_cmd.add_argument("end_page")
    all_cmd.add_argument("--out-root", default=os.getenv("NMPA_OUT_ROOT", "outputs"))

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    env = os.environ.copy()
    env["NMPA_CDP_URL"] = args.cdp_url

    if args.command == "phase1":
        env["NMPA_OUT_ROOT"] = args.out_root
        return run_script("extract_urls.py", args.keyword, args.start_page, args.end_page, env=env)

    if args.command == "phase2":
        return run_script("extract_batch.py", args.url_file, env=env)

    if args.command == "check":
        missing = find_missing_positions(Path(args.url_file))
        print(f"missing_or_empty={len(missing)}")
        if missing:
            print(" ".join(missing))
        return 0

    if args.command == "fill":
        positions = args.positions or find_missing_positions(Path(args.url_file))
        return run_script("extract_direct.py", args.url_file, "--positions", *positions, env=env)

    if args.command == "fill-fast":
        positions = args.positions or find_missing_positions(Path(args.url_file))
        return run_script("extract_direct_batch.py", args.url_file, "--positions", *positions, env=env)

    if args.command == "merge":
        folder = Path(args.folder)
        return run_script("merge_to_pages.py", str(folder / "detail"), str(folder), env=env)

    if args.command == "validate":
        return run_script("validate.py", args.folder, env=env)

    if args.command == "status":
        folder = Path(args.folder)
        url_files = sorted(folder.glob("_urls_*.json"))
        if url_files:
            missing = find_missing_positions(url_files[0])
            print(f"url_file={url_files[0]}")
            print(f"missing_or_empty={len(missing)}")
            if missing:
                print(" ".join(missing[:200]))
                if len(missing) > 200:
                    print(f"... {len(missing) - 200} more")
        return run_script("validate.py", args.folder, env=env)

    if args.command == "all":
        env["NMPA_OUT_ROOT"] = args.out_root
        code = run_script("extract_urls.py", args.keyword, args.start_page, args.end_page, env=env)
        if code != 0:
            return code
        folder = Path(args.out_root) / args.keyword / f"p{args.start_page}-{args.end_page}"
        url_files = sorted(folder.glob("_urls_*.json"))
        if not url_files:
            print("URL file was not created; phase2 skipped.")
            return 1
        code = run_script("extract_batch.py", str(url_files[-1]), env=env)
        if code != 0:
            return code
        return run_script("merge_to_pages.py", str(folder / "detail"), str(folder), env=env)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

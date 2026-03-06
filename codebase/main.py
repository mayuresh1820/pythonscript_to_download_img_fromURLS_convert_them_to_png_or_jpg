"""
main.py
-------
Entry point for the Image Utility.

Pipeline:
  1. Read image URLs from urls.txt
  2. Download each image into downloaded_images/
  3. Scan input_files/ and convert every supported file
     (PDF pages, BMP, TIFF, WebP, GIF, …) into output_images/

Usage:
  python main.py                         # default: output PNG
  python main.py --format jpg            # output JPEG instead
  python main.py --no-download           # skip download step
  python main.py --no-convert            # skip conversion step
  python main.py --convert-all           # also re-save .jpg/.png files
  python main.py --help                  # show help
"""

import argparse
import sys
import time
from pathlib import Path

from downloader import download_images
from converter import process_folder, validate_output_folder

# ── Paths (relative to this script) ──────────────────────────────────────────
BASE_DIR = Path(__file__).parent

# All files with these extensions in BASE_DIR will be used as URL sources
URL_FILE_EXTENSIONS  = {".txt", ".csv", ".xlsx", ".xls"}
DOWNLOADED_FOLDER    = BASE_DIR / "input_files"
INPUT_FOLDER         = BASE_DIR / "input_files"
OUTPUT_FOLDER        = BASE_DIR / "output_images"


def find_url_files() -> list[Path]:
    """
    Auto-discover all URL source files in the project folder.

    Picks up any .txt, .csv, .xlsx, or .xls file sitting next to main.py,
    but ignores non-URL text files by excluding known non-URL filenames.

    Returns:
        Sorted list of Path objects for each discovered URL file.
    """
    ignore = {"requirements.txt", "readme.txt", "readme.md"}
    return sorted([
        f for f in BASE_DIR.iterdir()
        if f.is_file()
        and f.suffix.lower() in URL_FILE_EXTENSIONS
        and f.name.lower() not in ignore
    ])


# ── CLI ───────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Image Utility — download images and convert file formats.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --format jpg
  python main.py --no-download
  python main.py --no-convert --format png
        """,
    )
    parser.add_argument(
        "--format",
        choices=["png", "jpg"],
        default="png",
        help="Output image format for conversions (default: png)",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Skip the URL download step",
    )
    parser.add_argument(
        "--no-convert",
        action="store_true",
        help="Skip the file conversion step",
    )
    parser.add_argument(
        "--convert-all",
        action="store_true",
        help="Also re-save .jpg/.png files in the target format",
    )
    return parser.parse_args()


# ── Helpers ───────────────────────────────────────────────────────────────────

def print_banner() -> None:
    """Print a decorative startup banner."""
    print("=" * 60)
    print("  IMAGE UTILITY")
    print("  • Download images from URLs")
    print("  • Convert PDF / image formats to PNG or JPG")
    print("=" * 60)
    print()


def print_section(title: str) -> None:
    """Print a clearly visible section header."""
    print()
    print(f"{'─' * 60}")
    print(f"  STEP: {title}")
    print(f"{'─' * 60}")


# ── Main pipeline ─────────────────────────────────────────────────────────────

def main() -> int:
    """
    Run the full Image Utility pipeline.

    Returns:
        0 on success, 1 if a fatal configuration error is detected.
    """
    args = parse_args()
    print_banner()

    total_start = time.perf_counter()

    # ── Step 1: Download images ───────────────────────────────────────────────
    if args.no_download:
        print("[INFO]  Download step skipped (--no-download).")
    else:
        print_section("Download images from URLs")

        url_files = find_url_files()

        if not url_files:
            print("[WARN]  No URL source files found.")
            print("        Add a .txt, .csv, or .xlsx file with URLs next to main.py.")
        else:
            print(f"[INFO]  Found {len(url_files)} URL source file(s):")
            for uf in url_files:
                print(f"          • {uf.name}")
            print()

            t0 = time.perf_counter()
            for uf in url_files:
                print(f"── Processing: {uf.name} {'─' * (40 - len(uf.name))}")
                download_images(
                    url_file=str(uf),
                    output_folder=str(DOWNLOADED_FOLDER),
                )
                print()
            elapsed = time.perf_counter() - t0
            print(f"[INFO]  Download step completed in {elapsed:.1f}s")

    # ── Step 2: Convert files in input_files/ ─────────────────────────────────
    if args.no_convert:
        print("\n[INFO]  Conversion step skipped (--no-convert).")
    else:
        print_section(f"Convert files in input_files/  →  {args.format.upper()}")

        if not INPUT_FOLDER.is_dir():
            INPUT_FOLDER.mkdir(parents=True, exist_ok=True)
            print(f"[INFO]  Created empty input folder: {INPUT_FOLDER}")
            print("        Place PDF or image files there and re-run to convert them.")
        else:
            t0 = time.perf_counter()
            process_folder(
                input_folder=str(INPUT_FOLDER),
                output_folder=str(OUTPUT_FOLDER),
                output_format=args.format,
                convert_passthrough=args.convert_all,
            )
            elapsed = time.perf_counter() - t0
            print(f"\n[INFO]  Conversion step completed in {elapsed:.1f}s")

            # ── Step 3: Validate output images ────────────────────────────────
            print_section("Validating output images")
            validate_output_folder(str(OUTPUT_FOLDER))

    # ── Done ──────────────────────────────────────────────────────────────────
    total_elapsed = time.perf_counter() - total_start
    print()
    print("=" * 60)
    print(f"  All done!  Total time: {total_elapsed:.1f}s")
    print(f"  Downloaded images : {DOWNLOADED_FOLDER}")
    print(f"  Converted images  : {OUTPUT_FOLDER}")
    print("=" * 60)

    return 0


if __name__ == "__main__":
    sys.exit(main())
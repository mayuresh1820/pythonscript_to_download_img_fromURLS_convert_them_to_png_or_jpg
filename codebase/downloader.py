"""
downloader.py
-------------
Module responsible for downloading images from a list of URLs.

Features:
  - Reads URLs from a text file (skips blank lines and comments)
  - Downloads each image into a specified output folder
  - Creates the output folder automatically if it doesn't exist
  - Handles invalid URLs, connection errors, and duplicate files
  - Prints clear progress logs for every operation
"""

import os
import csv
import time
import hashlib
import requests
import urllib3
from pathlib import Path
from urllib.parse import urlparse

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# openpyxl is optional — only needed for Excel (.xlsx) support
try:
    import openpyxl
    EXCEL_SUPPORT = True
except ImportError:
    EXCEL_SUPPORT = False

# ── Retry settings ────────────────────────────────────────────────────────────
MAX_RETRIES = 3          # number of retry attempts per URL
RETRY_DELAY = 2          # seconds to wait between retries (doubles each time)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _sanitize_filename(url: str) -> str:
    """
    Derive a safe filename from a URL.

    Takes the last path segment of the URL. If the segment has no recognised
    image extension, appends '.jpg' as a fallback.

    Args:
        url: The image URL.

    Returns:
        A filename string, e.g. 'photo.jpg'.
    """
    parsed = urlparse(url)
    # Use the last non-empty segment of the URL path as the filename
    filename = Path(parsed.path).name or "image"

    # Known image extensions — append .jpg if none found
    image_extensions = {".jpg", ".jpeg", ".png", ".gif", ".bmp",
                        ".tiff", ".tif", ".webp", ".svg"}
    if Path(filename).suffix.lower() not in image_extensions:
        filename += ".jpg"

    return filename


def _unique_path(folder: Path, filename: str) -> Path:
    """
    Return a path that does not yet exist in *folder*.

    If *filename* is already taken, a numeric suffix is added before the
    extension, e.g. 'image_1.jpg', 'image_2.jpg', ...

    Args:
        folder:   Target directory.
        filename: Desired filename.

    Returns:
        A Path object pointing to a free filename inside *folder*.
    """
    candidate = folder / filename
    if not candidate.exists():
        return candidate

    stem = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 1
    while True:
        candidate = folder / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def _file_hash(path: Path) -> str:
    """
    Compute the MD5 hash of a file's contents.

    Used to detect whether a downloaded file is a duplicate of one that was
    already saved in a previous run.

    Args:
        path: Path to the file.

    Returns:
        Hex MD5 digest string.
    """
    md5 = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            md5.update(chunk)
    return md5.hexdigest()


# ── URL readers ───────────────────────────────────────────────────────────────

def _read_urls_from_txt(path: Path) -> list[str]:
    """Read URLs from a plain .txt file — one URL per line, # = comment."""
    with open(path, "r", encoding="utf-8") as fh:
        lines = fh.readlines()
    return [
        line.strip()
        for line in lines
        if line.strip() and not line.strip().startswith("#")
    ]


def _read_urls_from_csv(path: Path) -> list[str]:
    """
    Read URLs from a CSV file.

    Scans every cell in every row and collects values that look like URLs
    (start with http:// or https://).  This means the URL column can be
    anywhere — no header name required.
    """
    urls = []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        for row in reader:
            for cell in row:
                cell = cell.strip()
                if cell.lower().startswith("http://") or cell.lower().startswith("https://"):
                    urls.append(cell)
    return urls


def _read_urls_from_excel(path: Path) -> list[str]:
    """
    Read URLs from an Excel (.xlsx) file.

    Scans every cell in every sheet and collects URL-like values.
    """
    if not EXCEL_SUPPORT:
        print("[ERROR] openpyxl is not installed — cannot read Excel files.")
        print("        Run: pip install openpyxl")
        return []

    urls = []
    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    for sheet in wb.worksheets:
        for row in sheet.iter_rows(values_only=True):
            for cell in row:
                if cell is None:
                    continue
                val = str(cell).strip()
                if val.lower().startswith("http://") or val.lower().startswith("https://"):
                    urls.append(val)
    wb.close()
    return urls


def _load_urls(url_file: Path) -> list[str]:
    """
    Load URLs from a .txt, .csv, or .xlsx file.

    Auto-detects the format from the file extension.

    Args:
        url_file: Path to the URL source file.

    Returns:
        List of URL strings.
    """
    ext = url_file.suffix.lower()
    if ext == ".csv":
        print(f"[INFO]  Reading URLs from CSV: {url_file.name}")
        return _read_urls_from_csv(url_file)
    elif ext in (".xlsx", ".xls"):
        print(f"[INFO]  Reading URLs from Excel: {url_file.name}")
        return _read_urls_from_excel(url_file)
    else:
        print(f"[INFO]  Reading URLs from text file: {url_file.name}")
        return _read_urls_from_txt(url_file)


# ── Public API ────────────────────────────────────────────────────────────────

def download_images(url_file: str, output_folder: str) -> None:
    """
    Download all images listed in *url_file* into *output_folder*.

    Workflow for each URL:
      1. Skip blank lines and comment lines (starting with '#').
      2. Validate the URL has a scheme and network location.
      3. Send an HTTP GET request with a browser-like User-Agent.
      4. Verify the response Content-Type is an image.
      5. Skip the download if an identical file (same MD5) already exists.
      6. Save the image with a sanitised, collision-free filename.

    Args:
        url_file:      Path to the text file containing one URL per line.
        output_folder: Directory where downloaded images will be saved.

    Returns:
        None.  All progress is printed to stdout.
    """
    url_path = Path(url_file)
    out_path = Path(output_folder)

    # ── Validate input file ──────────────────────────────────────────────────
    if not url_path.is_file():
        print(f"[ERROR] URL file not found: {url_file}")
        return

    # ── Ensure output directory exists ───────────────────────────────────────
    out_path.mkdir(parents=True, exist_ok=True)
    print(f"[INFO]  Output folder: {out_path.resolve()}")

    # ── Load URLs (txt / csv / xlsx auto-detected) ───────────────────────────
    urls = _load_urls(url_path)

    if not urls:
        print("[WARN]  No URLs found in the file.")
        return

    print(f"[INFO]  Found {len(urls)} URL(s) to download.\n")

    # ── Build a hash index of already-downloaded files ───────────────────────
    existing_hashes: set[str] = set()
    for existing_file in out_path.iterdir():
        if existing_file.is_file():
            try:
                existing_hashes.add(_file_hash(existing_file))
            except OSError:
                pass

    # ── Download loop ────────────────────────────────────────────────────────
    success_count = 0
    skip_count = 0
    error_count = 0
    failed_urls = []

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    })

    for idx, url in enumerate(urls, start=1):
        print(f"[{idx}/{len(urls)}] {url}")

        # ── Basic URL validation ─────────────────────────────────────────────
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            print(f"         [SKIP] Invalid URL — missing scheme or host.\n")
            error_count += 1
            failed_urls.append((url, "Invalid URL"))
            continue

        # ── HTTP request with retries ────────────────────────────────────────
        response = None
        last_error = None

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = session.get(url, timeout=30, stream=True, verify=False)
                response.raise_for_status()
                break  # success — exit retry loop
            except requests.exceptions.ConnectionError:
                last_error = "Could not connect to host"
            except requests.exceptions.Timeout:
                last_error = "Request timed out"
            except requests.exceptions.HTTPError as exc:
                last_error = f"HTTP {exc.response.status_code}"
                break  # HTTP errors won't fix themselves on retry
            except requests.exceptions.RequestException as exc:
                last_error = str(exc)
                break

            if attempt < MAX_RETRIES:
                wait = RETRY_DELAY * attempt
                print(f"         [RETRY {attempt}/{MAX_RETRIES}] {last_error} — retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"         [ERROR] {last_error} (failed after {MAX_RETRIES} attempts).\n")
                error_count += 1
                failed_urls.append((url, last_error))
                response = None

        if response is None:
            continue

        # ── Content-Type check ───────────────────────────────────────────────
        content_type = response.headers.get("Content-Type", "")
        allowed_types = ("image", "octet-stream", "application/pdf")
        if not any(t in content_type for t in allowed_types):
            print(f"         [SKIP] Unsupported Content-Type: {content_type}.\n")
            error_count += 1
            failed_urls.append((url, f"Unsupported Content-Type: {content_type}"))
            continue

        # ── Read content into memory ─────────────────────────────────────────
        try:
            content = response.content
        except Exception as exc:
            print(f"         [ERROR] Failed to read response body: {exc}\n")
            error_count += 1
            failed_urls.append((url, str(exc)))
            continue

        # ── Duplicate check ──────────────────────────────────────────────────
        content_hash = hashlib.md5(content).hexdigest()
        if content_hash in existing_hashes:
            print(f"         [SKIP] Duplicate — identical file already downloaded.\n")
            skip_count += 1
            failed_urls.append((url, "Duplicate content"))
            continue

        # ── Save file ────────────────────────────────────────────────────────
        filename = _sanitize_filename(url)
        save_path = _unique_path(out_path, filename)

        try:
            save_path.write_bytes(content)
            existing_hashes.add(content_hash)
            print(f"         [OK]   Saved → {save_path.name}\n")
            success_count += 1
        except OSError as exc:
            print(f"         [ERROR] Could not write file: {exc}\n")
            error_count += 1
            failed_urls.append((url, str(exc)))

    # ── Save failed URLs to file for easy retry ──────────────────────────────
    if failed_urls:
        failed_path = out_path.parent / "failed_urls.txt"
        with open(failed_path, "w", encoding="utf-8") as fh:
            fh.write("# Failed URLs — fix the issue then rename this to urls.txt to retry\n\n")
            for url, reason in failed_urls:
                fh.write(f"# REASON: {reason}\n{url}\n\n")
        print(f"\n[INFO]  {len(failed_urls)} failed URL(s) saved to: failed_urls.txt")
        print(f"        Rename it to urls.txt and re-run once the issue is resolved.")

    # ── Summary ──────────────────────────────────────────────────────────────
    print("─" * 60)
    print(f"Download complete.")
    print(f"  ✔  Downloaded : {success_count}")
    print(f"  ⊘  Skipped    : {skip_count}")
    print(f"  ✖  Errors     : {error_count}")
    print("─" * 60)
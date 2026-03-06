"""
converter.py
------------
Module responsible for converting files in a folder to .png or .jpg.

Supported input types:
  - PDF  → one output image per page
  - BMP, TIFF, TIF, WEBP, GIF (first frame), ICO, PPM, etc. → PNG or JPG

PDF conversion requires Poppler to be installed on the system:
  Windows: https://github.com/oschwartz10612/poppler-windows/releases
  macOS  : brew install poppler
  Linux  : sudo apt install poppler-utils
"""

import os
from pathlib import Path
from typing import Literal

from PIL import Image, UnidentifiedImageError

# pdf2image is optional — we catch the ImportError gracefully so the rest
# of the converter still works even if Poppler is not installed.
try:
    from pdf2image import convert_from_path
    from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False

# ── Constants ─────────────────────────────────────────────────────────────────

# Output format: change to "jpg" if you prefer JPEG output by default.
DEFAULT_FORMAT: Literal["png", "jpg"] = "png"

# Extensions treated as "convert-me" image files
CONVERTIBLE_IMAGE_EXTENSIONS: set[str] = {
    ".bmp", ".tiff", ".tif", ".webp", ".gif",
    ".ico", ".ppm", ".pgm", ".pbm", ".pcx",
}

# Extensions already in a preferred final format — still processed if asked
PASSTHROUGH_IMAGE_EXTENSIONS: set[str] = {".jpg", ".jpeg", ".png"}

PDF_EXTENSION = ".pdf"

# DPI used when rasterising PDF pages (higher = sharper but larger files)
PDF_DPI = 300


# ── Internal helpers ──────────────────────────────────────────────────────────

def _output_path(source: Path, output_folder: Path,
                 suffix: str, page: int | None = None) -> Path:
    """
    Build a collision-safe output path for a converted file.

    Args:
        source:        Original source file path.
        output_folder: Folder where the output will be saved.
        suffix:        Target extension, e.g. '.png'.
        page:          Page number for multi-page sources (PDF).  If given,
                       '_pageN' is appended to the stem.

    Returns:
        A Path inside *output_folder* that does not yet exist.
    """
    stem = source.stem
    if page is not None:
        stem = f"{stem}_page{page:03d}"

    candidate = output_folder / f"{stem}{suffix}"
    counter = 1
    while candidate.exists():
        candidate = output_folder / f"{stem}_{counter}{suffix}"
        counter += 1
    return candidate


def _pil_save(img: Image.Image, dest: Path, fmt: str) -> None:
    """
    Save a PIL Image to *dest*, handling RGBA → RGB conversion for JPEG.

    Args:
        img:  PIL Image object.
        dest: Destination file path.
        fmt:  PIL format string, e.g. 'PNG' or 'JPEG'.
    """
    if fmt == "JPEG" and img.mode in ("RGBA", "P", "LA"):
        # JPEG does not support transparency — composite onto white background
        background = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
        img = background
    elif fmt == "JPEG" and img.mode != "RGB":
        img = img.convert("RGB")

    img.save(dest, format=fmt)


# ── Public API ────────────────────────────────────────────────────────────────

def convert_pdf_to_images(
    pdf_path: str,
    output_folder: str,
    output_format: str = DEFAULT_FORMAT,
) -> None:
    """
    Convert every page of a PDF file to an image.

    Each page becomes a separate output file named
    '<pdf_stem>_pageNNN.<ext>'.

    Requires Poppler to be installed and on the system PATH.

    Args:
        pdf_path:      Path to the source PDF file.
        output_folder: Directory where page images will be saved.
        output_format: 'png' or 'jpg'.

    Returns:
        None.
    """
    if not PDF_SUPPORT:
        print("         [ERROR] pdf2image is not installed — PDF conversion skipped.")
        print("                 Run: pip install pdf2image")
        print("                 Also install Poppler: see README for instructions.\n")
        return 0

    pdf_path = Path(pdf_path)
    out_path = Path(output_folder)
    out_path.mkdir(parents=True, exist_ok=True)

    fmt_upper = "JPEG" if output_format.lower() in ("jpg", "jpeg") else "PNG"
    suffix = ".jpg" if fmt_upper == "JPEG" else ".png"

    print(f"   [PDF] {pdf_path.name}")

    try:
        pages = convert_from_path(str(pdf_path), dpi=PDF_DPI)
    except PDFInfoNotInstalledError:
        print("         [ERROR] Poppler not found on PATH.  "
              "Install Poppler and re-run.\n")
        return 0
    except PDFPageCountError as exc:
        print(f"         [ERROR] Could not read PDF page count: {exc}\n")
        return 0
    except Exception as exc:
        print(f"         [ERROR] Unexpected error reading PDF: {exc}\n")
        return 0

    for page_num, page_img in enumerate(pages, start=1):
        dest = _output_path(pdf_path, out_path, suffix, page=page_num)
        try:
            _pil_save(page_img, dest, fmt_upper)
            print(f"         [OK]   Page {page_num:3d} → {dest.name}")
        except OSError as exc:
            print(f"         [ERROR] Page {page_num}: {exc}")

    print(f"         Total pages: {len(pages)}\n")
    return len(pages)


def convert_image_format(
    image_path: str,
    output_folder: str,
    output_format: str = DEFAULT_FORMAT,
) -> None:
    """
    Convert a single image file to the target format.

    Works with any format PIL can open: BMP, TIFF, WebP, GIF (first frame),
    ICO, and many more.  Also accepts JPG/PNG if you want to re-save them.

    Args:
        image_path:    Path to the source image.
        output_folder: Directory where the converted image will be saved.
        output_format: 'png' or 'jpg'.

    Returns:
        None.
    """
    src = Path(image_path)
    out_path = Path(output_folder)
    out_path.mkdir(parents=True, exist_ok=True)

    fmt_upper = "JPEG" if output_format.lower() in ("jpg", "jpeg") else "PNG"
    suffix = ".jpg" if fmt_upper == "JPEG" else ".png"

    print(f"   [IMG] {src.name}")

    try:
        img = Image.open(src)
        # For animated GIFs / multi-frame images use the first frame
        img.seek(0)
        img = img.copy()
    except UnidentifiedImageError:
        print(f"         [SKIP] Cannot identify image format.\n")
        return
    except EOFError:
        # Some single-frame images raise EOFError on seek(0) — that's fine
        pass
    except Exception as exc:
        print(f"         [ERROR] Could not open image: {exc}\n")
        return

    dest = _output_path(src, out_path, suffix)

    try:
        _pil_save(img, dest, fmt_upper)
        print(f"         [OK]   Saved → {dest.name}\n")
    except OSError as exc:
        print(f"         [ERROR] Could not save file: {exc}\n")
    finally:
        img.close()


def validate_output_folder(output_folder: str) -> None:
    """
    Scan output_folder and move any corrupt/unreadable image files to a
    'junk' subfolder inside output_folder.

    An image is considered corrupt if PIL cannot open and verify it.

    Args:
        output_folder: Folder to scan and validate.

    Returns:
        None.
    """
    import shutil
    out_path = Path(output_folder)
    junk_path = out_path / "junk"

    valid_count = 0
    junk_count = 0

    all_files = [f for f in out_path.iterdir() if f.is_file()]

    if not all_files:
        print("[WARN]  No files found to validate.")
        return

    print(f"[INFO]  Validating {len(all_files)} output file(s)...\n")

    for file in sorted(all_files):
        ext = file.suffix.lower()

        # Only validate image files
        if ext not in {".jpg", ".jpeg", ".png", ".bmp", ".tiff",
                       ".tif", ".webp", ".gif"}:
            continue

        try:
            with Image.open(file) as img:
                img.verify()  # checks file integrity without fully decoding
            valid_count += 1
        except Exception:
            # File is corrupt — move to junk/
            junk_path.mkdir(parents=True, exist_ok=True)
            dest = junk_path / file.name
            shutil.move(str(file), str(dest))
            print(f"   [JUNK] {file.name} — corrupt, moved to junk/")
            junk_count += 1

    print("─" * 60)
    print("Validation complete.")
    print(f"  ✔  Valid files  : {valid_count}")
    print(f"  ✖  Junk files   : {junk_count}")
    if junk_count:
        print(f"  Junk folder     : {junk_path}")
    print("─" * 60)


def process_folder(
    input_folder: str,
    output_folder: str,
    output_format: str = DEFAULT_FORMAT,
    convert_passthrough: bool = False,
) -> None:
    """
    Scan *input_folder* and convert all supported files to *output_format*.

    Decision logic per file:
      - .pdf                              → convert_pdf_to_images()
      - CONVERTIBLE_IMAGE_EXTENSIONS      → convert_image_format()
      - PASSTHROUGH_IMAGE_EXTENSIONS      → convert_image_format() only when
                                            convert_passthrough=True
      - Everything else                   → skipped with a log message

    Args:
        input_folder:        Folder to scan for source files.
        output_folder:       Folder where converted files are written.
        output_format:       'png' or 'jpg' for the output images.
        convert_passthrough: If True, also re-save .jpg/.png files in the
                             target format (useful for normalising a batch).

    Returns:
        None.
    """
    in_path = Path(input_folder)
    out_path = Path(output_folder)

    if not in_path.is_dir():
        print(f"[ERROR] Input folder not found: {input_folder}")
        return

    out_path.mkdir(parents=True, exist_ok=True)

    # Collect all files (non-recursive — add rglob for sub-folders if needed)
    all_files = [f for f in in_path.iterdir() if f.is_file()]

    if not all_files:
        print(f"[WARN]  No files found in {input_folder}")
        return

    print(f"[INFO]  Found {len(all_files)} file(s) in {in_path.resolve()}\n")

    pdf_count = img_count = skip_count = 0
    total_pages = 0
    pdf_page_summary = []  # list of (filename, page_count)

    for file in sorted(all_files):
        ext = file.suffix.lower()

        if ext == PDF_EXTENSION:
            pages = convert_pdf_to_images(str(file), str(out_path), output_format)
            pdf_count += 1
            total_pages += pages
            pdf_page_summary.append((file.name, pages))

        elif ext in CONVERTIBLE_IMAGE_EXTENSIONS:
            convert_image_format(str(file), str(out_path), output_format)
            img_count += 1

        elif ext in PASSTHROUGH_IMAGE_EXTENSIONS:
            # Copy JPG/PNG directly — no conversion needed, YOLO supports both
            import shutil
            dest = out_path / file.name
            if not dest.exists():
                shutil.copy2(str(file), str(dest))
                print(f"   [CPY] {file.name} → copied as-is")
            else:
                print(f"   [--]  {file.name} — already exists in output, skipped.")
            img_count += 1

        else:
            print(f"   [--]  {file.name} — unsupported format, skipped.")
            skip_count += 1

    # ── Summary ──────────────────────────────────────────────────────────────
    print("─" * 60)
    print("Conversion complete.")
    print(f"  PDF files converted : {pdf_count}")
    if pdf_page_summary:
        print(f"  Total PDF pages     : {total_pages}")
        print(f"  Pages per PDF:")
        for pdf_name, pages in pdf_page_summary:
            print(f"      {pdf_name:<40} {pages} page(s)")
    print(f"  Images processed    : {img_count}")
    print(f"  Files skipped       : {skip_count}")
    print(f"  Total output images : {total_pages + img_count}")
    print("─" * 60)
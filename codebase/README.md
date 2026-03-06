# Image Utility

A Python utility that:
1. **Downloads images** from a list of URLs.
2. **Converts** PDF files and other image formats (BMP, TIFF, WebP, GIF, …) to `.png` or `.jpg`.

---

## Project Architecture

```
image_utility/
│
├── main.py               # Entry point — orchestrates download + conversion
├── downloader.py         # Downloads images from URLs listed in urls.txt
├── converter.py          # Converts PDFs and images to PNG/JPG
├── urls.txt              # One URL per line (# comments supported)
│
├── input_files/          # ← Place PDFs and images HERE to convert them
├── downloaded_images/    # Auto-created — holds URL-downloaded images
└── output_images/        # Auto-created — holds all converted output files
```

### File Responsibilities

| File | Purpose |
|------|---------|
| `main.py` | CLI entry point; runs download then conversion pipeline |
| `downloader.py` | Reads `urls.txt`, downloads each image, skips duplicates |
| `converter.py` | Converts PDFs (page-by-page) and images to target format |
| `urls.txt` | Plain-text list of image URLs, one per line |
| `input_files/` | Drop PDFs / BMP / TIFF / WebP / GIF files here |
| `downloaded_images/` | Downloaded images land here |
| `output_images/` | All converted output files land here |

---

## Requirements

- Python 3.10 or later
- [Poppler](https://poppler.freedesktop.org/) (only needed for PDF conversion)

### Install Python dependencies

```bash
pip install -r requirements.txt
```

### Install Poppler (for PDF conversion)

**Windows**
1. Download the latest Windows build from  
   https://github.com/oschwartz10612/poppler-windows/releases
2. Extract the archive to a folder, e.g. `C:\poppler`.
3. Add `C:\poppler\Library\bin` to your system `PATH`:  
   *System Properties → Environment Variables → Path → New*
4. Open a **new** terminal and verify: `pdftoppm -v`

**macOS**
```bash
brew install poppler
```

**Ubuntu / Debian Linux**
```bash
sudo apt-get install -y poppler-utils
```

---

## Usage

### Basic run (PNG output, default)
```bash
python main.py
```

### Output JPEG instead of PNG
```bash
python main.py --format jpg
```

### Skip the download step
```bash
python main.py --no-download
```

### Skip the conversion step
```bash
python main.py --no-convert
```

### Also re-save existing .jpg/.png files
```bash
python main.py --convert-all
```

### Help
```bash
python main.py --help
```

---

## How It Works

### Download step
1. Reads URLs from `urls.txt` (blank lines and `#` comments ignored).
2. Sends an HTTP GET request for each URL.
3. Verifies the response is an image (`Content-Type: image/*`).
4. Skips exact duplicates (MD5 comparison against already-saved files).
5. Saves with a sanitised, collision-safe filename in `downloaded_images/`.

### Conversion step
1. Scans every file in `input_files/`.
2. **PDF** → each page is rasterised at 150 DPI and saved as  
   `<name>_page001.png`, `<name>_page002.png`, …
3. **BMP / TIFF / WebP / GIF / ICO / PPM / …** → converted and saved.
4. **JPG / PNG** → skipped by default (use `--convert-all` to include them).
5. All output lands in `output_images/`.

---

## Example `urls.txt`

```text
# Wikimedia test images
https://upload.wikimedia.org/wikipedia/commons/thumb/4/47/PNG_transparency_demonstration_1.png/240px-PNG_transparency_demonstration_1.png
https://upload.wikimedia.org/wikipedia/commons/thumb/3/3f/Bikesgray.jpg/320px-Bikesgray.jpg
```

---

## Folder State After a Full Run

```
image_utility/
│
├── main.py
├── downloader.py
├── converter.py
├── requirements.txt
├── README.md
├── urls.txt
│
├── input_files/
│   ├── report.pdf
│   ├── photo.bmp
│   └── scan.tiff
│
├── downloaded_images/
│   ├── 240px-PNG_transparency_demonstration_1.png
│   └── 320px-Bikesgray.jpg
│
└── output_images/
    ├── report_page001.png
    ├── report_page002.png
    ├── photo.png
    └── scan.png
```

---

## Supported Input Formats

| Format | Extension(s) | Notes |
|--------|-------------|-------|
| PDF | `.pdf` | Requires Poppler |
| BMP | `.bmp` | |
| TIFF | `.tiff`, `.tif` | Multi-page: first frame only |
| WebP | `.webp` | |
| GIF | `.gif` | First frame only |
| ICO | `.ico` | |
| PPM/PGM/PBM | `.ppm`, `.pgm`, `.pbm` | |
| PCX | `.pcx` | |
| JPEG | `.jpg`, `.jpeg` | Only with `--convert-all` |
| PNG | `.png` | Only with `--convert-all` |

---

## Error Handling

| Situation | Behaviour |
|-----------|-----------|
| URL file missing | Warning printed, download step skipped |
| Invalid URL | Logged as error, next URL tried |
| HTTP error (4xx/5xx) | Logged with status code, skipped |
| Connection timeout | Logged, skipped |
| Duplicate file | Detected by MD5 hash, skipped |
| Unreadable image | Logged, skipped |
| Poppler not installed | Clear error message, PDF skipped |
| RGBA → JPEG | Auto-composited onto white background |

---

## License

MIT — free to use and modify.

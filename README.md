# PDF Image Analyzer

A local web application that analyzes PDF files for embedded images and extracts them as PNG, JPEG, or JPG—with optional per-file size limits and automatic compression.

Runs entirely on your machine. No cloud upload required.

## Features

- **Analyze PDFs** — detect embedded images with metadata (page, dimensions, format, colorspace, size)
- **Extract images** — export selected or all images
- **Output formats** — PNG, JPEG, or JPG
- **Size limits** — optional 5 MB or 10 MB cap per extracted file
- **Automatic compression** — reduces JPEG quality and/or resizes images that exceed the chosen limit
- **Batch download** — individual files or a ZIP archive

## Tech stack

| Layer      | Technology                          |
| ---------- | ----------------------------------- |
| Backend    | Python, FastAPI, Uvicorn            |
| PDF engine | PyMuPDF                             |
| Images     | Pillow                              |
| Frontend   | HTML, CSS, JavaScript (static)      |

## Project structure

```
pdf-image-analyzer/
├── app.py              # FastAPI server and API routes
├── pdf_images.py       # PDF analysis, extraction, compression
├── requirements.txt    # Python dependencies
├── run.bat             # Windows helper to start the server
├── static/
│   ├── index.html      # Web UI
│   ├── style.css
│   └── app.js
└── data/               # Created at runtime (gitignored)
    ├── uploads/        # Uploaded PDFs (per session)
    └── extracted/      # Extracted images and ZIP files
```

## Requirements

- Python 3.10 or newer
- pip

## Installation

Clone the repository and create a virtual environment:

```bash
git clone https://github.com/YOUR_USERNAME/pdf-image-analyzer.git
cd pdf-image-analyzer
python -m venv .venv
```

**Windows (PowerShell)**

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Windows (Command Prompt)**

```cmd
.venv\Scripts\activate.bat
pip install -r requirements.txt
```

**macOS / Linux**

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

If PowerShell blocks script activation, use `activate.bat` or run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Usage

Start the server:

```bash
python app.py
```

Open in a browser:

```
http://127.0.0.1:8000
```

### Workflow

1. Upload or drag-and-drop a PDF file.
2. Click **Analyze PDF** to list embedded images.
3. Select images (or use **Extract all**).
4. Choose export format (**PNG**, **JPEG**, **JPG**) and **Max file size** (**5 MB**, **10 MB**, or **No limit**).
5. Click **Extract** and download files or the ZIP.

### API endpoints

| Method | Path | Description |
| ------ | ---- | ----------- |
| `GET`  | `/` | Web UI |
| `POST` | `/api/analyze` | Upload PDF, return image metadata |
| `POST` | `/api/extract` | Extract images (form: `session_id`, `format`, `max_size`, optional `image_ids`) |
| `GET`  | `/api/download/{session_id}/{filename}` | Download extracted file or ZIP |

## Compression behavior

When a **max file size** is set and an image exceeds it:

1. JPEG quality is lowered step by step (JPEG/JPG export).
2. Image dimensions are reduced if quality alone is not enough (all formats).

Images already under the limit in the target format are left unchanged. **JPEG/JPG** typically yields smaller files than **PNG** for large photos.

## Notes

- Detects **embedded** images inside the PDF, not full-page renders.
- Scanned PDFs often contain one large image per page—that is expected.
- Upload sessions are stored in memory; restart the server or re-upload if a session expires.

## Git ignore

The following paths and patterns are excluded from version control (see `.gitignore`):

| Pattern / path | Reason |
| -------------- | ------ |
| `venv/` | Python virtual environment |
| `data/` | Runtime uploads and extracted files (may contain user PDFs and images) |
| `__pycache__/` | Python bytecode cache |
| `*.pyc` | Compiled Python files |
| `.env` | Local environment variables and secrets |

Do not commit virtual environments, uploaded PDFs, or extracted images. The `data/` directory is created automatically when the app runs.

If you use a `.venv` folder instead of `venv/`, add `.venv/` to `.gitignore` locally or rename your environment folder to match the existing rule.

## License

Specify your license here (e.g. MIT). Add a `LICENSE` file in the repository root when you choose one.

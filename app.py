"""PDF Image Analyzer — local web app."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from pdf_images import MaxSizeOption, OutputFormat, analyze_pdf, build_zip, extract_images

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "data" / "uploads"
EXTRACT_DIR = BASE_DIR / "data" / "extracted"
STATIC_DIR = BASE_DIR / "static"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

# session_id -> { pdf_path, extract_dir }
_sessions: dict[str, dict] = {}

app = FastAPI(title="PDF Image Analyzer")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _save_upload(file: UploadFile) -> tuple[str, Path]:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a PDF file (.pdf)")

    session_id = uuid.uuid4().hex
    session_dir = UPLOAD_DIR / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = session_dir / "document.pdf"

    with pdf_path.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    _sessions[session_id] = {
        "pdf_path": pdf_path,
        "extract_dir": EXTRACT_DIR / session_id,
    }
    return session_id, pdf_path


@app.get("/", response_class=HTMLResponse)
async def index():
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.post("/api/analyze")
async def api_analyze(file: UploadFile = File(...)):
    session_id, pdf_path = _save_upload(file)
    try:
        result = analyze_pdf(pdf_path)
    except Exception as e:
        raise HTTPException(400, f"Could not read PDF: {e}") from e

    result["session_id"] = session_id
    result["filename"] = file.filename
    return result


@app.post("/api/extract")
async def api_extract(
    session_id: str = Form(...),
    format: OutputFormat = Form("png"),
    max_size: MaxSizeOption = Form("none"),
    image_ids: str = Form(""),
):
    if format not in ("png", "jpeg", "jpg"):
        raise HTTPException(400, "Format must be png, jpeg, or jpg")
    if max_size not in ("none", "5", "10"):
        raise HTTPException(400, "max_size must be none, 5, or 10")

    session = _sessions.get(session_id)
    if not session:
        raise HTTPException(404, "Session expired. Upload the PDF again.")

    pdf_path: Path = session["pdf_path"]
    if not pdf_path.exists():
        raise HTTPException(404, "PDF not found. Upload again.")

    ids: list[int] | None = None
    if image_ids.strip():
        try:
            ids = [int(x.strip()) for x in image_ids.split(",") if x.strip()]
        except ValueError:
            raise HTTPException(400, "Invalid image_ids") from None

    out_dir: Path = session["extract_dir"]
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        extracted = extract_images(pdf_path, out_dir, format, ids, max_size)
    except Exception as e:
        raise HTTPException(500, f"Extraction failed: {e}") from e

    if not extracted:
        return {
            "session_id": session_id,
            "count": 0,
            "images": [],
            "zip_url": None,
            "message": "No images found to extract.",
        }

    zip_path = out_dir / "extracted_images.zip"
    build_zip([out_dir / item["filename"] for item in extracted], zip_path)

    compressed_count = sum(1 for item in extracted if item.get("compressed"))

    return {
        "session_id": session_id,
        "count": len(extracted),
        "format": format,
        "max_size_mb": max_size,
        "compressed_count": compressed_count,
        "images": [
            {
                "id": item["id"],
                "page": item["page"],
                "filename": item["filename"],
                "size_bytes": item["size_bytes"],
                "original_size_bytes": item.get("original_size_bytes"),
                "compressed": item.get("compressed", False),
                "url": f"/api/download/{session_id}/{item['filename']}",
            }
            for item in extracted
        ],
        "zip_url": f"/api/download/{session_id}/extracted_images.zip",
    }


@app.get("/api/download/{session_id}/{filename}")
async def api_download(session_id: str, filename: str):
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(400, "Invalid filename")

    session = _sessions.get(session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    path = session["extract_dir"] / filename
    if not path.exists():
        raise HTTPException(404, "File not found")

    media = "application/zip" if filename.endswith(".zip") else "image/png"
    if filename.lower().endswith((".jpg", ".jpeg")):
        media = "image/jpeg"

    return FileResponse(path, media_type=media, filename=filename)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)

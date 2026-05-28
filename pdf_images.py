"""PDF image detection and extraction using PyMuPDF."""

from __future__ import annotations

import io
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

import fitz
from PIL import Image

OutputFormat = Literal["png", "jpeg", "jpg"]
MaxSizeOption = Literal["none", "5", "10"]

MB = 1024 * 1024
MAX_SIZE_BYTES: dict[str, int] = {
    "5": 5 * MB,
    "10": 10 * MB,
}


@dataclass
class ImageInfo:
    id: int
    page: int
    index_on_page: int
    width: int
    height: int
    colorspace: str
    bits_per_component: int
    detected_format: str
    size_bytes: int
    xref: int


def analyze_pdf(pdf_path: Path) -> dict:
    doc = fitz.open(pdf_path)
    images: list[ImageInfo] = []
    image_id = 0
    page_count = len(doc)

    try:
        for page_num in range(page_count):
            page = doc[page_num]
            for index_on_page, img in enumerate(page.get_images(full=True)):
                xref = img[0]
                try:
                    base = doc.extract_image(xref)
                except Exception:
                    continue

                image_id += 1
                images.append(
                    ImageInfo(
                        id=image_id,
                        page=page_num + 1,
                        index_on_page=index_on_page + 1,
                        width=base.get("width", 0),
                        height=base.get("height", 0),
                        colorspace=str(base.get("colorspace", "unknown")),
                        bits_per_component=base.get("bpc", 0),
                        detected_format=base.get("ext", "unknown"),
                        size_bytes=len(base.get("image", b"")),
                        xref=xref,
                    )
                )
    finally:
        doc.close()

    return {
        "page_count": page_count,
        "image_count": len(images),
        "images": [asdict(img) for img in images],
    }


def _load_image(raw: bytes) -> Image.Image:
    return Image.open(io.BytesIO(raw))


def _encode_image(
    img: Image.Image,
    out_fmt: OutputFormat,
    *,
    quality: int = 92,
    scale: float = 1.0,
) -> bytes:
    work = img
    if scale < 1.0:
        w, h = img.size
        work = img.resize(
            (max(1, int(w * scale)), max(1, int(h * scale))),
            Image.Resampling.LANCZOS,
        )

    is_jpeg = out_fmt in ("jpeg", "jpg")
    if is_jpeg and work.mode in ("RGBA", "P", "LA"):
        work = work.convert("RGB")

    buf = io.BytesIO()
    if is_jpeg:
        work.save(buf, format="JPEG", quality=quality, optimize=True)
    else:
        work.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def _compress_to_max(img: Image.Image, out_fmt: OutputFormat, max_bytes: int) -> tuple[bytes, str]:
    ext = "jpg" if out_fmt == "jpg" else out_fmt
    quality = 92
    scale = 1.0
    best: bytes | None = None

    for _ in range(40):
        data = _encode_image(img, out_fmt, quality=quality, scale=scale)
        best = data
        if len(data) <= max_bytes:
            return data, ext

        if out_fmt in ("jpeg", "jpg") and quality > 30:
            quality -= 8
        elif scale > 0.2:
            scale *= 0.82
            quality = 88
        else:
            break

    return best or data, ext


def _convert_image(
    raw: bytes,
    src_ext: str,
    out_fmt: OutputFormat,
    max_bytes: int | None = None,
) -> tuple[bytes, str, bool]:
    ext = "jpg" if out_fmt == "jpg" else out_fmt
    img = _load_image(raw)

    if max_bytes is None:
        fmt = "jpeg" if out_fmt == "jpg" else out_fmt
        if src_ext.lower() in (fmt, ext) and fmt != "jpeg":
            return raw, ext, False
        if src_ext.lower() in ("jpeg", "jpg") and fmt == "jpeg":
            return raw, ext, False

    fmt = "jpeg" if out_fmt == "jpg" else out_fmt
    same_format = src_ext.lower() in (fmt, ext) or (
        fmt == "jpeg" and src_ext.lower() in ("jpeg", "jpg")
    )
    if same_format and len(raw) <= max_bytes:
        return raw, ext, False

    if max_bytes is not None and len(raw) > max_bytes:
        compressed, ext = _compress_to_max(img, out_fmt, max_bytes)
        return compressed, ext, True

    data = _encode_image(img, out_fmt)
    if max_bytes is not None and len(data) > max_bytes:
        compressed, ext = _compress_to_max(img, out_fmt, max_bytes)
        return compressed, ext, True

    return data, ext, False


def extract_images(
    pdf_path: Path,
    output_dir: Path,
    output_format: OutputFormat = "png",
    image_ids: list[int] | None = None,
    max_size_mb: MaxSizeOption = "none",
) -> list[dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = MAX_SIZE_BYTES.get(max_size_mb)
    doc = fitz.open(pdf_path)
    extracted: list[dict] = []
    image_id = 0
    id_filter = set(image_ids) if image_ids else None

    try:
        for page_num in range(len(doc)):
            page = doc[page_num]
            for index_on_page, img in enumerate(page.get_images(full=True)):
                xref = img[0]
                try:
                    base = doc.extract_image(xref)
                except Exception:
                    continue

                image_id += 1
                if id_filter is not None and image_id not in id_filter:
                    continue

                raw = base["image"]
                src_ext = base.get("ext", "png")
                original_size = len(raw)
                converted, ext, compressed = _convert_image(
                    raw, src_ext, output_format, max_bytes
                )

                filename = f"page{page_num + 1:03d}_img{index_on_page + 1:02d}.{ext}"
                out_path = output_dir / filename
                out_path.write_bytes(converted)

                extracted.append(
                    {
                        "id": image_id,
                        "page": page_num + 1,
                        "filename": filename,
                        "path": str(out_path),
                        "format": ext,
                        "size_bytes": len(converted),
                        "original_size_bytes": original_size,
                        "compressed": compressed,
                    }
                )
    finally:
        doc.close()

    return extracted


def build_zip(files: list[Path], zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            if f.exists():
                zf.write(f, arcname=f.name)
    return zip_path

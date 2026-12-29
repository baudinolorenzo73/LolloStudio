from __future__ import annotations

import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.table import Table
from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


@contextmanager
def new_output(destination: Path):
    """Publish a complete file and leave an existing destination intact."""
    if destination.exists():
        raise FileExistsError("Il file esiste già. Scegli un nome diverso.")
    fd, filename = tempfile.mkstemp(prefix=".lolloconvert-", suffix=".tmp", dir=destination.parent)
    os.close(fd)
    temporary = Path(filename)
    try:
        yield temporary
        if os.name == "nt":
            temporary.rename(destination)
        else:
            os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def page_numbers(spec: str, total: int) -> list[int]:
    if not spec.strip():
        return list(range(total))
    pages = []
    for part in spec.split(","):
        match = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", part)
        if not match:
            raise ValueError("Indica le pagine con un formato come 1,3-5,8.")
        start, end = int(match[1]), int(match[2] or match[1])
        if not 1 <= start <= end <= total:
            raise ValueError(f"Intervallo fuori limite. Il PDF contiene {total} pagine.")
        pages.extend(range(start - 1, end))
    return list(dict.fromkeys(pages))


def read_pdf(path: Path) -> PdfReader:
    reader = PdfReader(path)
    if reader.is_encrypted:
        raise ValueError(f"Il PDF è protetto da password: {path.name}")
    return reader


def process_pdf(operation: str, sources: list[Path], destination: Path, spec: str, angle: int) -> None:
    readers = [read_pdf(path) for path in sources]
    if operation == "merge":
        writer = PdfWriter()
        for reader in readers:
            writer.append(reader, import_outline=False)
    else:
        reader = readers[0]
        if operation == "extract" and not spec.strip():
            raise ValueError("Indica le pagine da estrarre, per esempio 1,3-5.")
        pages = page_numbers(spec, len(reader.pages))
        if operation == "text":
            text = "\n\n".join(reader.pages[i].extract_text() or "" for i in pages).strip()
            if not text:
                raise ValueError("Il PDF non contiene testo estraibile. Per le scansioni serve OCR.")
            with new_output(destination) as temporary:
                temporary.write_text(text + "\n", encoding="utf-8")
            return
        if operation == "extract":
            writer = PdfWriter()
            writer.append(reader, pages=pages, import_outline=False)
        else:
            if angle not in (90, 180, 270):
                raise ValueError("Scegli una rotazione di 90°, 180° o 270°.")
            writer = PdfWriter(clone_from=reader)
            for i in pages:
                writer.pages[i].rotate(angle)
    if not writer.pages:
        raise ValueError("Nessuna pagina disponibile.")
    with new_output(destination) as temporary:
        writer.write(temporary)


def images_to_pdf(sources: list[Path], destination: Path) -> None:
    with new_output(destination) as temporary:
        pdf = canvas.Canvas(str(temporary), pagesize=A4)
        for path in sources:
            with Image.open(path) as source:
                image = ImageOps.exif_transpose(source).convert("RGBA")
                image.thumbnail((2400, 2400), Image.Resampling.LANCZOS)
                matte = Image.new("RGB", image.size, "white")
                matte.paste(image, mask=image.getchannel("A"))
                page_width, page_height = A4 if matte.width <= matte.height else A4[::-1]
                pdf.setPageSize((page_width, page_height))
                scale = min((page_width - 48) / matte.width, (page_height - 48) / matte.height)
                width, height = matte.width * scale, matte.height * scale
                pdf.drawImage(ImageReader(matte), (page_width - width) / 2, (page_height - height) / 2,
                              width=width, height=height)
                pdf.showPage()
        pdf.save()


def document_lines(source: Path) -> list[str]:
    if source.suffix.lower() == ".txt":
        raw = source.read_bytes()
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            return raw.decode("utf-16").splitlines()
        try:
            return raw.decode("utf-8-sig").splitlines()
        except UnicodeDecodeError:
            return raw.decode("cp1252").splitlines()
    lines = []
    for block in Document(source).iter_inner_content():
        if isinstance(block, Table):
            lines.extend("  |  ".join(cell.text for cell in row.cells) for row in block.rows)
        else:
            lines.append(block.text)
    return lines


def document_to_pdf(source: Path, destination: Path) -> None:
    lines = document_lines(source)
    if not any(line.strip() for line in lines):
        raise ValueError("Il documento non contiene testo convertibile.")
    font = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf"
    font_name = "Helvetica"
    if font.is_file():
        font_name = "LolloArial"
        if font_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(font_name, str(font)))
    style = ParagraphStyle("Documento", fontName=font_name, fontSize=11, leading=16, spaceAfter=5)
    story = [
        Paragraph(escape(line.expandtabs(4)).replace("\n", "<br/>"), style) if line.strip() else Spacer(1, 8)
        for line in lines
    ]
    with new_output(destination) as temporary:
        SimpleDocTemplate(str(temporary), pagesize=A4, title=source.stem, author="LolloConvert").build(story)


def convert(operation: str, sources: list[Path], destination: Path, pages: str = "", angle: int = 90) -> None:
    allowed = {
        "merge": {".pdf"}, "extract": {".pdf"}, "rotate": {".pdf"}, "text": {".pdf"},
        "images": {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"},
        "document": {".txt", ".docx"},
    }
    if operation not in allowed:
        raise ValueError("Operazione non riconosciuta.")
    if not sources or (operation == "merge" and len(sources) < 2):
        raise ValueError("Seleziona almeno due PDF." if operation == "merge" else "Seleziona un file.")
    if operation not in ("merge", "images") and len(sources) != 1:
        raise ValueError("Questa operazione richiede un solo file.")
    if any(not path.is_file() or path.suffix.lower() not in allowed[operation] for path in sources):
        raise ValueError("Uno dei file di origine manca o ha un formato non supportato.")
    suffix = ".txt" if operation == "text" else ".pdf"
    if destination.suffix.lower() != suffix:
        raise ValueError(f"Il file di destinazione deve terminare con {suffix}.")
    if operation == "images":
        images_to_pdf(sources, destination)
    elif operation == "document":
        document_to_pdf(sources[0], destination)
    else:
        process_pdf(operation, sources, destination, pages, angle)

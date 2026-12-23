
from io import BytesIO
from pypdf import PdfReader
from pypdf.errors import PdfReadError


def extract_pdf_text(file_bytes: bytes):
    try:
        reader = PdfReader(BytesIO(file_bytes))
    except (PdfReadError, EOFError, ValueError) as error:
        raise ValueError("This file could not be read as a PDF.") from error

    if reader.is_encrypted:
        raise ValueError("Password-protected PDFs are not supported.")

    try:
        page_count = len(reader.pages)
    except (PdfReadError, EOFError, ValueError) as error:
        raise ValueError("This PDF could not be read completely.") from error

    if page_count == 0:
        raise ValueError("The PDF has no pages.")

    try:
        extracted_pages = [
            page.extract_text() or "" for page in reader.pages
        ]
    except (PdfReadError, EOFError, ValueError) as error:
        raise ValueError("This PDF could not be read completely.") from error

    text = "\n\n".join(extracted_pages).strip()

    if not text:
        raise ValueError(
            "No readable text found. This may be a scanned PDF."
        )

    return text, len(reader.pages)


def chunk_text(text: str, chunk_size=6000, overlap=500):
    if chunk_size <= 0 or overlap < 0 or chunk_size <= overlap:
        raise ValueError("Chunk size must be larger than overlap.")

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])

        if end == len(text):
            break

        start = end - overlap

    return chunks

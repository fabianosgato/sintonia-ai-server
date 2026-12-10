import os
import pypdf
import mammoth
import pytesseract
from PIL import Image
from pathlib import Path
import logging
import asyncio

logger = logging.getLogger(__name__)


async def extract_text(file_path: str, mime_type: str) -> str:
    """Extract text from various file types."""
    path = Path(file_path)
    ext = path.suffix.lower()

    try:
        # Run CPU-intensive operations in thread pool
        loop = asyncio.get_event_loop()

        # PDF
        if mime_type == "application/pdf" or ext == ".pdf":
            def extract_pdf():
                with open(file_path, "rb") as f:
                    reader = pypdf.PdfReader(f)
                    text = ""
                    for page in reader.pages:
                        text += page.extract_text() or ""
                    return text
            return await loop.run_in_executor(None, extract_pdf)

        # DOCX
        if mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document" or ext == ".docx":
            def extract_docx():
                result = mammoth.extract_raw_text(file_path)
                return result.value or ""
            return await loop.run_in_executor(None, extract_docx)

        # DOC (legacy)
        if mime_type == "application/msword" or ext == ".doc":
            try:
                def extract_doc():
                    result = mammoth.extract_raw_text(file_path)
                    return result.value or ""
                return await loop.run_in_executor(None, extract_doc)
            except Exception:
                return "[Arquivo .doc legado - não foi possível extrair texto automaticamente. Converta para .docx ou PDF.]"

        # Images (OCR)
        if mime_type.startswith("image/") or ext in [".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff"]:
            try:
                def extract_ocr():
                    image = Image.open(file_path)
                    return pytesseract.image_to_string(image, lang="por")
                text = await loop.run_in_executor(None, extract_ocr)
                return text or "[OCR não encontrou texto na imagem]"
            except Exception as e:
                logger.error(f"OCR error: {e}")
                return "[Erro ao processar imagem com OCR]"

        # Text files
        def extract_text_file():
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        return await loop.run_in_executor(None, extract_text_file)

    except Exception as e:
        logger.error(f"Extract text error: {e}")
        return f"[Erro ao extrair texto: {str(e)}]"
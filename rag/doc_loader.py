import os
import io
import re
from typing import Dict, Any, Optional, List

try:
    import pypdf
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

try:
    from PIL import Image
    import pytesseract
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

from core.schema import RAGDocument

class MultimodalDocLoader:
    """Extracts text content from uploaded PDF documents and image files for RAG consumption."""

    @staticmethod
    def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """Split text into sliding-window chunks based on word count with overlap."""
        words = re.split(r'\s+', text.strip())
        words = [w for w in words if w]
        if not words:
            return []
        if len(words) <= chunk_size:
            return [' '.join(words)]

        chunks = []
        step = max(1, chunk_size - overlap)
        for i in range(0, len(words), step):
            chunk_words = words[i:i + chunk_size]
            if chunk_words:
                chunks.append(' '.join(chunk_words))
            if i + chunk_size >= len(words):
                break
        return chunks

    @staticmethod
    def extract_text_from_pdf(file_bytes: bytes, filename: str) -> RAGDocument:
        extracted_text = ""
        page_count = 0
        
        if HAS_PYPDF:
            try:
                reader = pypdf.PdfReader(io.BytesIO(file_bytes))
                page_count = len(reader.pages)
                pages_text = []
                for idx, page in enumerate(reader.pages):
                    txt = page.extract_text() or ""
                    if txt.strip():
                        pages_text.append(f"--- Page {idx+1} ---\n{txt}")
                extracted_text = "\n\n".join(pages_text)
            except Exception as e:
                extracted_text = f"[PDF Extraction Error: {str(e)}]"
        else:
            extracted_text = "[pypdf library unavailable for PDF extraction]"

        doc_id = f"doc_pdf_{hash(filename) & 0xFFFFFFF}"
        return RAGDocument(
            doc_id=doc_id,
            title=filename,
            doc_type="PDF_UPLOAD",
            content=extracted_text if extracted_text.strip() else f"[No readable text found in PDF {filename}]",
            metadata={"pages": page_count, "filename": filename, "size_bytes": len(file_bytes)}
        )

    @staticmethod
    def extract_text_from_image(file_bytes: bytes, filename: str) -> RAGDocument:
        extracted_text = ""
        width, height = 0, 0
        
        if HAS_OCR:
            try:
                image = Image.open(io.BytesIO(file_bytes))
                width, height = image.size
                if image.mode not in ("L", "RGB"):
                    image = image.convert("RGB")
                extracted_text = pytesseract.image_to_string(image)
            except Exception as e:
                extracted_text = f"[OCR Image Extraction Error: {str(e)}]"
        else:
            extracted_text = "[tesseract / PIL unavailable for image OCR]"

        doc_id = f"doc_img_{hash(filename) & 0xFFFFFFF}"
        return RAGDocument(
            doc_id=doc_id,
            title=filename,
            doc_type="IMAGE_UPLOAD",
            content=extracted_text.strip() if extracted_text.strip() else f"[No text detected in image {filename}]",
            metadata={"dimensions": f"{width}x{height}", "filename": filename, "size_bytes": len(file_bytes)}
        )
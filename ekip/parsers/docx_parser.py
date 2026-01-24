"""DOCX parser implementation using python-docx."""

from pathlib import Path
from typing import List

try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None

from .base import BaseParser
from ..models.document import DocumentBlock


class DOCXParser(BaseParser):
    """
    Parser for DOCX (Microsoft Word) documents.

    Extracts paragraphs with style information to detect headings and lists.
    """

    def __init__(self, source_level: str = "Unknown"):
        super().__init__(source_level)
        if DocxDocument is None:
            raise ImportError(
                "python-docx is required for DOCX parsing. "
                "Install it with: pip install python-docx"
            )

    def parse(self, file_path: Path) -> List[DocumentBlock]:
        """
        Parse DOCX document.

        Args:
            file_path: Path to DOCX file

        Returns:
            List of DocumentBlock objects

        Raises:
            FileNotFoundError: If DOCX file doesn't exist
        """
        if not file_path.exists():
            raise FileNotFoundError(f"DOCX file not found: {file_path}")

        doc = DocxDocument(str(file_path))
        blocks = []

        for para_idx, paragraph in enumerate(doc.paragraphs):
            text = paragraph.text.strip()
            if not text:
                continue

            structure = {}

            # Detect heading from style
            if paragraph.style.name.startswith("Heading"):
                try:
                    level = int(paragraph.style.name.split()[-1])
                    structure["heading_level"] = level
                except (ValueError, IndexError):
                    structure["heading_level"] = None
            else:
                # Try to detect heading from text
                is_heading, level = self._is_heading(text)
                structure["heading_level"] = level if is_heading else None

            # Detect list items
            is_list, list_type = self._detect_list_marker(text)
            if is_list or paragraph.style.name.startswith("List"):
                structure["list_marker"] = list_type if is_list else "unordered"
            else:
                structure["list_marker"] = None

            # Note: DOCX doesn't have page numbers in the same way as PDF
            # We could estimate based on character count, but that's unreliable
            blocks.append(
                DocumentBlock(
                    text=self._normalize_text(text),
                    structure=structure,
                    page=None,  # Not available in DOCX format
                    metadata={
                        "style": paragraph.style.name,
                        "paragraph_index": para_idx
                    }
                )
            )

        return blocks

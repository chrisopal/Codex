"""PDF parser implementation using pypdf."""

from pathlib import Path
from typing import List
import re

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

from .base import BaseParser
from ..models.document import DocumentBlock


class PDFParser(BaseParser):
    """
    Parser for PDF documents.

    Extracts text page by page and attempts to detect structure
    (headings, lists, paragraphs).
    """

    def __init__(self, source_level: str = "Unknown"):
        super().__init__(source_level)
        if PdfReader is None:
            raise ImportError(
                "pypdf is required for PDF parsing. "
                "Install it with: pip install pypdf"
            )

    def parse(self, file_path: Path) -> List[DocumentBlock]:
        """
        Parse PDF document.

        Args:
            file_path: Path to PDF file

        Returns:
            List of DocumentBlock objects

        Raises:
            FileNotFoundError: If PDF file doesn't exist
        """
        if not file_path.exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")

        reader = PdfReader(str(file_path))
        blocks = []

        for page_num, page in enumerate(reader.pages, start=1):
            text = page.extract_text()
            if not text or not text.strip():
                continue

            # Split into lines and process
            lines = text.split("\n")
            current_paragraph = []

            for line in lines:
                line = line.strip()
                if not line:
                    # Empty line - flush current paragraph
                    if current_paragraph:
                        blocks.append(
                            self._create_block(
                                text=" ".join(current_paragraph),
                                page=page_num
                            )
                        )
                        current_paragraph = []
                    continue

                # Check if this is a structural element (heading, list)
                is_heading, heading_level = self._is_heading(line)
                is_list, list_type = self._detect_list_marker(line)

                if is_heading:
                    # Flush paragraph and add heading
                    if current_paragraph:
                        blocks.append(
                            self._create_block(
                                text=" ".join(current_paragraph),
                                page=page_num
                            )
                        )
                        current_paragraph = []

                    blocks.append(
                        self._create_block(
                            text=line,
                            page=page_num,
                            heading_level=heading_level
                        )
                    )

                elif is_list:
                    # Flush paragraph and add list item
                    if current_paragraph:
                        blocks.append(
                            self._create_block(
                                text=" ".join(current_paragraph),
                                page=page_num
                            )
                        )
                        current_paragraph = []

                    blocks.append(
                        self._create_block(
                            text=line,
                            page=page_num,
                            list_marker=list_type
                        )
                    )

                else:
                    # Regular text - add to current paragraph
                    current_paragraph.append(line)

            # Flush any remaining paragraph
            if current_paragraph:
                blocks.append(
                    self._create_block(
                        text=" ".join(current_paragraph),
                        page=page_num
                    )
                )

        return blocks

    def _create_block(
        self,
        text: str,
        page: int,
        heading_level: int = None,
        list_marker: str = None
    ) -> DocumentBlock:
        """Create a DocumentBlock with structure metadata."""
        structure = {}

        if heading_level is not None:
            structure["heading_level"] = heading_level
        else:
            structure["heading_level"] = None

        if list_marker is not None:
            structure["list_marker"] = list_marker
        else:
            structure["list_marker"] = None

        return DocumentBlock(
            text=self._normalize_text(text),
            structure=structure,
            page=page
        )

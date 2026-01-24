"""Base parser interface for EKIP document parsing."""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from pathlib import Path

from ..models.document import Document, DocumentBlock


class BaseParser(ABC):
    """
    Abstract base class for all document parsers.

    Each parser must implement:
    1. parse() - Extract text and structure from document
    2. Detect headings, lists, tables, and other structural elements
    3. Output standardized DocumentBlock list
    """

    def __init__(self, source_level: str = "Unknown"):
        """
        Initialize parser.

        Args:
            source_level: Authority level of documents (ISO, SOP, etc.)
        """
        self.source_level = source_level

    @abstractmethod
    def parse(self, file_path: Path) -> List[DocumentBlock]:
        """
        Parse document and return list of DocumentBlocks.

        Args:
            file_path: Path to document file

        Returns:
            List of DocumentBlock objects with text and structure

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is not supported
        """
        pass

    def create_document_metadata(
        self,
        file_path: Path,
        title: str,
        version: str = None,
        **kwargs
    ) -> Document:
        """
        Create Document metadata object.

        Args:
            file_path: Path to source file
            title: Document title
            version: Document version
            **kwargs: Additional metadata

        Returns:
            Document object
        """
        return Document(
            title=title,
            source_path=str(file_path.absolute()),
            document_type=self._detect_mime_type(file_path),
            source_level=self.source_level,
            version=version,
            metadata=kwargs
        )

    @staticmethod
    def _detect_mime_type(file_path: Path) -> str:
        """Detect MIME type from file extension."""
        extension_map = {
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".doc": "application/msword",
            ".md": "text/markdown",
            ".html": "text/html",
            ".htm": "text/html",
            ".txt": "text/plain",
        }
        suffix = file_path.suffix.lower()
        return extension_map.get(suffix, "application/octet-stream")

    @staticmethod
    def _is_heading(text: str) -> tuple[bool, int]:
        """
        Detect if text is a heading and return level.

        Returns:
            (is_heading, level) where level is 0 if not a heading
        """
        text = text.strip()

        # Markdown-style headings
        if text.startswith("#"):
            level = len(text) - len(text.lstrip("#"))
            if level <= 6:
                return True, level

        # Numbered headings like "1.2.3 Title"
        import re
        pattern = r"^(\d+\.)+\s+\S"
        if re.match(pattern, text):
            level = text.split()[0].count(".")
            return True, min(level, 6)

        return False, 0

    @staticmethod
    def _detect_list_marker(text: str) -> tuple[bool, str]:
        """
        Detect if text starts with a list marker.

        Returns:
            (is_list_item, marker_type) where marker_type is one of:
            - "ordered" (1., 2., etc.)
            - "unordered" (-, *, •, etc.)
            - "chinese" (①, ②, etc.)
            - "none"
        """
        text = text.strip()

        # Ordered lists
        import re
        if re.match(r"^\d+[\.\)]\s+", text):
            return True, "ordered"

        # Unordered lists
        if text.startswith(("- ", "* ", "• ", "+ ")):
            return True, "unordered"

        # Chinese circled numbers
        chinese_nums = "①②③④⑤⑥⑦⑧⑨⑩"
        if text and text[0] in chinese_nums:
            return True, "chinese"

        return False, "none"

    def _normalize_text(self, text: str) -> str:
        """Normalize text by removing extra whitespace."""
        import re
        # Replace multiple spaces with single space
        text = re.sub(r"\s+", " ", text)
        return text.strip()

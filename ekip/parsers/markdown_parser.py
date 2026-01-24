"""Markdown parser implementation."""

from pathlib import Path
from typing import List
import re

from .base import BaseParser
from ..models.document import DocumentBlock


class MarkdownParser(BaseParser):
    """
    Parser for Markdown documents.

    Markdown has clear structural markers, making it easier to parse.
    """

    def parse(self, file_path: Path) -> List[DocumentBlock]:
        """
        Parse Markdown document.

        Args:
            file_path: Path to Markdown file

        Returns:
            List of DocumentBlock objects

        Raises:
            FileNotFoundError: If Markdown file doesn't exist
        """
        if not file_path.exists():
            raise FileNotFoundError(f"Markdown file not found: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        blocks = []
        lines = content.split("\n")
        current_paragraph = []
        in_code_block = False

        for line_num, line in enumerate(lines, start=1):
            # Handle code blocks
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                if current_paragraph:
                    blocks.append(
                        self._create_block(
                            text=" ".join(current_paragraph),
                            line_num=line_num
                        )
                    )
                    current_paragraph = []
                continue

            if in_code_block:
                continue  # Skip code blocks for now

            # Empty line - paragraph break
            if not line.strip():
                if current_paragraph:
                    blocks.append(
                        self._create_block(
                            text=" ".join(current_paragraph),
                            line_num=line_num
                        )
                    )
                    current_paragraph = []
                continue

            # Headings
            if line.startswith("#"):
                if current_paragraph:
                    blocks.append(
                        self._create_block(
                            text=" ".join(current_paragraph),
                            line_num=line_num
                        )
                    )
                    current_paragraph = []

                level = len(line) - len(line.lstrip("#"))
                level = min(level, 6)
                heading_text = line.lstrip("#").strip()

                blocks.append(
                    self._create_block(
                        text=heading_text,
                        line_num=line_num,
                        heading_level=level
                    )
                )
                continue

            # List items
            # Ordered list: 1. Item
            ordered_match = re.match(r"^(\d+)\.\s+(.+)$", line)
            if ordered_match:
                if current_paragraph:
                    blocks.append(
                        self._create_block(
                            text=" ".join(current_paragraph),
                            line_num=line_num
                        )
                    )
                    current_paragraph = []

                blocks.append(
                    self._create_block(
                        text=ordered_match.group(2),
                        line_num=line_num,
                        list_marker="ordered",
                        list_index=int(ordered_match.group(1))
                    )
                )
                continue

            # Unordered list: - Item, * Item
            if re.match(r"^[-*+]\s+", line):
                if current_paragraph:
                    blocks.append(
                        self._create_block(
                            text=" ".join(current_paragraph),
                            line_num=line_num
                        )
                    )
                    current_paragraph = []

                text = re.sub(r"^[-*+]\s+", "", line)
                blocks.append(
                    self._create_block(
                        text=text,
                        line_num=line_num,
                        list_marker="unordered"
                    )
                )
                continue

            # Regular paragraph text
            current_paragraph.append(line.strip())

        # Flush remaining paragraph
        if current_paragraph:
            blocks.append(
                self._create_block(
                    text=" ".join(current_paragraph),
                    line_num=len(lines)
                )
            )

        return blocks

    def _create_block(
        self,
        text: str,
        line_num: int,
        heading_level: int = None,
        list_marker: str = None,
        list_index: int = None
    ) -> DocumentBlock:
        """Create a DocumentBlock with structure metadata."""
        structure = {
            "heading_level": heading_level,
            "list_marker": list_marker,
        }

        if list_index is not None:
            structure["list_index"] = list_index

        return DocumentBlock(
            text=self._normalize_text(text),
            structure=structure,
            page=None,  # Markdown doesn't have pages
            metadata={"line_number": line_num}
        )

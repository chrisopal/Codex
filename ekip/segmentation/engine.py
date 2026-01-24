"""Segmentation Engine for EKIP.

Processes DocumentBlocks and creates semantic segments suitable for
Knowledge Entity extraction.
"""

from typing import List, Optional
from dataclasses import dataclass

from ..models.document import DocumentBlock


@dataclass
class Segment:
    """
    A semantic segment created from one or more DocumentBlocks.

    Represents a coherent unit of text that may contain a Knowledge Entity.
    """

    text: str
    block_ids: List[str]
    structure_type: str  # "heading_section", "list_group", "paragraph", etc.
    heading: Optional[str] = None
    page_range: Optional[tuple[int, int]] = None
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class SegmentationEngine:
    """
    Processes DocumentBlocks into semantic Segments.

    Strategy:
    1. Group consecutive list items together
    2. Associate paragraphs with their preceding headings
    3. Maintain context across page boundaries
    4. Create segments that are likely to contain single Knowledge Entities
    """

    def __init__(
        self,
        merge_consecutive_lists: bool = True,
        include_heading_context: bool = True,
        max_segment_length: int = 1000,
    ):
        """
        Initialize Segmentation Engine.

        Args:
            merge_consecutive_lists: Whether to merge consecutive list items
            include_heading_context: Whether to include heading in segment context
            max_segment_length: Maximum characters in a single segment
        """
        self.merge_consecutive_lists = merge_consecutive_lists
        self.include_heading_context = include_heading_context
        self.max_segment_length = max_segment_length

    def segment(self, blocks: List[DocumentBlock]) -> List[Segment]:
        """
        Segment DocumentBlocks into semantic Segments.

        Args:
            blocks: List of DocumentBlocks from parser

        Returns:
            List of Segments
        """
        if not blocks:
            return []

        segments = []
        current_heading = None
        i = 0

        while i < len(blocks):
            block = blocks[i]

            # Handle headings
            if block.structure.get("heading_level"):
                current_heading = block.text
                # Heading itself becomes a segment
                segments.append(
                    Segment(
                        text=block.text,
                        block_ids=[block.block_id],
                        structure_type="heading",
                        heading=block.text,
                        page_range=self._get_page_range([block]),
                        metadata={"heading_level": block.structure["heading_level"]}
                    )
                )
                i += 1
                continue

            # Handle lists
            if block.structure.get("list_marker"):
                list_blocks, next_index = self._collect_list_items(blocks, i)
                segments.extend(
                    self._create_list_segments(
                        list_blocks,
                        current_heading
                    )
                )
                i = next_index
                continue

            # Handle regular paragraphs
            segments.append(
                Segment(
                    text=block.text,
                    block_ids=[block.block_id],
                    structure_type="paragraph",
                    heading=current_heading if self.include_heading_context else None,
                    page_range=self._get_page_range([block]),
                    metadata=block.metadata
                )
            )
            i += 1

        return segments

    def _collect_list_items(
        self,
        blocks: List[DocumentBlock],
        start_index: int
    ) -> tuple[List[DocumentBlock], int]:
        """
        Collect consecutive list items.

        Returns:
            (list_blocks, next_index)
        """
        list_blocks = []
        i = start_index

        while i < len(blocks):
            block = blocks[i]
            if not block.structure.get("list_marker"):
                break
            list_blocks.append(block)
            i += 1

        return list_blocks, i

    def _create_list_segments(
        self,
        list_blocks: List[DocumentBlock],
        current_heading: Optional[str]
    ) -> List[Segment]:
        """
        Create segments from list items.

        Strategy:
        - If merge_consecutive_lists: create one segment per list group
        - Otherwise: create one segment per list item
        """
        if not list_blocks:
            return []

        if self.merge_consecutive_lists:
            # Merge all list items into one segment
            text = "\n".join([block.text for block in list_blocks])
            return [
                Segment(
                    text=text,
                    block_ids=[block.block_id for block in list_blocks],
                    structure_type="list_group",
                    heading=current_heading if self.include_heading_context else None,
                    page_range=self._get_page_range(list_blocks),
                    metadata={
                        "list_marker": list_blocks[0].structure.get("list_marker"),
                        "item_count": len(list_blocks)
                    }
                )
            ]
        else:
            # Create separate segment for each list item
            return [
                Segment(
                    text=block.text,
                    block_ids=[block.block_id],
                    structure_type="list_item",
                    heading=current_heading if self.include_heading_context else None,
                    page_range=self._get_page_range([block]),
                    metadata={
                        "list_marker": block.structure.get("list_marker"),
                        "list_index": block.structure.get("list_index")
                    }
                )
                for block in list_blocks
            ]

    def _get_page_range(
        self,
        blocks: List[DocumentBlock]
    ) -> Optional[tuple[int, int]]:
        """Get page range from blocks."""
        pages = [b.page for b in blocks if b.page is not None]
        if not pages:
            return None
        return (min(pages), max(pages))

    def merge_segments(self, segments: List[Segment]) -> List[Segment]:
        """
        Post-processing: merge small segments if beneficial.

        This is useful when multiple short sentences should be
        considered together as one Knowledge Entity.
        """
        if not segments:
            return []

        merged = []
        current_group = []
        current_length = 0

        for segment in segments:
            # Don't merge headings or list groups
            if segment.structure_type in ("heading", "list_group"):
                if current_group:
                    merged.append(self._merge_segment_group(current_group))
                    current_group = []
                    current_length = 0
                merged.append(segment)
                continue

            # Check if adding this segment would exceed max length
            segment_length = len(segment.text)
            if current_length + segment_length > self.max_segment_length and current_group:
                merged.append(self._merge_segment_group(current_group))
                current_group = [segment]
                current_length = segment_length
            else:
                current_group.append(segment)
                current_length += segment_length

        # Flush remaining group
        if current_group:
            merged.append(self._merge_segment_group(current_group))

        return merged

    def _merge_segment_group(self, segments: List[Segment]) -> Segment:
        """Merge a group of segments into one."""
        if len(segments) == 1:
            return segments[0]

        all_block_ids = []
        for seg in segments:
            all_block_ids.extend(seg.block_ids)

        return Segment(
            text=" ".join([seg.text for seg in segments]),
            block_ids=all_block_ids,
            structure_type="merged_paragraph",
            heading=segments[0].heading,
            page_range=self._get_merged_page_range(segments),
            metadata={"merged_count": len(segments)}
        )

    def _get_merged_page_range(
        self,
        segments: List[Segment]
    ) -> Optional[tuple[int, int]]:
        """Get page range from multiple segments."""
        ranges = [seg.page_range for seg in segments if seg.page_range]
        if not ranges:
            return None

        all_pages = []
        for start, end in ranges:
            all_pages.extend([start, end])

        return (min(all_pages), max(all_pages))

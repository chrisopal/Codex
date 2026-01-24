"""Pipeline Orchestrator for EKIP.

Orchestrates the end-to-end Knowledge Entity extraction pipeline:
Document → Parse → Segment → Detect → Score → Decide → Store

CRITICAL PRINCIPLES:
1. All stages are logged and auditable
2. Errors in one stage don't crash the entire pipeline
3. Each stage can be run independently for debugging
4. Statistics are collected at each stage
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime
import logging

from ..models.document import Document, DocumentBlock
from ..models.candidate import KnowledgeCandidate, CandidateStatus
from ..models.entity import KnowledgeEntity
from ..parsers.base import BaseParser
from ..parsers.pdf_parser import PDFParser
from ..parsers.docx_parser import DOCXParser
from ..parsers.markdown_parser import MarkdownParser
from ..segmentation.engine import SegmentationEngine, Segment
from ..detection.dsl_engine import EntityDetectionEngine
from ..scoring.dsl_engine import CandidateScoringEngine
from ..decision.engine import DecisionEngine, DecisionResult
from ..repository.postgres import PostgresRepository

logger = logging.getLogger(__name__)


@dataclass
class PipelineStatistics:
    """Statistics collected during pipeline execution."""

    # Input
    document_id: str
    document_title: str
    started_at: datetime = field(default_factory=datetime.utcnow)

    # Stage 1: Parsing
    blocks_extracted: int = 0
    parsing_time_seconds: float = 0.0

    # Stage 2: Segmentation
    segments_created: int = 0
    segmentation_time_seconds: float = 0.0

    # Stage 3: Detection
    candidates_detected: int = 0
    detection_time_seconds: float = 0.0

    # Stage 4: Scoring
    candidates_scored: int = 0
    scoring_time_seconds: float = 0.0

    # Stage 5: Decision
    accepted: int = 0
    rejected: int = 0
    review_required: int = 0
    decision_time_seconds: float = 0.0

    # Stage 6: Storage
    entities_stored: int = 0
    storage_time_seconds: float = 0.0

    # Overall
    completed_at: Optional[datetime] = None
    total_time_seconds: float = 0.0
    success: bool = True
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "document_id": self.document_id,
            "document_title": self.document_title,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "total_time_seconds": self.total_time_seconds,
            "success": self.success,
            "error_message": self.error_message,
            "stages": {
                "parsing": {
                    "blocks_extracted": self.blocks_extracted,
                    "time_seconds": self.parsing_time_seconds
                },
                "segmentation": {
                    "segments_created": self.segments_created,
                    "time_seconds": self.segmentation_time_seconds
                },
                "detection": {
                    "candidates_detected": self.candidates_detected,
                    "time_seconds": self.detection_time_seconds
                },
                "scoring": {
                    "candidates_scored": self.candidates_scored,
                    "time_seconds": self.scoring_time_seconds
                },
                "decision": {
                    "accepted": self.accepted,
                    "rejected": self.rejected,
                    "review_required": self.review_required,
                    "time_seconds": self.decision_time_seconds
                },
                "storage": {
                    "entities_stored": self.entities_stored,
                    "time_seconds": self.storage_time_seconds
                }
            }
        }


class KnowledgeExtractionPipeline:
    """
    End-to-end pipeline for Knowledge Entity extraction.

    Pipeline flow:
    1. Parse document into blocks
    2. Segment blocks into semantic segments
    3. Detect Knowledge Candidates from segments
    4. Score candidates across quality dimensions
    5. Make accept/reject/review decisions
    6. Store accepted entities in repository
    """

    def __init__(
        self,
        repository: PostgresRepository,
        detection_dsl_path: Optional[Path] = None,
        scoring_dsl_path: Optional[Path] = None,
        accept_threshold: float = 0.75,
        review_threshold: float = 0.55
    ):
        """
        Initialize pipeline.

        Args:
            repository: Postgres repository for storage
            detection_dsl_path: Path to entity detection DSL
            scoring_dsl_path: Path to candidate scoring DSL
            accept_threshold: Score threshold for auto-acceptance
            review_threshold: Score threshold for human review
        """
        self.repository = repository

        # Initialize parsers
        self.parsers: Dict[str, BaseParser] = {
            ".pdf": PDFParser(),
            ".docx": DOCXParser(),
            ".doc": DOCXParser(),
            ".md": MarkdownParser(),
            ".markdown": MarkdownParser(),
        }

        # Initialize pipeline components
        self.segmentation_engine = SegmentationEngine(
            merge_consecutive_lists=True,
            include_heading_context=True
        )

        self.detection_engine = EntityDetectionEngine(dsl_path=detection_dsl_path)
        self.scoring_engine = CandidateScoringEngine(dsl_path=scoring_dsl_path)
        self.decision_engine = DecisionEngine(
            accept_threshold=accept_threshold,
            review_threshold=review_threshold
        )

    def process_document(
        self,
        file_path: Path,
        document_title: Optional[str] = None,
        source_level: str = "Unknown",
        store_candidates: bool = True,
        store_entities: bool = True
    ) -> PipelineStatistics:
        """
        Process a single document through the entire pipeline.

        Args:
            file_path: Path to document file
            document_title: Document title (uses filename if None)
            source_level: Authority level (ISO, SOP, etc.)
            store_candidates: Whether to store candidates in DB
            store_entities: Whether to store entities in DB

        Returns:
            PipelineStatistics with results
        """
        import time

        if not file_path.exists():
            raise FileNotFoundError(f"Document not found: {file_path}")

        # Initialize statistics
        title = document_title or file_path.stem
        stats = PipelineStatistics(
            document_id=f"doc-{file_path.stem}",
            document_title=title
        )

        try:
            # Create document record
            document = Document(
                document_id=stats.document_id,
                title=title,
                source_path=str(file_path.absolute()),
                document_type=self._get_mime_type(file_path),
                source_level=source_level
            )
            self.repository.save_document(document)

            # Stage 1: Parse document
            logger.info(f"Stage 1: Parsing document {file_path}")
            start_time = time.time()
            blocks = self._parse_document(file_path, source_level)
            stats.blocks_extracted = len(blocks)
            stats.parsing_time_seconds = time.time() - start_time
            logger.info(f"Extracted {len(blocks)} blocks in {stats.parsing_time_seconds:.2f}s")

            # Stage 2: Segment blocks
            logger.info("Stage 2: Segmenting blocks")
            start_time = time.time()
            segments = self.segmentation_engine.segment(blocks)
            stats.segments_created = len(segments)
            stats.segmentation_time_seconds = time.time() - start_time
            logger.info(f"Created {len(segments)} segments in {stats.segmentation_time_seconds:.2f}s")

            # Stage 3: Detect candidates
            logger.info("Stage 3: Detecting Knowledge Candidates")
            start_time = time.time()
            candidates = self.detection_engine.detect_batch(
                segments=segments,
                source_doc_id=document.document_id,
                source_doc_title=document.title,
                use_llm=False
            )
            stats.candidates_detected = len(candidates)
            stats.detection_time_seconds = time.time() - start_time
            logger.info(f"Detected {len(candidates)} candidates in {stats.detection_time_seconds:.2f}s")

            # Stage 4: Score candidates
            logger.info("Stage 4: Scoring candidates")
            start_time = time.time()
            scored_candidates = self.scoring_engine.score_batch(candidates)
            stats.candidates_scored = len(scored_candidates)
            stats.scoring_time_seconds = time.time() - start_time
            logger.info(f"Scored {len(scored_candidates)} candidates in {stats.scoring_time_seconds:.2f}s")

            # Stage 5: Make decisions
            logger.info("Stage 5: Making decisions")
            start_time = time.time()
            decisions = self.decision_engine.decide_batch(scored_candidates)
            stats.decision_time_seconds = time.time() - start_time

            # Count decision outcomes
            for decision in decisions:
                if decision.decision == CandidateStatus.ACCEPTED:
                    stats.accepted += 1
                elif decision.decision == CandidateStatus.REJECTED:
                    stats.rejected += 1
                elif decision.decision == CandidateStatus.REVIEW_REQUIRED:
                    stats.review_required += 1

            logger.info(
                f"Decisions: {stats.accepted} accepted, {stats.rejected} rejected, "
                f"{stats.review_required} review required in {stats.decision_time_seconds:.2f}s"
            )

            # Stage 6: Store results
            logger.info("Stage 6: Storing results")
            start_time = time.time()

            # Store candidates if requested
            if store_candidates:
                for candidate in scored_candidates:
                    self.repository.save_candidate(candidate)

            # Store accepted entities if requested
            if store_entities:
                for decision in decisions:
                    if decision.decision == CandidateStatus.ACCEPTED:
                        entity = self._candidate_to_entity(decision.candidate, document)
                        self.repository.save_entity(entity)
                        stats.entities_stored += 1

            stats.storage_time_seconds = time.time() - start_time
            logger.info(f"Stored {stats.entities_stored} entities in {stats.storage_time_seconds:.2f}s")

            # Finalize statistics
            stats.completed_at = datetime.utcnow()
            stats.total_time_seconds = (
                stats.parsing_time_seconds +
                stats.segmentation_time_seconds +
                stats.detection_time_seconds +
                stats.scoring_time_seconds +
                stats.decision_time_seconds +
                stats.storage_time_seconds
            )
            stats.success = True

            logger.info(f"Pipeline completed successfully in {stats.total_time_seconds:.2f}s")

        except Exception as e:
            logger.error(f"Pipeline failed: {str(e)}", exc_info=True)
            stats.success = False
            stats.error_message = str(e)
            stats.completed_at = datetime.utcnow()

        return stats

    def _parse_document(self, file_path: Path, source_level: str) -> List[DocumentBlock]:
        """Parse document based on file extension."""
        suffix = file_path.suffix.lower()

        if suffix not in self.parsers:
            raise ValueError(
                f"Unsupported file type: {suffix}. "
                f"Supported: {list(self.parsers.keys())}"
            )

        parser = self.parsers[suffix]
        parser.source_level = source_level
        return parser.parse(file_path)

    @staticmethod
    def _get_mime_type(file_path: Path) -> str:
        """Get MIME type from file extension."""
        extension_map = {
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".doc": "application/msword",
            ".md": "text/markdown",
            ".markdown": "text/markdown",
        }
        return extension_map.get(file_path.suffix.lower(), "application/octet-stream")

    @staticmethod
    def _candidate_to_entity(
        candidate: KnowledgeCandidate,
        document: Document
    ) -> KnowledgeEntity:
        """Convert accepted candidate to Knowledge Entity."""
        return KnowledgeEntity(
            entity_type=candidate.suggested_type,
            text=candidate.text,
            title=None,  # Could be extracted from heading context
            source_doc_id=candidate.source_doc_id,
            source_doc_title=candidate.source_doc_title,
            source_span=candidate.source_span,
            source_level=document.source_level,
            context=candidate.extracted_fields.get("heading_context"),
            domain=None,  # Could be inferred or tagged
            tags=[],
            quality_scores=candidate.scores,
            metadata={
                "detection_rule": candidate.detection_rule,
                "confidence_hint": candidate.confidence_hint,
                "total_score": candidate.total_score,
            }
        )

    def get_pipeline_statistics(self) -> Dict[str, Any]:
        """Get statistics about pipeline configuration."""
        return {
            "detection_engine": self.detection_engine.get_statistics(),
            "scoring_engine": self.scoring_engine.get_statistics(),
            "supported_formats": list(self.parsers.keys())
        }

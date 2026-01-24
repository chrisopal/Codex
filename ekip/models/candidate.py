"""Knowledge Candidate model for EKIP."""

from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator
from uuid import uuid4

from .enums import EntityType, CandidateStatus


class KnowledgeCandidate(BaseModel):
    """
    Output from Entity Detection DSL + LLM.
    Represents a "pending review object" that may become a Knowledge Entity.

    CRITICAL: This is NOT guaranteed to become an Entity.
    Must pass through Candidate Scoring and Decision Engine first.
    """

    candidate_id: str = Field(default_factory=lambda: f"cand-{uuid4().hex[:8]}")
    text: str = Field(..., description="Extracted text content")
    suggested_type: EntityType = Field(..., description="Suggested entity type")

    # Provenance
    source_doc_id: str = Field(..., description="Source document ID")
    source_doc_title: str = Field(..., description="Source document title")
    source_span: str = Field(..., description="Location in source (e.g., p3.l12-l15)")

    # Detection metadata
    confidence_hint: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Confidence hint from detection (NOT used in decision)"
    )
    detection_rule: Optional[str] = Field(
        None,
        description="Which DSL rule triggered this candidate"
    )

    # Scoring (populated by Scoring Engine)
    scores: Dict[str, float] = Field(
        default_factory=dict,
        description="Dimension scores (atomicity, independence, etc.)"
    )
    total_score: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Weighted total score"
    )

    # Decision
    status: CandidateStatus = Field(
        default=CandidateStatus.PENDING,
        description="Current status in pipeline"
    )
    rejection_reason: Optional[str] = Field(
        None,
        description="Reason for rejection if status is REJECTED"
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    decided_at: Optional[datetime] = Field(None)

    # Additional extracted fields (type-specific)
    extracted_fields: Dict[str, Any] = Field(
        default_factory=dict,
        description="Type-specific fields extracted by LLM"
    )

    @field_validator('confidence_hint')
    @classmethod
    def validate_confidence(cls, v: float) -> float:
        """Ensure confidence is in valid range."""
        if not 0.0 <= v <= 1.0:
            raise ValueError("confidence_hint must be between 0.0 and 1.0")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "candidate_id": "cand-001",
                "text": "设备必须每日点检",
                "suggested_type": "Rule",
                "source_doc_id": "doc-12345678",
                "source_doc_title": "SOP-设备点检",
                "source_span": "p3.l12-l15",
                "confidence_hint": 0.78,
                "detection_rule": "rule_mandatory_keywords",
                "status": "pending"
            }
        }

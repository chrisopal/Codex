"""Enumerations for EKIP system."""

from enum import Enum


class EntityType(str, Enum):
    """Standard Knowledge Entity types as defined in the specification."""

    RULE = "Rule"
    PROCEDURE = "Procedure"
    POLICY = "Policy"
    DEFINITION = "Definition"
    METRIC = "Metric"
    DECISION = "Decision"
    CONSTRAINT = "Constraint"


class CandidateStatus(str, Enum):
    """Status of Knowledge Candidate in the decision pipeline."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    REVIEW_REQUIRED = "review_required"


class EntityStatus(str, Enum):
    """Lifecycle status of Knowledge Entity."""

    ACTIVE = "active"
    DEPRECATED = "deprecated"
    SUPERSEDED = "superseded"
    INVALID = "invalid"


class ObligationLevel(str, Enum):
    """Obligation level for Rule entities."""

    MUST = "must"
    SHOULD = "should"
    MAY = "may"
    MUST_NOT = "must_not"
    SHOULD_NOT = "should_not"


class SourceLevel(str, Enum):
    """Authority level of source documents."""

    ISO_STANDARD = "ISO"
    NATIONAL_STANDARD = "National"
    SOP = "SOP"
    GUIDELINE = "Guideline"
    INTERNAL_DOC = "Internal"
    UNKNOWN = "Unknown"


class RelationType(str, Enum):
    """Types of relationships between Knowledge Entities (for Graph DB)."""

    DEPENDS_ON = "DEPENDS_ON"
    CONFLICTS_WITH = "CONFLICTS_WITH"
    REFINES = "REFINES"
    DERIVED_FROM = "DERIVED_FROM"
    IMPLEMENTS = "IMPLEMENTS"
    SUPERSEDES = "SUPERSEDES"

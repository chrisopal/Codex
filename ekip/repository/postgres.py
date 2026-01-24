"""Postgres Repository for EKIP Knowledge Entities.

Postgres is the ONLY authoritative source (System of Record).

CRITICAL PRINCIPLES:
1. All writes go through this repository
2. Deletion = Invalidation, NOT physical deletion
3. All entities are versioned
4. Provenance is mandatory
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pathlib import Path
import json

from sqlalchemy import (
    create_engine,
    Column,
    String,
    Integer,
    Float,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    CheckConstraint,
    ARRAY,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import (
    sessionmaker,
    Session,
    declarative_base,
    relationship,
)
from sqlalchemy.sql import func

from ..models.entity import KnowledgeEntity
from ..models.candidate import KnowledgeCandidate
from ..models.document import Document
from ..models.enums import EntityStatus, CandidateStatus

Base = declarative_base()


# ============================================================================
# SQLAlchemy Models (ORM)
# ============================================================================

class DocumentModel(Base):
    """Document ORM model."""

    __tablename__ = "documents"

    document_id = Column(String(50), primary_key=True)
    title = Column(String(500), nullable=False)
    source_path = Column(Text, nullable=False)
    document_type = Column(String(100), nullable=False)
    source_level = Column(String(50), nullable=False)
    version = Column(String(50))
    uploaded_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    metadata = Column(JSONB, default={})
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    entities = relationship("KnowledgeEntityModel", back_populates="source_document")
    candidates = relationship("KnowledgeCandidateModel", back_populates="source_document")


class KnowledgeEntityModel(Base):
    """Knowledge Entity ORM model."""

    __tablename__ = "knowledge_entities"

    entity_id = Column(String(50), primary_key=True)
    entity_type = Column(String(50), nullable=False)

    # Core content
    text = Column(Text, nullable=False)
    title = Column(String(500))

    # Provenance
    source_doc_id = Column(String(50), ForeignKey("documents.document_id"), nullable=False)
    source_doc_title = Column(String(500), nullable=False)
    source_span = Column(Text, nullable=False)
    source_level = Column(String(50), nullable=False)

    # Context
    context = Column(Text)
    domain = Column(String(200))
    tags = Column(ARRAY(Text))

    # Lifecycle
    status = Column(String(50), nullable=False, default="active")
    version = Column(Integer, nullable=False, default=1)
    superseded_by = Column(String(50), ForeignKey("knowledge_entities.entity_id"))

    # Timestamps
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    invalidated_at = Column(DateTime)

    # Data
    quality_scores = Column(JSONB, default={})
    type_specific_data = Column(JSONB, default={})
    metadata = Column(JSONB, default={})

    # Relationships
    source_document = relationship("DocumentModel", back_populates="entities")
    versions = relationship("EntityVersionModel", back_populates="entity")
    provenance = relationship("ProvenanceModel", back_populates="entity")
    contexts = relationship("ContextModel", back_populates="entity")

    __table_args__ = (
        CheckConstraint(
            status.in_(["active", "deprecated", "superseded", "invalid"]),
            name="valid_status"
        ),
    )


class EntityVersionModel(Base):
    """Entity Version History ORM model."""

    __tablename__ = "knowledge_entity_versions"

    version_id = Column(Integer, primary_key=True, autoincrement=True)
    entity_id = Column(String(50), ForeignKey("knowledge_entities.entity_id"), nullable=False)
    version_number = Column(Integer, nullable=False)

    # Snapshot
    text = Column(Text, nullable=False)
    title = Column(String(500))
    status = Column(String(50), nullable=False)
    type_specific_data = Column(JSONB, default={})
    quality_scores = Column(JSONB, default={})

    # Version metadata
    change_type = Column(String(50), nullable=False)
    change_reason = Column(Text)
    changed_by = Column(String(200))
    changed_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    metadata = Column(JSONB, default={})

    # Relationships
    entity = relationship("KnowledgeEntityModel", back_populates="versions")


class ProvenanceModel(Base):
    """Knowledge Provenance ORM model."""

    __tablename__ = "knowledge_provenance"

    provenance_id = Column(Integer, primary_key=True, autoincrement=True)
    entity_id = Column(String(50), ForeignKey("knowledge_entities.entity_id"), nullable=False)

    # Source
    source_type = Column(String(50), nullable=False)
    source_id = Column(String(50))
    source_title = Column(String(500))
    source_span = Column(Text)

    # Extraction
    extraction_method = Column(String(100))
    extraction_confidence = Column(Float)
    extraction_timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)

    # Validation
    validated = Column(Boolean, default=False)
    validated_by = Column(String(200))
    validated_at = Column(DateTime)

    metadata = Column(JSONB, default={})

    # Relationships
    entity = relationship("KnowledgeEntityModel", back_populates="provenance")


class ContextModel(Base):
    """Knowledge Context ORM model."""

    __tablename__ = "knowledge_context"

    context_id = Column(Integer, primary_key=True, autoincrement=True)
    entity_id = Column(String(50), ForeignKey("knowledge_entities.entity_id"), nullable=False)

    context_type = Column(String(50), nullable=False)
    context_text = Column(Text, nullable=False)
    context_position = Column(Integer)
    source_block_id = Column(String(50))

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    metadata = Column(JSONB, default={})

    # Relationships
    entity = relationship("KnowledgeEntityModel", back_populates="contexts")


class KnowledgeCandidateModel(Base):
    """Knowledge Candidate ORM model."""

    __tablename__ = "knowledge_candidates"

    candidate_id = Column(String(50), primary_key=True)
    text = Column(Text, nullable=False)
    suggested_type = Column(String(50), nullable=False)

    # Provenance
    source_doc_id = Column(String(50), ForeignKey("documents.document_id"), nullable=False)
    source_doc_title = Column(String(500), nullable=False)
    source_span = Column(Text, nullable=False)

    # Detection
    confidence_hint = Column(Float, default=0.0)
    detection_rule = Column(String(200))

    # Scoring
    scores = Column(JSONB, default={})
    total_score = Column(Float)

    # Decision
    status = Column(String(50), nullable=False, default="pending")
    rejection_reason = Column(Text)

    # Timestamps
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    decided_at = Column(DateTime)

    extracted_fields = Column(JSONB, default={})

    # Relationships
    source_document = relationship("DocumentModel", back_populates="candidates")

    __table_args__ = (
        CheckConstraint(
            status.in_(["pending", "accepted", "rejected", "review_required"]),
            name="valid_candidate_status"
        ),
    )


# ============================================================================
# Repository Class
# ============================================================================

class PostgresRepository:
    """
    Repository for Knowledge Entities in Postgres.

    This is the authoritative source for all Knowledge Entity data.
    """

    def __init__(self, database_url: str):
        """
        Initialize repository.

        Args:
            database_url: PostgreSQL connection string
                          e.g., "postgresql://user:pass@localhost:5432/ekip"
        """
        self.engine = create_engine(database_url, echo=False)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def create_tables(self) -> None:
        """Create all tables if they don't exist."""
        Base.metadata.create_all(self.engine)

    def drop_tables(self) -> None:
        """Drop all tables. USE WITH CAUTION!"""
        Base.metadata.drop_all(self.engine)

    # ========================================================================
    # Document Operations
    # ========================================================================

    def save_document(self, document: Document) -> None:
        """Save a document to the repository."""
        with self.SessionLocal() as session:
            doc_model = DocumentModel(
                document_id=document.document_id,
                title=document.title,
                source_path=document.source_path,
                document_type=document.document_type,
                source_level=document.source_level,
                version=document.version,
                uploaded_at=document.uploaded_at,
                metadata=document.metadata
            )
            session.merge(doc_model)
            session.commit()

    def get_document(self, document_id: str) -> Optional[Document]:
        """Get a document by ID."""
        with self.SessionLocal() as session:
            doc_model = session.query(DocumentModel).filter(
                DocumentModel.document_id == document_id
            ).first()

            if not doc_model:
                return None

            return Document(
                document_id=doc_model.document_id,
                title=doc_model.title,
                source_path=doc_model.source_path,
                document_type=doc_model.document_type,
                source_level=doc_model.source_level,
                version=doc_model.version,
                uploaded_at=doc_model.uploaded_at,
                metadata=doc_model.metadata
            )

    # ========================================================================
    # Candidate Operations
    # ========================================================================

    def save_candidate(self, candidate: KnowledgeCandidate) -> None:
        """Save a knowledge candidate."""
        with self.SessionLocal() as session:
            cand_model = KnowledgeCandidateModel(
                candidate_id=candidate.candidate_id,
                text=candidate.text,
                suggested_type=candidate.suggested_type.value,
                source_doc_id=candidate.source_doc_id,
                source_doc_title=candidate.source_doc_title,
                source_span=candidate.source_span,
                confidence_hint=candidate.confidence_hint,
                detection_rule=candidate.detection_rule,
                scores=candidate.scores,
                total_score=candidate.total_score,
                status=candidate.status.value,
                rejection_reason=candidate.rejection_reason,
                created_at=candidate.created_at,
                decided_at=candidate.decided_at,
                extracted_fields=candidate.extracted_fields
            )
            session.merge(cand_model)
            session.commit()

    def get_candidates_by_status(
        self,
        status: CandidateStatus
    ) -> List[KnowledgeCandidate]:
        """Get all candidates with a specific status."""
        with self.SessionLocal() as session:
            candidates = session.query(KnowledgeCandidateModel).filter(
                KnowledgeCandidateModel.status == status.value
            ).all()

            return [self._candidate_model_to_pydantic(c) for c in candidates]

    # ========================================================================
    # Entity Operations
    # ========================================================================

    def save_entity(self, entity: KnowledgeEntity) -> None:
        """
        Save a knowledge entity.

        IMPORTANT: This does NOT physically delete old entities.
        Use invalidate_entity() for that.
        """
        with self.SessionLocal() as session:
            entity_model = KnowledgeEntityModel(
                entity_id=entity.entity_id,
                entity_type=entity.entity_type.value,
                text=entity.text,
                title=entity.title,
                source_doc_id=entity.source_doc_id,
                source_doc_title=entity.source_doc_title,
                source_span=entity.source_span,
                source_level=entity.source_level,
                context=entity.context,
                domain=entity.domain,
                tags=entity.tags,
                status=entity.status.value,
                version=entity.version,
                superseded_by=entity.superseded_by,
                created_at=entity.created_at,
                updated_at=entity.updated_at,
                invalidated_at=entity.invalidated_at,
                quality_scores=entity.quality_scores,
                metadata=entity.metadata
            )
            session.merge(entity_model)
            session.commit()

    def get_entity(self, entity_id: str) -> Optional[KnowledgeEntity]:
        """Get an entity by ID."""
        with self.SessionLocal() as session:
            entity_model = session.query(KnowledgeEntityModel).filter(
                KnowledgeEntityModel.entity_id == entity_id
            ).first()

            if not entity_model:
                return None

            return self._entity_model_to_pydantic(entity_model)

    def get_active_entities(
        self,
        entity_type: Optional[str] = None,
        domain: Optional[str] = None,
        limit: int = 100
    ) -> List[KnowledgeEntity]:
        """Get active entities with optional filters."""
        with self.SessionLocal() as session:
            query = session.query(KnowledgeEntityModel).filter(
                KnowledgeEntityModel.status == "active"
            )

            if entity_type:
                query = query.filter(KnowledgeEntityModel.entity_type == entity_type)

            if domain:
                query = query.filter(KnowledgeEntityModel.domain == domain)

            entities = query.limit(limit).all()
            return [self._entity_model_to_pydantic(e) for e in entities]

    def invalidate_entity(
        self,
        entity_id: str,
        reason: str = "Manual invalidation"
    ) -> bool:
        """
        Invalidate an entity (soft delete).

        CRITICAL: This does NOT physically delete the entity.
        It sets status to 'invalid' and records timestamp.
        """
        with self.SessionLocal() as session:
            entity = session.query(KnowledgeEntityModel).filter(
                KnowledgeEntityModel.entity_id == entity_id
            ).first()

            if not entity:
                return False

            entity.status = "invalid"
            entity.invalidated_at = datetime.utcnow()
            entity.metadata["invalidation_reason"] = reason

            session.commit()
            return True

    @staticmethod
    def _entity_model_to_pydantic(model: KnowledgeEntityModel) -> KnowledgeEntity:
        """Convert ORM model to Pydantic model."""
        from ..models.enums import EntityType, EntityStatus

        return KnowledgeEntity(
            entity_id=model.entity_id,
            entity_type=EntityType(model.entity_type),
            text=model.text,
            title=model.title,
            source_doc_id=model.source_doc_id,
            source_doc_title=model.source_doc_title,
            source_span=model.source_span,
            source_level=model.source_level,
            context=model.context,
            domain=model.domain,
            tags=model.tags or [],
            status=EntityStatus(model.status),
            version=model.version,
            superseded_by=model.superseded_by,
            created_at=model.created_at,
            updated_at=model.updated_at,
            invalidated_at=model.invalidated_at,
            quality_scores=model.quality_scores or {},
            metadata=model.metadata or {}
        )

    @staticmethod
    def _candidate_model_to_pydantic(model: KnowledgeCandidateModel) -> KnowledgeCandidate:
        """Convert Candidate ORM model to Pydantic model."""
        from ..models.enums import EntityType, CandidateStatus

        return KnowledgeCandidate(
            candidate_id=model.candidate_id,
            text=model.text,
            suggested_type=EntityType(model.suggested_type),
            source_doc_id=model.source_doc_id,
            source_doc_title=model.source_doc_title,
            source_span=model.source_span,
            confidence_hint=model.confidence_hint,
            detection_rule=model.detection_rule,
            scores=model.scores or {},
            total_score=model.total_score,
            status=CandidateStatus(model.status),
            rejection_reason=model.rejection_reason,
            created_at=model.created_at,
            decided_at=model.decided_at,
            extracted_fields=model.extracted_fields or {}
        )

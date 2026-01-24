"""
EKIP - Enterprise Knowledge Intelligence Platform

A comprehensive system for transforming unstructured documents into
governable, reusable, and reasoning-capable Knowledge Entities.
"""

__version__ = "0.1.0"
__author__ = "EKIP Team"

# Expose main components
from .models import (
    EntityType,
    KnowledgeEntity,
    KnowledgeCandidate,
    Document,
)
from .pipeline import KnowledgeExtractionPipeline
from .repository import PostgresRepository, GraphRepository, VectorRepository
from .query import HybridQueryEngine

__all__ = [
    # Version
    "__version__",
    # Core models
    "EntityType",
    "KnowledgeEntity",
    "KnowledgeCandidate",
    "Document",
    # Pipeline
    "KnowledgeExtractionPipeline",
    # Repositories
    "PostgresRepository",
    "GraphRepository",
    "VectorRepository",
    # Query
    "HybridQueryEngine",
]

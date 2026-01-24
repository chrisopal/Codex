"""Document and Block models for EKIP."""

from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
from uuid import uuid4


class DocumentBlock(BaseModel):
    """
    Output structure from Document Parser.
    Represents a segmented block from the original document.
    """

    block_id: str = Field(default_factory=lambda: f"blk-{uuid4().hex[:8]}")
    text: str = Field(..., description="Text content of the block")
    structure: Dict[str, Any] = Field(
        default_factory=dict,
        description="Structural information (heading_level, list_index, etc.)"
    )
    page: Optional[int] = Field(None, description="Page number in source document")
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "block_id": "blk-001",
                "text": "设备必须每日点检",
                "structure": {
                    "heading_level": 2,
                    "list_index": None
                },
                "page": 3
            }
        }


class Document(BaseModel):
    """
    Represents the original knowledge carrier.
    Does not directly participate in reasoning.
    Only serves as Evidence/Provenance.
    """

    document_id: str = Field(default_factory=lambda: f"doc-{uuid4().hex[:8]}")
    title: str = Field(..., description="Document title")
    source_path: str = Field(..., description="Original file path or URL")
    document_type: str = Field(..., description="MIME type or format (PDF, DOCX, etc.)")
    source_level: str = Field(
        default="Unknown",
        description="Authority level (ISO, SOP, Guideline, etc.)"
    )
    version: Optional[str] = Field(None, description="Document version")
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional document metadata"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "document_id": "doc-12345678",
                "title": "设备点检标准操作规程",
                "source_path": "/uploads/sop-equipment-inspection.pdf",
                "document_type": "application/pdf",
                "source_level": "SOP",
                "version": "v2.1"
            }
        }

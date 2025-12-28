from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Requirement:
    """A single requirement extracted from a tender document."""

    category: str
    description: str
    priority: int = 3
    source: Optional[str] = None


@dataclass
class ScoringItem:
    """A scoring indicator associated with tender evaluation."""

    name: str
    score: float
    notes: str
    source: Optional[str] = None


@dataclass
class DirectoryNode:
    """Represents a planned directory item for the bid response."""

    title: str
    children: List["DirectoryNode"] = field(default_factory=list)
    content_hint: Optional[str] = None

    def add(self, node: "DirectoryNode") -> None:
        self.children.append(node)


@dataclass
class TemplateStyle:
    """Language and formatting presets for different bid contexts."""

    name: str
    tone: str
    paragraph_lead: str
    bullet_style: str
    closing: str


@dataclass
class AnalysisResult:
    """Aggregated result of requirement and scoring extraction."""

    requirements: List[Requirement]
    scoring_items: List[ScoringItem]
    tender_title: str

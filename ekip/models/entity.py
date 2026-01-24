"""Knowledge Entity models for EKIP - The core governance unit."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from uuid import uuid4

from .enums import EntityType, EntityStatus, ObligationLevel


class KnowledgeEntity(BaseModel):
    """
    Base model for all Knowledge Entities.

    CRITICAL PRINCIPLES:
    1. This is the minimum governance unit, NOT a Chunk
    2. Must satisfy ≥3 of: Atomicity, Standalone, Reusability, Verifiability, Governability
    3. Postgres is the ONLY authoritative source
    4. Deletion = Invalidation, NOT physical deletion
    """

    entity_id: str = Field(default_factory=lambda: f"ent-{uuid4().hex[:8]}")
    entity_type: EntityType = Field(..., description="Type of knowledge entity")

    # Core content
    text: str = Field(..., description="Primary text content")
    title: Optional[str] = Field(None, description="Human-readable title")

    # Provenance (MUST be traceable)
    source_doc_id: str = Field(..., description="Source document ID")
    source_doc_title: str = Field(..., description="Source document title")
    source_span: str = Field(..., description="Exact location in source")
    source_level: str = Field(..., description="Authority level of source")

    # Context (supports understanding without source)
    context: Optional[str] = Field(
        None,
        description="Surrounding context needed for interpretation"
    )
    domain: Optional[str] = Field(None, description="Business domain")
    tags: List[str] = Field(default_factory=list, description="Categorization tags")

    # Lifecycle management
    status: EntityStatus = Field(
        default=EntityStatus.ACTIVE,
        description="Current lifecycle status"
    )
    version: int = Field(default=1, description="Version number")
    superseded_by: Optional[str] = Field(
        None,
        description="Entity ID that supersedes this one"
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    invalidated_at: Optional[datetime] = Field(None)

    # Quality metrics (from Candidate Scoring)
    quality_scores: Dict[str, float] = Field(
        default_factory=dict,
        description="Quality dimension scores"
    )

    # Additional metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        json_schema_extra = {
            "example": {
                "entity_id": "ent-abcd1234",
                "entity_type": "Rule",
                "text": "设备必须每日点检",
                "title": "设备日点检要求",
                "source_doc_id": "doc-12345678",
                "source_doc_title": "设备点检SOP",
                "source_span": "p3.l12-l15",
                "source_level": "SOP",
                "domain": "设备管理",
                "status": "active",
                "version": 1
            }
        }


# ============================================================================
# Type-Specific Entity Models (7 Standard Types)
# ============================================================================


class RuleEntity(KnowledgeEntity):
    """
    Rule: Describes "MUST/SHOULD/MUST NOT" constraints.
    Constrains behavior or state, does NOT describe execution steps.
    """

    entity_type: EntityType = Field(default=EntityType.RULE, frozen=True)

    # Rule-specific fields
    condition: Optional[str] = Field(None, description="When this rule applies")
    obligation_level: ObligationLevel = Field(
        default=ObligationLevel.MUST,
        description="Strength of obligation"
    )
    scope: Optional[str] = Field(None, description="Applicability scope")
    exceptions: List[str] = Field(default_factory=list, description="Exceptions to this rule")

    class Config:
        json_schema_extra = {
            "example": {
                "entity_type": "Rule",
                "text": "设备必须每日点检",
                "obligation_level": "must",
                "scope": "所有生产设备",
                "condition": "设备处于运行状态时"
            }
        }


class ProcedureStep(BaseModel):
    """Single step in a procedure."""

    step_number: int
    description: str
    precondition: Optional[str] = None
    expected_output: Optional[str] = None


class ProcedureEntity(KnowledgeEntity):
    """
    Procedure: Describes "HOW TO DO" - executable step sequence.
    Must have clear ordering and multiple steps.
    """

    entity_type: EntityType = Field(default=EntityType.PROCEDURE, frozen=True)

    # Procedure-specific fields
    steps: List[ProcedureStep] = Field(..., description="Ordered list of steps")
    preconditions: List[str] = Field(
        default_factory=list,
        description="Conditions that must be met before starting"
    )
    expected_outputs: List[str] = Field(
        default_factory=list,
        description="Expected results after completion"
    )
    duration_estimate: Optional[str] = Field(None, description="Estimated time to complete")

    class Config:
        json_schema_extra = {
            "example": {
                "entity_type": "Procedure",
                "text": "设备点检步骤：①检查外观 ②记录参数 ③确认签字",
                "steps": [
                    {"step_number": 1, "description": "检查设备外观"},
                    {"step_number": 2, "description": "记录运行参数"},
                    {"step_number": 3, "description": "点检人员确认签字"}
                ]
            }
        }


class PolicyEntity(KnowledgeEntity):
    """
    Policy: Organization-level long-term guiding principles or institutional requirements.
    High abstraction level, does NOT directly guide specific operations.
    """

    entity_type: EntityType = Field(default=EntityType.POLICY, frozen=True)

    # Policy-specific fields
    intent: str = Field(..., description="Purpose and intent of the policy")
    applicability: str = Field(..., description="Who/what this policy applies to")
    enforcement_mechanism: Optional[str] = Field(
        None,
        description="How this policy is enforced"
    )
    effective_date: Optional[datetime] = Field(None)
    review_date: Optional[datetime] = Field(None)

    class Config:
        json_schema_extra = {
            "example": {
                "entity_type": "Policy",
                "text": "公司应建立统一的设备管理制度",
                "intent": "确保设备管理的规范性和一致性",
                "applicability": "全公司所有部门"
            }
        }


class DefinitionEntity(KnowledgeEntity):
    """
    Definition: Authoritative explanation of terms, concepts, or indicators.
    Answers "WHAT IS" and can be frequently referenced.
    """

    entity_type: EntityType = Field(default=EntityType.DEFINITION, frozen=True)

    # Definition-specific fields
    term: str = Field(..., description="The term being defined")
    definition: str = Field(..., description="The authoritative definition")
    synonyms: List[str] = Field(default_factory=list, description="Alternative terms")
    related_terms: List[str] = Field(default_factory=list, description="Related concepts")
    category: Optional[str] = Field(None, description="Category of the term")

    class Config:
        json_schema_extra = {
            "example": {
                "entity_type": "Definition",
                "term": "OEE",
                "definition": "设备综合效率指标，衡量设备有效生产时间的比率",
                "synonyms": ["Overall Equipment Effectiveness", "设备综合效率"]
            }
        }


class MetricEntity(KnowledgeEntity):
    """
    Metric: Describes calculation logic, caliber, and interpretation of indicators.
    Contains formula or calculation rules, strongly depends on caliber consistency.
    """

    entity_type: EntityType = Field(default=EntityType.METRIC, frozen=True)

    # Metric-specific fields
    metric_name: str = Field(..., description="Name of the metric")
    formula: str = Field(..., description="Calculation formula")
    unit: Optional[str] = Field(None, description="Unit of measurement")
    interpretation: str = Field(
        ...,
        description="How to interpret the metric value"
    )
    threshold_good: Optional[float] = Field(None, description="Good performance threshold")
    threshold_bad: Optional[float] = Field(None, description="Poor performance threshold")
    calculation_frequency: Optional[str] = Field(
        None,
        description="How often to calculate (daily, weekly, etc.)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "entity_type": "Metric",
                "metric_name": "OEE",
                "formula": "OEE = 可用率 × 性能效率 × 良品率",
                "unit": "%",
                "interpretation": "值越高表示设备利用越充分",
                "threshold_good": 85.0,
                "threshold_bad": 60.0
            }
        }


class DecisionCondition(BaseModel):
    """Condition for a decision rule."""

    condition: str
    operator: str  # e.g., ">", "<", "==", "contains"
    value: Any


class DecisionAction(BaseModel):
    """Action to take when condition is met."""

    action: str
    priority: Optional[int] = None
    responsible_role: Optional[str] = None


class DecisionEntity(KnowledgeEntity):
    """
    Decision: Describes judgment logic for taking actions under specific conditions.
    Has IF/THEN structure, often used for exception handling.
    """

    entity_type: EntityType = Field(default=EntityType.DECISION, frozen=True)

    # Decision-specific fields
    conditions: List[DecisionCondition] = Field(
        ...,
        description="Conditions that trigger this decision"
    )
    actions: List[DecisionAction] = Field(
        ...,
        description="Actions to take when conditions are met"
    )
    priority: int = Field(default=5, description="Priority level (1=highest, 10=lowest)")
    escalation_required: bool = Field(
        default=False,
        description="Whether escalation is required"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "entity_type": "Decision",
                "text": "若点检异常超过阈值，应立即停机并上报",
                "conditions": [
                    {"condition": "异常次数", "operator": ">", "value": 3}
                ],
                "actions": [
                    {"action": "立即停机", "priority": 1},
                    {"action": "上报主管", "priority": 2}
                ],
                "priority": 1,
                "escalation_required": True
            }
        }


class ConstraintEntity(KnowledgeEntity):
    """
    Constraint: Describes non-violable boundary conditions for systems, processes, or decisions.
    Describes "CANNOT DO WHAT" or "LIMITING CONDITIONS".
    Often used with Rule/Decision.
    """

    entity_type: EntityType = Field(default=EntityType.CONSTRAINT, frozen=True)

    # Constraint-specific fields
    constraint_type: str = Field(
        ...,
        description="Type of constraint (technical, regulatory, safety, etc.)"
    )
    threshold: Optional[str] = Field(None, description="Threshold or limit value")
    rationale: str = Field(..., description="Reason for this constraint")
    consequence: Optional[str] = Field(
        None,
        description="Consequences of violating this constraint"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "entity_type": "Constraint",
                "text": "高温环境下不得进行该操作",
                "constraint_type": "safety",
                "threshold": "环境温度 > 45°C",
                "rationale": "高温可能导致设备损坏或人员伤害",
                "consequence": "可能造成安全事故"
            }
        }


# ============================================================================
# Entity Relationship Model (for Graph DB)
# ============================================================================


class EntityRelationship(BaseModel):
    """
    Represents a relationship between two Knowledge Entities.
    Stored in Graph DB for semantic traversal.
    """

    relationship_id: str = Field(default_factory=lambda: f"rel-{uuid4().hex[:8]}")
    from_entity_id: str
    to_entity_id: str
    relationship_type: str  # RelationType enum value

    # Relationship metadata
    strength: float = Field(default=1.0, ge=0.0, le=1.0, description="Relationship strength")
    context: Optional[str] = Field(None, description="Context of this relationship")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        json_schema_extra = {
            "example": {
                "from_entity_id": "ent-rule-001",
                "to_entity_id": "ent-def-002",
                "relationship_type": "DEPENDS_ON",
                "strength": 0.9,
                "context": "Rule references this definition"
            }
        }

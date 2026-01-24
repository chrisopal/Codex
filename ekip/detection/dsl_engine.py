"""Entity Detection DSL Engine for EKIP.

This engine applies configurable DSL rules to detect potential Knowledge Entities
from text segments and generates Knowledge Candidates (NOT final Entities).

CRITICAL PRINCIPLES:
1. LLM is used for "understanding", not "decision-making"
2. All outputs are Candidates that must pass through Scoring & Decision
3. Rules are decoupled from models - easy to version and evolve
"""

import re
from typing import List, Dict, Any, Optional
from pathlib import Path
import yaml

from ..models.candidate import KnowledgeCandidate
from ..models.enums import EntityType
from ..segmentation.engine import Segment


class EntityDetectionRule:
    """Represents a single entity detection rule from DSL."""

    def __init__(self, rule_config: Dict[str, Any]):
        """
        Initialize detection rule.

        Args:
            rule_config: Rule configuration from YAML DSL
        """
        self.rule_id = rule_config.get("id", "unknown")
        self.when_conditions = rule_config.get("when", {})
        self.then_action = rule_config.get("then", {})
        self.priority = rule_config.get("priority", 5)

    def matches(self, segment: Segment) -> bool:
        """
        Check if this rule matches the segment.

        Returns:
            True if all conditions are satisfied
        """
        text = segment.text

        # Check sentence_contains_any
        if "sentence_contains_any" in self.when_conditions:
            keywords = self.when_conditions["sentence_contains_any"]
            if not any(keyword in text for keyword in keywords):
                return False

        # Check sentence_contains_all
        if "sentence_contains_all" in self.when_conditions:
            keywords = self.when_conditions["sentence_contains_all"]
            if not all(keyword in text for keyword in keywords):
                return False

        # Check sentence_matches_pattern
        if "sentence_matches_pattern" in self.when_conditions:
            pattern = self.when_conditions["sentence_matches_pattern"]
            if not re.search(pattern, text):
                return False

        # Check sequence_markers
        if "sequence_markers" in self.when_conditions:
            markers = self.when_conditions["sequence_markers"]
            if segment.structure_type not in ("list_group", "list_item"):
                return False
            if not any(marker in text for marker in markers):
                return False

        # Check structure_type
        if "structure_type" in self.when_conditions:
            expected = self.when_conditions["structure_type"]
            if segment.structure_type != expected:
                return False

        # Check min_length / max_length
        if "min_length" in self.when_conditions:
            if len(text) < self.when_conditions["min_length"]:
                return False

        if "max_length" in self.when_conditions:
            if len(text) > self.when_conditions["max_length"]:
                return False

        return True

    def get_suggested_type(self) -> EntityType:
        """Get suggested entity type from rule."""
        candidate_type = self.then_action.get("candidate_type", "Rule")
        try:
            return EntityType(candidate_type)
        except ValueError:
            return EntityType.RULE

    def get_confidence_hint(self) -> float:
        """Get confidence hint from rule."""
        return self.then_action.get("confidence_hint", 0.5)


class EntityDetectionEngine:
    """
    DSL-based Entity Detection Engine.

    Loads detection rules from YAML DSL and applies them to segments
    to generate Knowledge Candidates.
    """

    def __init__(self, dsl_path: Optional[Path] = None):
        """
        Initialize detection engine.

        Args:
            dsl_path: Path to DSL YAML file. If None, uses default rules.
        """
        self.rules: List[EntityDetectionRule] = []
        self.version = "1.0"

        if dsl_path:
            self.load_dsl(dsl_path)
        else:
            self._load_default_rules()

    def load_dsl(self, dsl_path: Path) -> None:
        """
        Load detection rules from DSL YAML file.

        Args:
            dsl_path: Path to YAML file

        Raises:
            FileNotFoundError: If DSL file doesn't exist
            ValueError: If DSL format is invalid
        """
        if not dsl_path.exists():
            raise FileNotFoundError(f"DSL file not found: {dsl_path}")

        with open(dsl_path, "r", encoding="utf-8") as f:
            dsl_config = yaml.safe_load(f)

        self._parse_dsl(dsl_config)

    def _parse_dsl(self, dsl_config: Dict[str, Any]) -> None:
        """Parse DSL configuration and create rules."""
        self.version = dsl_config.get("entity_detection", {}).get("version", "1.0")

        rules_config = dsl_config.get("entity_detection", {}).get("rules", [])
        self.rules = []

        for idx, rule_config in enumerate(rules_config):
            if "id" not in rule_config:
                rule_config["id"] = f"rule_{idx}"
            self.rules.append(EntityDetectionRule(rule_config))

        # Sort by priority (lower number = higher priority)
        self.rules.sort(key=lambda r: r.priority)

    def _load_default_rules(self) -> None:
        """Load default built-in rules."""
        default_dsl = {
            "entity_detection": {
                "version": "1.0",
                "rules": [
                    {
                        "id": "rule_mandatory",
                        "when": {
                            "sentence_contains_any": ["必须", "应当", "禁止", "不得", "shall", "must"]
                        },
                        "then": {
                            "candidate_type": "Rule",
                            "confidence_hint": 0.8
                        },
                        "priority": 1
                    },
                    {
                        "id": "procedure_sequence",
                        "when": {
                            "sequence_markers": ["步骤", "Step", "①", "②", "③", "1.", "2.", "3."]
                        },
                        "then": {
                            "candidate_type": "Procedure",
                            "confidence_hint": 0.75
                        },
                        "priority": 2
                    },
                    {
                        "id": "definition_pattern",
                        "when": {
                            "sentence_matches_pattern": r"(.+)[是指|定义为|表示|means|refers to](.+)"
                        },
                        "then": {
                            "candidate_type": "Definition",
                            "confidence_hint": 0.7
                        },
                        "priority": 3
                    },
                    {
                        "id": "metric_formula",
                        "when": {
                            "sentence_contains_any": ["=", "计算公式", "formula", "×", "÷"]
                        },
                        "then": {
                            "candidate_type": "Metric",
                            "confidence_hint": 0.7
                        },
                        "priority": 3
                    },
                    {
                        "id": "decision_conditional",
                        "when": {
                            "sentence_contains_any": ["如果", "若", "when", "if", "则", "应立即"]
                        },
                        "then": {
                            "candidate_type": "Decision",
                            "confidence_hint": 0.65
                        },
                        "priority": 4
                    },
                    {
                        "id": "policy_institutional",
                        "when": {
                            "sentence_contains_any": ["公司应", "企业应", "建立", "制度", "policy", "shall establish"]
                        },
                        "then": {
                            "candidate_type": "Policy",
                            "confidence_hint": 0.6
                        },
                        "priority": 4
                    }
                ]
            }
        }
        self._parse_dsl(default_dsl)

    def detect(
        self,
        segment: Segment,
        source_doc_id: str,
        source_doc_title: str,
        use_llm: bool = False
    ) -> Optional[KnowledgeCandidate]:
        """
        Detect if segment contains a potential Knowledge Entity.

        Args:
            segment: Text segment to analyze
            source_doc_id: Source document ID
            source_doc_title: Source document title
            use_llm: Whether to use LLM for enhanced understanding (optional)

        Returns:
            KnowledgeCandidate if detected, None otherwise
        """
        # Try to match against rules
        for rule in self.rules:
            if rule.matches(segment):
                return self._create_candidate(
                    segment=segment,
                    source_doc_id=source_doc_id,
                    source_doc_title=source_doc_title,
                    suggested_type=rule.get_suggested_type(),
                    confidence_hint=rule.get_confidence_hint(),
                    detection_rule=rule.rule_id
                )

        # If no rule matches and LLM is enabled, could use LLM here
        # For now, return None if no rule matches
        return None

    def detect_batch(
        self,
        segments: List[Segment],
        source_doc_id: str,
        source_doc_title: str,
        use_llm: bool = False
    ) -> List[KnowledgeCandidate]:
        """
        Detect candidates from multiple segments.

        Args:
            segments: List of segments
            source_doc_id: Source document ID
            source_doc_title: Source document title
            use_llm: Whether to use LLM

        Returns:
            List of detected KnowledgeCandidates
        """
        candidates = []

        for segment in segments:
            candidate = self.detect(
                segment=segment,
                source_doc_id=source_doc_id,
                source_doc_title=source_doc_title,
                use_llm=use_llm
            )
            if candidate:
                candidates.append(candidate)

        return candidates

    def _create_candidate(
        self,
        segment: Segment,
        source_doc_id: str,
        source_doc_title: str,
        suggested_type: EntityType,
        confidence_hint: float,
        detection_rule: str
    ) -> KnowledgeCandidate:
        """Create a KnowledgeCandidate from detection results."""
        # Construct source span
        if segment.page_range:
            source_span = f"p{segment.page_range[0]}-p{segment.page_range[1]}"
        else:
            source_span = f"blocks:{','.join(segment.block_ids[:3])}"

        return KnowledgeCandidate(
            text=segment.text,
            suggested_type=suggested_type,
            source_doc_id=source_doc_id,
            source_doc_title=source_doc_title,
            source_span=source_span,
            confidence_hint=confidence_hint,
            detection_rule=detection_rule,
            extracted_fields={
                "segment_structure_type": segment.structure_type,
                "heading_context": segment.heading,
                "segment_metadata": segment.metadata
            }
        )

    def add_rule(self, rule_config: Dict[str, Any]) -> None:
        """
        Add a new detection rule dynamically.

        Args:
            rule_config: Rule configuration dictionary
        """
        rule = EntityDetectionRule(rule_config)
        self.rules.append(rule)
        self.rules.sort(key=lambda r: r.priority)

    def get_statistics(self) -> Dict[str, Any]:
        """Get statistics about loaded rules."""
        type_counts = {}
        for rule in self.rules:
            entity_type = rule.get_suggested_type().value
            type_counts[entity_type] = type_counts.get(entity_type, 0) + 1

        return {
            "version": self.version,
            "total_rules": len(self.rules),
            "rules_by_type": type_counts
        }

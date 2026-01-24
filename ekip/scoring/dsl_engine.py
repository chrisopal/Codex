"""Candidate Scoring DSL Engine for EKIP.

Evaluates Knowledge Candidates across multiple quality dimensions
using configurable DSL rules.

CRITICAL PRINCIPLES:
1. Scoring provides input to Decision Engine, does NOT make decisions
2. All dimensions and weights are configurable via DSL
3. Scoring logic is decoupled from LLM (though LLM can assist)
4. Must be explainable and auditable
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
import yaml
import re

from ..models.candidate import KnowledgeCandidate
from ..models.enums import SourceLevel


class ScoringDimension:
    """Represents a single scoring dimension from DSL."""

    def __init__(self, name: str, config: Dict[str, Any]):
        """
        Initialize scoring dimension.

        Args:
            name: Dimension name (e.g., "atomicity", "independence")
            config: Dimension configuration from DSL
        """
        self.name = name
        self.weight = config.get("weight", 0.2)
        self.rules = config.get("rule", [])

    def score(self, candidate: KnowledgeCandidate) -> float:
        """
        Calculate score for this dimension.

        Returns:
            Score between 0.0 and 1.0
        """
        # Apply rules sequentially, return first match
        for rule in self.rules:
            if self._evaluate_condition(rule.get("if", ""), candidate):
                return rule.get("score", 0.5)

        # Default score if no rule matches
        return 0.5

    def _evaluate_condition(self, condition: str, candidate: KnowledgeCandidate) -> bool:
        """
        Evaluate a condition expression.

        Supports:
        - sentence_count <= N
        - word_count >= N
        - requires_external_reference == false
        - source_level in ["SOP", "ISO"]
        - has_formula == true
        - etc.
        """
        if not condition:
            return False

        # sentence_count
        if "sentence_count" in condition:
            sentence_count = self._count_sentences(candidate.text)
            return self._eval_comparison(condition, sentence_count, "sentence_count")

        # word_count
        if "word_count" in condition:
            word_count = len(candidate.text.split())
            return self._eval_comparison(condition, word_count, "word_count")

        # requires_external_reference
        if "requires_external_reference" in condition:
            requires_ref = self._requires_external_reference(candidate.text)
            if "== false" in condition or "is false" in condition:
                return not requires_ref
            elif "== true" in condition or "is true" in condition:
                return requires_ref

        # source_level check
        if "source_level in" in condition:
            match = re.search(r'source_level in \[(.*?)\]', condition)
            if match:
                allowed_levels = [s.strip(' "\'') for s in match.group(1).split(",")]
                # Get source level from candidate's extracted fields or metadata
                # For now, we'll need to pass this through somehow
                return True  # Placeholder

        # has_formula
        if "has_formula" in condition:
            has_formula = self._has_formula(candidate.text)
            if "== true" in condition or "is true" in condition:
                return has_formula
            elif "== false" in condition or "is false" in condition:
                return not has_formula

        return False

    @staticmethod
    def _eval_comparison(condition: str, value: int, var_name: str) -> bool:
        """Evaluate numeric comparison."""
        if f"{var_name} <=" in condition:
            match = re.search(rf"{var_name} <= (\d+)", condition)
            if match:
                return value <= int(match.group(1))

        if f"{var_name} <" in condition and "<=" not in condition:
            match = re.search(rf"{var_name} < (\d+)", condition)
            if match:
                return value < int(match.group(1))

        if f"{var_name} >=" in condition:
            match = re.search(rf"{var_name} >= (\d+)", condition)
            if match:
                return value >= int(match.group(1))

        if f"{var_name} >" in condition and ">=" not in condition:
            match = re.search(rf"{var_name} > (\d+)", condition)
            if match:
                return value > int(match.group(1))

        if f"{var_name} ==" in condition:
            match = re.search(rf"{var_name} == (\d+)", condition)
            if match:
                return value == int(match.group(1))

        return False

    @staticmethod
    def _count_sentences(text: str) -> int:
        """Count sentences in text."""
        # Simple sentence counting
        sentences = re.split(r'[。.!?！？]+', text)
        return len([s for s in sentences if s.strip()])

    @staticmethod
    def _requires_external_reference(text: str) -> bool:
        """Check if text requires external reference to understand."""
        # Heuristic: contains pronouns or references
        reference_markers = ["它", "其", "该", "this", "that", "it", "these", "those", "上述", "前述"]
        return any(marker in text for marker in reference_markers)

    @staticmethod
    def _has_formula(text: str) -> bool:
        """Check if text contains a formula."""
        formula_markers = ["=", "×", "÷", "+", "-", "formula", "公式"]
        return any(marker in text for marker in formula_markers)


class CandidateScoringEngine:
    """
    DSL-based Candidate Scoring Engine.

    Evaluates Knowledge Candidates across multiple dimensions
    and provides quality scores.
    """

    def __init__(self, dsl_path: Optional[Path] = None):
        """
        Initialize scoring engine.

        Args:
            dsl_path: Path to scoring DSL YAML file
        """
        self.dimensions: Dict[str, ScoringDimension] = {}
        self.version = "1.0"
        self.accept_threshold = 0.75
        self.review_threshold = 0.55

        if dsl_path:
            self.load_dsl(dsl_path)
        else:
            self._load_default_scoring()

    def load_dsl(self, dsl_path: Path) -> None:
        """
        Load scoring rules from DSL YAML file.

        Args:
            dsl_path: Path to YAML file

        Raises:
            FileNotFoundError: If DSL file doesn't exist
        """
        if not dsl_path.exists():
            raise FileNotFoundError(f"DSL file not found: {dsl_path}")

        with open(dsl_path, "r", encoding="utf-8") as f:
            dsl_config = yaml.safe_load(f)

        self._parse_dsl(dsl_config)

    def _parse_dsl(self, dsl_config: Dict[str, Any]) -> None:
        """Parse DSL configuration."""
        config = dsl_config.get("candidate_scoring", {})

        self.version = config.get("version", "1.0")

        # Parse dimensions
        dimensions_config = config.get("dimensions", {})
        self.dimensions = {}

        for dim_name, dim_config in dimensions_config.items():
            self.dimensions[dim_name] = ScoringDimension(dim_name, dim_config)

        # Parse decision thresholds
        decision_config = config.get("decision", {})
        self.accept_threshold = decision_config.get("accept_threshold", 0.75)
        self.review_threshold = decision_config.get("review_threshold", 0.55)

    def _load_default_scoring(self) -> None:
        """Load default scoring configuration."""
        default_dsl = {
            "candidate_scoring": {
                "version": "1.0",
                "dimensions": {
                    "atomicity": {
                        "weight": 0.25,
                        "rule": [
                            {"if": "sentence_count <= 2", "score": 1.0},
                            {"if": "sentence_count <= 4", "score": 0.7},
                            {"if": "sentence_count > 4", "score": 0.4}
                        ]
                    },
                    "independence": {
                        "weight": 0.25,
                        "rule": [
                            {"if": "requires_external_reference == false", "score": 1.0},
                            {"if": "requires_external_reference == true", "score": 0.5}
                        ]
                    },
                    "reusability": {
                        "weight": 0.20,
                        "rule": [
                            {"if": "word_count >= 10", "score": 0.8},
                            {"if": "word_count >= 5", "score": 0.6},
                            {"if": "word_count < 5", "score": 0.3}
                        ]
                    },
                    "authority": {
                        "weight": 0.15,
                        "rule": [
                            {"if": "source_level in ['ISO', 'SOP']", "score": 1.0},
                            {"if": "source_level in ['Guideline']", "score": 0.7},
                            {"if": "source_level in ['Internal']", "score": 0.5}
                        ]
                    },
                    "specificity": {
                        "weight": 0.15,
                        "rule": [
                            {"if": "has_formula == true", "score": 0.9},
                            {"if": "word_count >= 15", "score": 0.7},
                            {"if": "word_count >= 8", "score": 0.5}
                        ]
                    }
                },
                "decision": {
                    "accept_threshold": 0.75,
                    "review_threshold": 0.55
                }
            }
        }
        self._parse_dsl(default_dsl)

    def score(self, candidate: KnowledgeCandidate) -> KnowledgeCandidate:
        """
        Score a Knowledge Candidate across all dimensions.

        Args:
            candidate: Candidate to score

        Returns:
            Updated candidate with scores populated
        """
        dimension_scores = {}
        total_weight = 0.0
        weighted_sum = 0.0

        for dim_name, dimension in self.dimensions.items():
            score = dimension.score(candidate)
            dimension_scores[dim_name] = score

            weighted_sum += score * dimension.weight
            total_weight += dimension.weight

        # Calculate total score
        if total_weight > 0:
            total_score = weighted_sum / total_weight
        else:
            total_score = 0.5

        # Update candidate
        candidate.scores = dimension_scores
        candidate.total_score = total_score

        return candidate

    def score_batch(
        self,
        candidates: List[KnowledgeCandidate]
    ) -> List[KnowledgeCandidate]:
        """
        Score multiple candidates.

        Args:
            candidates: List of candidates to score

        Returns:
            List of scored candidates
        """
        return [self.score(candidate) for candidate in candidates]

    def get_recommendation(self, candidate: KnowledgeCandidate) -> str:
        """
        Get recommendation based on score.

        Args:
            candidate: Scored candidate

        Returns:
            Recommendation: "accept", "review", or "reject"
        """
        if candidate.total_score is None:
            return "review"

        if candidate.total_score >= self.accept_threshold:
            return "accept"
        elif candidate.total_score >= self.review_threshold:
            return "review"
        else:
            return "reject"

    def explain_score(self, candidate: KnowledgeCandidate) -> Dict[str, Any]:
        """
        Provide detailed explanation of score.

        Args:
            candidate: Scored candidate

        Returns:
            Dictionary with score explanation
        """
        if not candidate.scores:
            return {"error": "Candidate has not been scored yet"}

        explanation = {
            "total_score": candidate.total_score,
            "recommendation": self.get_recommendation(candidate),
            "dimension_breakdown": []
        }

        for dim_name, score in candidate.scores.items():
            if dim_name in self.dimensions:
                dimension = self.dimensions[dim_name]
                explanation["dimension_breakdown"].append({
                    "dimension": dim_name,
                    "score": score,
                    "weight": dimension.weight,
                    "weighted_contribution": score * dimension.weight
                })

        return explanation

    def get_statistics(self) -> Dict[str, Any]:
        """Get scoring engine statistics."""
        return {
            "version": self.version,
            "dimensions": list(self.dimensions.keys()),
            "total_dimensions": len(self.dimensions),
            "accept_threshold": self.accept_threshold,
            "review_threshold": self.review_threshold,
            "weights": {
                name: dim.weight
                for name, dim in self.dimensions.items()
            }
        }

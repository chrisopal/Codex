"""Decision Engine for EKIP.

Makes final decisions on whether Knowledge Candidates should become
Knowledge Entities.

CRITICAL PRINCIPLES:
1. This is the ONLY component that makes the accept/reject decision
2. LLM provides input but does NOT make the decision
3. All decisions must be explainable and auditable
4. Rejection reasons must be recorded
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum

from ..models.candidate import KnowledgeCandidate, CandidateStatus
from ..models.entity import KnowledgeEntity


class DecisionReason(str, Enum):
    """Reasons for decision outcomes."""

    SCORE_ACCEPTED = "score_above_accept_threshold"
    SCORE_NEEDS_REVIEW = "score_requires_human_review"
    SCORE_REJECTED = "score_below_reject_threshold"
    DUPLICATE_DETECTED = "duplicate_entity_exists"
    CONFLICT_DETECTED = "conflicts_with_existing_entity"
    INSUFFICIENT_QUALITY = "quality_dimensions_insufficient"
    MANUAL_OVERRIDE = "manual_decision_override"


class DecisionResult:
    """Result of a decision on a Knowledge Candidate."""

    def __init__(
        self,
        candidate: KnowledgeCandidate,
        decision: CandidateStatus,
        reason: DecisionReason,
        explanation: Optional[str] = None,
        conflicting_entities: Optional[List[str]] = None
    ):
        """
        Initialize decision result.

        Args:
            candidate: The candidate that was evaluated
            decision: Final decision status
            reason: Primary reason for decision
            explanation: Detailed explanation
            conflicting_entities: List of entity IDs that conflict (if any)
        """
        self.candidate = candidate
        self.decision = decision
        self.reason = reason
        self.explanation = explanation or reason.value
        self.conflicting_entities = conflicting_entities or []
        self.decided_at = datetime.utcnow()


class DecisionEngine:
    """
    Makes final decisions on Knowledge Candidates.

    Applies business rules and thresholds to determine if a candidate
    should be accepted, rejected, or sent for human review.
    """

    def __init__(
        self,
        accept_threshold: float = 0.75,
        review_threshold: float = 0.55,
        enable_duplicate_detection: bool = True,
        enable_conflict_detection: bool = True
    ):
        """
        Initialize Decision Engine.

        Args:
            accept_threshold: Minimum score for automatic acceptance
            review_threshold: Minimum score to avoid automatic rejection
            enable_duplicate_detection: Check for duplicate entities
            enable_conflict_detection: Check for conflicts with existing entities
        """
        self.accept_threshold = accept_threshold
        self.review_threshold = review_threshold
        self.enable_duplicate_detection = enable_duplicate_detection
        self.enable_conflict_detection = enable_conflict_detection

        # In-memory store for demonstration (in production, query from repository)
        self._existing_entities: List[KnowledgeEntity] = []

    def decide(
        self,
        candidate: KnowledgeCandidate,
        existing_entities: Optional[List[KnowledgeEntity]] = None
    ) -> DecisionResult:
        """
        Make a decision on a single Knowledge Candidate.

        Args:
            candidate: Candidate to evaluate
            existing_entities: Existing entities to check against (optional)

        Returns:
            DecisionResult with final decision
        """
        if existing_entities is not None:
            self._existing_entities = existing_entities

        # Check if candidate has been scored
        if candidate.total_score is None:
            return DecisionResult(
                candidate=candidate,
                decision=CandidateStatus.REVIEW_REQUIRED,
                reason=DecisionReason.SCORE_NEEDS_REVIEW,
                explanation="Candidate has not been scored"
            )

        # Check for duplicates
        if self.enable_duplicate_detection:
            duplicate_result = self._check_duplicates(candidate)
            if duplicate_result:
                return duplicate_result

        # Check for conflicts
        if self.enable_conflict_detection:
            conflict_result = self._check_conflicts(candidate)
            if conflict_result:
                return conflict_result

        # Make decision based on score
        score = candidate.total_score

        if score >= self.accept_threshold:
            # Automatic acceptance
            candidate.status = CandidateStatus.ACCEPTED
            candidate.decided_at = datetime.utcnow()

            return DecisionResult(
                candidate=candidate,
                decision=CandidateStatus.ACCEPTED,
                reason=DecisionReason.SCORE_ACCEPTED,
                explanation=f"Score {score:.2f} meets acceptance threshold {self.accept_threshold}"
            )

        elif score >= self.review_threshold:
            # Human review required
            candidate.status = CandidateStatus.REVIEW_REQUIRED
            candidate.decided_at = datetime.utcnow()

            return DecisionResult(
                candidate=candidate,
                decision=CandidateStatus.REVIEW_REQUIRED,
                reason=DecisionReason.SCORE_NEEDS_REVIEW,
                explanation=f"Score {score:.2f} requires human review (between {self.review_threshold} and {self.accept_threshold})"
            )

        else:
            # Automatic rejection
            candidate.status = CandidateStatus.REJECTED
            candidate.decided_at = datetime.utcnow()
            candidate.rejection_reason = f"Score {score:.2f} below review threshold {self.review_threshold}"

            return DecisionResult(
                candidate=candidate,
                decision=CandidateStatus.REJECTED,
                reason=DecisionReason.SCORE_REJECTED,
                explanation=candidate.rejection_reason
            )

    def decide_batch(
        self,
        candidates: List[KnowledgeCandidate],
        existing_entities: Optional[List[KnowledgeEntity]] = None
    ) -> List[DecisionResult]:
        """
        Make decisions on multiple candidates.

        Args:
            candidates: List of candidates to evaluate
            existing_entities: Existing entities to check against

        Returns:
            List of DecisionResults
        """
        if existing_entities is not None:
            self._existing_entities = existing_entities

        return [self.decide(candidate) for candidate in candidates]

    def _check_duplicates(
        self,
        candidate: KnowledgeCandidate
    ) -> Optional[DecisionResult]:
        """
        Check if candidate is a duplicate of existing entity.

        Uses simple text similarity for now. In production, would use
        more sophisticated methods (embeddings, semantic similarity, etc.)
        """
        for entity in self._existing_entities:
            # Simple exact match check
            if self._is_duplicate(candidate.text, entity.text):
                candidate.status = CandidateStatus.REJECTED
                candidate.decided_at = datetime.utcnow()
                candidate.rejection_reason = f"Duplicate of entity {entity.entity_id}"

                return DecisionResult(
                    candidate=candidate,
                    decision=CandidateStatus.REJECTED,
                    reason=DecisionReason.DUPLICATE_DETECTED,
                    explanation=f"Text matches existing entity {entity.entity_id}",
                    conflicting_entities=[entity.entity_id]
                )

        return None

    def _check_conflicts(
        self,
        candidate: KnowledgeCandidate
    ) -> Optional[DecisionResult]:
        """
        Check if candidate conflicts with existing entities.

        For Rules and Constraints, check for logical conflicts.
        For now, this is a placeholder - would use LLM or logic engine.
        """
        # This would be more sophisticated in production
        # For example:
        # - Rules that contradict each other
        # - Metrics with different formulas for same indicator
        # - Definitions that differ for same term

        conflicting_entities = []

        for entity in self._existing_entities:
            if self._has_conflict(candidate, entity):
                conflicting_entities.append(entity.entity_id)

        if conflicting_entities:
            # Don't auto-reject on conflict, send for review
            candidate.status = CandidateStatus.REVIEW_REQUIRED
            candidate.decided_at = datetime.utcnow()

            return DecisionResult(
                candidate=candidate,
                decision=CandidateStatus.REVIEW_REQUIRED,
                reason=DecisionReason.CONFLICT_DETECTED,
                explanation=f"Potential conflicts with {len(conflicting_entities)} existing entities",
                conflicting_entities=conflicting_entities
            )

        return None

    @staticmethod
    def _is_duplicate(text1: str, text2: str, threshold: float = 0.95) -> bool:
        """
        Check if two texts are duplicates.

        Simple implementation - in production would use better similarity.
        """
        # Normalize texts
        t1 = text1.strip().lower()
        t2 = text2.strip().lower()

        # Exact match
        if t1 == t2:
            return True

        # Simple character-level similarity
        if len(t1) == 0 or len(t2) == 0:
            return False

        # Count matching characters
        matching = sum(c1 == c2 for c1, c2 in zip(t1, t2))
        similarity = matching / max(len(t1), len(t2))

        return similarity >= threshold

    @staticmethod
    def _has_conflict(
        candidate: KnowledgeCandidate,
        entity: KnowledgeEntity
    ) -> bool:
        """
        Check if candidate conflicts with existing entity.

        Placeholder - would use more sophisticated logic in production.
        """
        # Only check same type
        if candidate.suggested_type.value != entity.entity_type.value:
            return False

        # For Rules, check for contradictions
        # For Definitions, check if defining same term differently
        # For Metrics, check if same metric with different formula
        # etc.

        # Simplified: check for negation keywords
        negation_pairs = [
            ("必须", "禁止"),
            ("应当", "不得"),
            ("must", "must not"),
            ("shall", "shall not")
        ]

        candidate_text = candidate.text.lower()
        entity_text = entity.text.lower()

        for word1, word2 in negation_pairs:
            if (word1 in candidate_text and word2 in entity_text) or \
               (word2 in candidate_text and word1 in entity_text):
                return True

        return False

    def manual_override(
        self,
        candidate: KnowledgeCandidate,
        decision: CandidateStatus,
        reason: str
    ) -> DecisionResult:
        """
        Allow manual override of automatic decision.

        Args:
            candidate: Candidate to override
            decision: New decision status
            reason: Reason for override

        Returns:
            DecisionResult with manual decision
        """
        candidate.status = decision
        candidate.decided_at = datetime.utcnow()

        if decision == CandidateStatus.REJECTED:
            candidate.rejection_reason = reason

        return DecisionResult(
            candidate=candidate,
            decision=decision,
            reason=DecisionReason.MANUAL_OVERRIDE,
            explanation=reason
        )

    def get_statistics(
        self,
        decisions: List[DecisionResult]
    ) -> Dict[str, Any]:
        """
        Get statistics about decisions.

        Args:
            decisions: List of decision results

        Returns:
            Statistics dictionary
        """
        total = len(decisions)
        if total == 0:
            return {"total": 0}

        accepted = sum(1 for d in decisions if d.decision == CandidateStatus.ACCEPTED)
        rejected = sum(1 for d in decisions if d.decision == CandidateStatus.REJECTED)
        review = sum(1 for d in decisions if d.decision == CandidateStatus.REVIEW_REQUIRED)

        reason_counts = {}
        for decision in decisions:
            reason = decision.reason.value
            reason_counts[reason] = reason_counts.get(reason, 0) + 1

        return {
            "total": total,
            "accepted": accepted,
            "rejected": rejected,
            "review_required": review,
            "acceptance_rate": accepted / total if total > 0 else 0,
            "rejection_rate": rejected / total if total > 0 else 0,
            "review_rate": review / total if total > 0 else 0,
            "reasons": reason_counts
        }

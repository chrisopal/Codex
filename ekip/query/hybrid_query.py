"""Hybrid Query Engine for EKIP.

Combines Graph traversal, Postgres retrieval, and Vector similarity search
to answer queries about Knowledge Entities.

Query Execution Path:
User Query → Intent Resolver → Graph Traversal → Postgres Entity Load →
Vector Recall (补充) → LLM Synthesis
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum

from ..models.entity import KnowledgeEntity
from ..models.enums import EntityType
from ..repository.postgres import PostgresRepository
from ..repository.graph import GraphRepository
from ..repository.vector import VectorRepository


class QueryIntent(str, Enum):
    """Types of query intents."""

    FIND_BY_TYPE = "find_by_type"  # "Find all Rules about X"
    FIND_RELATED = "find_related"  # "What depends on X?"
    FIND_SIMILAR = "find_similar"  # "Find similar to X"
    FIND_CONFLICTS = "find_conflicts"  # "What conflicts with X?"
    SEMANTIC_SEARCH = "semantic_search"  # "Find entities about X"
    HYBRID_SEARCH = "hybrid_search"  # Combination


@dataclass
class QueryResult:
    """Result of a hybrid query."""

    entities: List[KnowledgeEntity]
    total_count: int
    query_intent: QueryIntent
    execution_path: List[str]
    metadata: Dict[str, Any]


class HybridQueryEngine:
    """
    Hybrid query engine combining multiple retrieval strategies.

    CRITICAL PRINCIPLES:
    1. Postgres is always the authoritative source
    2. Graph provides semantic traversal
    3. Vector provides similarity search
    4. Results are de-duplicated and ranked
    """

    def __init__(
        self,
        postgres_repo: PostgresRepository,
        graph_repo: Optional[GraphRepository] = None,
        vector_repo: Optional[VectorRepository] = None
    ):
        """
        Initialize hybrid query engine.

        Args:
            postgres_repo: Postgres repository (required)
            graph_repo: Graph repository (optional)
            vector_repo: Vector repository (optional)
        """
        self.postgres = postgres_repo
        self.graph = graph_repo
        self.vector = vector_repo

    def query(
        self,
        query_text: str,
        entity_type: Optional[EntityType] = None,
        domain: Optional[str] = None,
        limit: int = 10,
        use_graph: bool = True,
        use_vector: bool = True
    ) -> QueryResult:
        """
        Execute a hybrid query.

        Args:
            query_text: Natural language query
            entity_type: Filter by entity type
            domain: Filter by domain
            limit: Maximum results
            use_graph: Use graph traversal
            use_vector: Use vector similarity

        Returns:
            QueryResult with entities and metadata
        """
        execution_path = ["intent_resolution"]
        metadata = {}

        # Step 1: Resolve intent
        intent = self._resolve_intent(query_text, entity_type)
        execution_path.append(f"intent={intent.value}")

        # Step 2: Execute based on intent
        entity_ids_with_scores = []

        if intent == QueryIntent.SEMANTIC_SEARCH and use_vector and self.vector:
            # Use vector search
            execution_path.append("vector_search")
            vector_results = self.vector.search_similar(
                query_text=query_text,
                entity_type=entity_type.value if entity_type else None,
                domain=domain,
                top_k=limit * 2  # Get more for deduplication
            )

            entity_ids_with_scores = [
                (r["entity_id"], r["similarity"])
                for r in vector_results
            ]
            metadata["vector_results_count"] = len(vector_results)

        elif intent == QueryIntent.FIND_BY_TYPE:
            # Use postgres direct query
            execution_path.append("postgres_type_filter")
            entities = self.postgres.get_active_entities(
                entity_type=entity_type.value if entity_type else None,
                domain=domain,
                limit=limit
            )
            entity_ids_with_scores = [(e.entity_id, 1.0) for e in entities]
            metadata["postgres_results_count"] = len(entities)

        elif intent in (QueryIntent.FIND_RELATED, QueryIntent.FIND_CONFLICTS) and use_graph and self.graph:
            # Use graph traversal - first need to find seed entity
            execution_path.append("graph_traversal")

            # Try to find seed entity by similarity
            if use_vector and self.vector:
                seed_results = self.vector.search_similar(
                    query_text=query_text,
                    top_k=1
                )
                if seed_results:
                    seed_entity_id = seed_results[0]["entity_id"]
                    execution_path.append(f"seed={seed_entity_id}")

                    # Traverse graph
                    if intent == QueryIntent.FIND_CONFLICTS:
                        related = self.graph.find_conflicts(seed_entity_id)
                    else:
                        related = self.graph.get_related_entities(
                            seed_entity_id,
                            max_depth=2
                        )

                    entity_ids_with_scores = [
                        (r["entity_id"], r.get("relationship", {}).get("strength", 1.0))
                        for r in related
                    ]
                    metadata["graph_results_count"] = len(related)

        else:
            # Hybrid: combine vector and graph
            execution_path.append("hybrid_search")

            # Vector search first
            if use_vector and self.vector:
                vector_results = self.vector.search_similar(
                    query_text=query_text,
                    entity_type=entity_type.value if entity_type else None,
                    domain=domain,
                    top_k=limit
                )
                entity_ids_with_scores.extend([
                    (r["entity_id"], r["similarity"])
                    for r in vector_results
                ])
                metadata["vector_results_count"] = len(vector_results)

        # Step 3: Load full entities from Postgres (authoritative source)
        execution_path.append("postgres_load")
        entity_map = {}

        for entity_id, score in entity_ids_with_scores:
            if entity_id not in entity_map:
                entity = self.postgres.get_entity(entity_id)
                if entity and entity.status.value == "active":
                    entity_map[entity_id] = (entity, score)

        # Step 4: Rank and limit results
        execution_path.append("ranking")
        sorted_entities = sorted(
            entity_map.values(),
            key=lambda x: x[1],
            reverse=True
        )[:limit]

        final_entities = [entity for entity, score in sorted_entities]

        metadata["final_count"] = len(final_entities)
        metadata["deduplication_savings"] = len(entity_ids_with_scores) - len(entity_map)

        return QueryResult(
            entities=final_entities,
            total_count=len(final_entities),
            query_intent=intent,
            execution_path=execution_path,
            metadata=metadata
        )

    def find_entity_by_id(self, entity_id: str) -> Optional[KnowledgeEntity]:
        """
        Find a specific entity by ID.

        Args:
            entity_id: Entity ID

        Returns:
            KnowledgeEntity or None
        """
        return self.postgres.get_entity(entity_id)

    def find_related_entities(
        self,
        entity_id: str,
        relationship_type: Optional[str] = None,
        max_depth: int = 1
    ) -> QueryResult:
        """
        Find entities related to a given entity.

        Args:
            entity_id: Source entity ID
            relationship_type: Filter by relationship type
            max_depth: Maximum traversal depth

        Returns:
            QueryResult with related entities
        """
        execution_path = ["find_related"]

        if not self.graph:
            # Fallback to vector similarity if no graph
            execution_path.append("fallback_to_vector")
            source_entity = self.postgres.get_entity(entity_id)

            if not source_entity or not self.vector:
                return QueryResult(
                    entities=[],
                    total_count=0,
                    query_intent=QueryIntent.FIND_RELATED,
                    execution_path=execution_path,
                    metadata={"error": "No graph or vector repository available"}
                )

            vector_results = self.vector.search_by_entity(
                entity=source_entity,
                top_k=10
            )

            entity_ids = [r["entity_id"] for r in vector_results]
        else:
            # Use graph traversal
            execution_path.append("graph_traversal")

            from ..models.enums import RelationType
            rel_type = RelationType(relationship_type) if relationship_type else None

            related = self.graph.get_related_entities(
                entity_id=entity_id,
                relationship_type=rel_type,
                max_depth=max_depth
            )

            entity_ids = [r["entity_id"] for r in related]

        # Load entities from Postgres
        execution_path.append("postgres_load")
        entities = []
        for eid in entity_ids:
            entity = self.postgres.get_entity(eid)
            if entity:
                entities.append(entity)

        return QueryResult(
            entities=entities,
            total_count=len(entities),
            query_intent=QueryIntent.FIND_RELATED,
            execution_path=execution_path,
            metadata={"relationship_type": relationship_type}
        )

    def find_similar_entities(
        self,
        entity_id: str,
        top_k: int = 10
    ) -> QueryResult:
        """
        Find entities similar to a given entity.

        Args:
            entity_id: Source entity ID
            top_k: Number of results

        Returns:
            QueryResult with similar entities
        """
        execution_path = ["find_similar"]

        # Get source entity
        source_entity = self.postgres.get_entity(entity_id)
        if not source_entity:
            return QueryResult(
                entities=[],
                total_count=0,
                query_intent=QueryIntent.FIND_SIMILAR,
                execution_path=execution_path,
                metadata={"error": "Entity not found"}
            )

        if not self.vector:
            return QueryResult(
                entities=[],
                total_count=0,
                query_intent=QueryIntent.FIND_SIMILAR,
                execution_path=execution_path,
                metadata={"error": "Vector repository not available"}
            )

        # Vector similarity search
        execution_path.append("vector_similarity")
        vector_results = self.vector.search_by_entity(
            entity=source_entity,
            top_k=top_k,
            exclude_self=True
        )

        # Load entities
        execution_path.append("postgres_load")
        entities = []
        for result in vector_results:
            entity = self.postgres.get_entity(result["entity_id"])
            if entity:
                entities.append(entity)

        return QueryResult(
            entities=entities,
            total_count=len(entities),
            query_intent=QueryIntent.FIND_SIMILAR,
            execution_path=execution_path,
            metadata={
                "source_entity_id": entity_id,
                "similarities": [r["similarity"] for r in vector_results]
            }
        )

    def find_by_type_and_domain(
        self,
        entity_type: Optional[EntityType] = None,
        domain: Optional[str] = None,
        limit: int = 100
    ) -> QueryResult:
        """
        Find entities by type and domain.

        Args:
            entity_type: Entity type filter
            domain: Domain filter
            limit: Maximum results

        Returns:
            QueryResult with matching entities
        """
        execution_path = ["find_by_type_and_domain", "postgres_filter"]

        entities = self.postgres.get_active_entities(
            entity_type=entity_type.value if entity_type else None,
            domain=domain,
            limit=limit
        )

        return QueryResult(
            entities=entities,
            total_count=len(entities),
            query_intent=QueryIntent.FIND_BY_TYPE,
            execution_path=execution_path,
            metadata={
                "entity_type": entity_type.value if entity_type else None,
                "domain": domain
            }
        )

    @staticmethod
    def _resolve_intent(query_text: str, entity_type: Optional[EntityType]) -> QueryIntent:
        """
        Resolve query intent from text.

        Simple heuristic-based intent resolution.
        In production, would use more sophisticated NLP or LLM.
        """
        query_lower = query_text.lower()

        # Check for specific intent keywords
        if any(word in query_lower for word in ["related", "depends", "dependency"]):
            return QueryIntent.FIND_RELATED

        if any(word in query_lower for word in ["conflict", "contradict"]):
            return QueryIntent.FIND_CONFLICTS

        if any(word in query_lower for word in ["similar", "like"]):
            return QueryIntent.FIND_SIMILAR

        if entity_type or any(word in query_lower for word in ["all", "list", "find all"]):
            return QueryIntent.FIND_BY_TYPE

        # Default to semantic search
        return QueryIntent.SEMANTIC_SEARCH

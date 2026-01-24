"""Graph DB Repository for EKIP - Semantic Layer.

Graph DB stores relationships between Knowledge Entities for semantic traversal.

CRITICAL PRINCIPLES:
1. Graph DB is for SEMANTIC layer, NOT authoritative data
2. Nodes reference Postgres entities via entity_id
3. Do NOT store authoritative text in Graph DB
4. Relationships have types and metadata
"""

from typing import List, Dict, Any, Optional
from datetime import datetime

try:
    from neo4j import GraphDatabase
    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False

from ..models.entity import KnowledgeEntity, EntityRelationship
from ..models.enums import EntityType, RelationType


class GraphRepository:
    """
    Graph DB repository for Knowledge Entity relationships.

    Uses Neo4j for storing and querying entity relationships.
    """

    def __init__(self, uri: str, user: str, password: str):
        """
        Initialize Graph repository.

        Args:
            uri: Neo4j connection URI (e.g., "bolt://localhost:7687")
            user: Neo4j username
            password: Neo4j password

        Raises:
            ImportError: If neo4j package is not installed
        """
        if not NEO4J_AVAILABLE:
            raise ImportError(
                "neo4j package is required for Graph DB. "
                "Install it with: pip install neo4j"
            )

        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self) -> None:
        """Close the graph database connection."""
        if self.driver:
            self.driver.close()

    def create_indexes(self) -> None:
        """Create indexes for better query performance."""
        with self.driver.session() as session:
            # Index on entity_id
            session.run(
                "CREATE INDEX entity_id_index IF NOT EXISTS "
                "FOR (e:KnowledgeEntity) ON (e.entity_id)"
            )

            # Index on entity_type
            session.run(
                "CREATE INDEX entity_type_index IF NOT EXISTS "
                "FOR (e:KnowledgeEntity) ON (e.entity_type)"
            )

            # Index on domain
            session.run(
                "CREATE INDEX domain_index IF NOT EXISTS "
                "FOR (e:KnowledgeEntity) ON (e.domain)"
            )

    def add_entity_node(self, entity: KnowledgeEntity) -> None:
        """
        Add or update a Knowledge Entity node in graph.

        IMPORTANT: Only stores metadata, NOT authoritative text.
        Text is stored in Postgres.

        Args:
            entity: Knowledge Entity to add
        """
        with self.driver.session() as session:
            query = """
            MERGE (e:KnowledgeEntity {entity_id: $entity_id})
            SET e.entity_type = $entity_type,
                e.title = $title,
                e.domain = $domain,
                e.tags = $tags,
                e.status = $status,
                e.version = $version,
                e.source_level = $source_level,
                e.created_at = $created_at,
                e.updated_at = $updated_at
            """

            session.run(
                query,
                entity_id=entity.entity_id,
                entity_type=entity.entity_type.value,
                title=entity.title,
                domain=entity.domain,
                tags=entity.tags,
                status=entity.status.value,
                version=entity.version,
                source_level=entity.source_level,
                created_at=entity.created_at.isoformat(),
                updated_at=entity.updated_at.isoformat()
            )

    def add_relationship(
        self,
        from_entity_id: str,
        to_entity_id: str,
        relationship_type: RelationType,
        strength: float = 1.0,
        context: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Add a relationship between two entities.

        Args:
            from_entity_id: Source entity ID
            to_entity_id: Target entity ID
            relationship_type: Type of relationship
            strength: Relationship strength (0.0-1.0)
            context: Contextual information
            metadata: Additional metadata
        """
        with self.driver.session() as session:
            # Create relationship with type as label
            query = f"""
            MATCH (from:KnowledgeEntity {{entity_id: $from_id}})
            MATCH (to:KnowledgeEntity {{entity_id: $to_id}})
            MERGE (from)-[r:{relationship_type.value}]->(to)
            SET r.strength = $strength,
                r.context = $context,
                r.metadata = $metadata,
                r.created_at = $created_at
            """

            session.run(
                query,
                from_id=from_entity_id,
                to_id=to_entity_id,
                strength=strength,
                context=context,
                metadata=metadata or {},
                created_at=datetime.utcnow().isoformat()
            )

    def get_related_entities(
        self,
        entity_id: str,
        relationship_type: Optional[RelationType] = None,
        max_depth: int = 1,
        direction: str = "outgoing"
    ) -> List[Dict[str, Any]]:
        """
        Get entities related to a given entity.

        Args:
            entity_id: Entity ID to start from
            relationship_type: Filter by relationship type (None = all types)
            max_depth: Maximum traversal depth
            direction: "outgoing", "incoming", or "both"

        Returns:
            List of related entity dictionaries
        """
        with self.driver.session() as session:
            # Build query based on direction
            if direction == "outgoing":
                pattern = "(e)-[r]->(related)"
            elif direction == "incoming":
                pattern = "(related)-[r]->(e)"
            else:  # both
                pattern = "(e)-[r]-(related)"

            # Add relationship type filter if specified
            if relationship_type:
                pattern = pattern.replace("[r]", f"[r:{relationship_type.value}]")

            query = f"""
            MATCH (e:KnowledgeEntity {{entity_id: $entity_id}})
            MATCH path = {pattern}
            WHERE length(path) <= $max_depth
            RETURN related, r, length(path) as depth
            ORDER BY depth, r.strength DESC
            """

            result = session.run(
                query,
                entity_id=entity_id,
                max_depth=max_depth
            )

            related = []
            for record in result:
                node = record["related"]
                rel = record["r"]
                related.append({
                    "entity_id": node["entity_id"],
                    "entity_type": node["entity_type"],
                    "title": node.get("title"),
                    "domain": node.get("domain"),
                    "relationship": {
                        "type": rel.type,
                        "strength": rel.get("strength", 1.0),
                        "context": rel.get("context")
                    },
                    "depth": record["depth"]
                })

            return related

    def find_paths(
        self,
        from_entity_id: str,
        to_entity_id: str,
        max_length: int = 3
    ) -> List[List[Dict[str, Any]]]:
        """
        Find all paths between two entities.

        Args:
            from_entity_id: Starting entity ID
            to_entity_id: Target entity ID
            max_length: Maximum path length

        Returns:
            List of paths, where each path is a list of nodes and relationships
        """
        with self.driver.session() as session:
            query = """
            MATCH path = (from:KnowledgeEntity {entity_id: $from_id})
                        -[*1..$max_length]-
                        (to:KnowledgeEntity {entity_id: $to_id})
            RETURN path
            LIMIT 10
            """

            result = session.run(
                query,
                from_id=from_entity_id,
                to_id=to_entity_id,
                max_length=max_length
            )

            paths = []
            for record in result:
                path = record["path"]
                path_data = []

                for i, node in enumerate(path.nodes):
                    path_data.append({
                        "entity_id": node["entity_id"],
                        "entity_type": node["entity_type"],
                        "title": node.get("title")
                    })

                    # Add relationship if not the last node
                    if i < len(path.nodes) - 1:
                        rel = path.relationships[i]
                        path_data.append({
                            "relationship_type": rel.type,
                            "strength": rel.get("strength", 1.0)
                        })

                paths.append(path_data)

            return paths

    def find_conflicts(
        self,
        entity_id: str
    ) -> List[Dict[str, Any]]:
        """
        Find entities that conflict with the given entity.

        Args:
            entity_id: Entity ID to check for conflicts

        Returns:
            List of conflicting entities
        """
        return self.get_related_entities(
            entity_id=entity_id,
            relationship_type=RelationType.CONFLICTS_WITH,
            direction="both"
        )

    def find_dependencies(
        self,
        entity_id: str,
        recursive: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Find entities that this entity depends on.

        Args:
            entity_id: Entity ID
            recursive: If True, find transitive dependencies

        Returns:
            List of dependency entities
        """
        max_depth = 10 if recursive else 1
        return self.get_related_entities(
            entity_id=entity_id,
            relationship_type=RelationType.DEPENDS_ON,
            max_depth=max_depth,
            direction="outgoing"
        )

    def find_by_type_and_domain(
        self,
        entity_type: Optional[EntityType] = None,
        domain: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Find entities by type and/or domain.

        Args:
            entity_type: Filter by entity type
            domain: Filter by domain
            limit: Maximum results

        Returns:
            List of matching entities
        """
        with self.driver.session() as session:
            conditions = []
            params = {"limit": limit}

            if entity_type:
                conditions.append("e.entity_type = $entity_type")
                params["entity_type"] = entity_type.value

            if domain:
                conditions.append("e.domain = $domain")
                params["domain"] = domain

            where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

            query = f"""
            MATCH (e:KnowledgeEntity)
            {where_clause}
            RETURN e
            LIMIT $limit
            """

            result = session.run(query, **params)

            entities = []
            for record in result:
                node = record["e"]
                entities.append({
                    "entity_id": node["entity_id"],
                    "entity_type": node["entity_type"],
                    "title": node.get("title"),
                    "domain": node.get("domain"),
                    "tags": node.get("tags", [])
                })

            return entities

    def delete_entity_node(self, entity_id: str) -> None:
        """
        Delete an entity node and all its relationships.

        Args:
            entity_id: Entity ID to delete
        """
        with self.driver.session() as session:
            query = """
            MATCH (e:KnowledgeEntity {entity_id: $entity_id})
            DETACH DELETE e
            """
            session.run(query, entity_id=entity_id)

    def get_statistics(self) -> Dict[str, Any]:
        """Get graph database statistics."""
        with self.driver.session() as session:
            # Count nodes
            node_count = session.run(
                "MATCH (e:KnowledgeEntity) RETURN count(e) as count"
            ).single()["count"]

            # Count relationships
            rel_count = session.run(
                "MATCH ()-[r]->() RETURN count(r) as count"
            ).single()["count"]

            # Count by type
            type_counts = {}
            result = session.run(
                "MATCH (e:KnowledgeEntity) "
                "RETURN e.entity_type as type, count(*) as count"
            )
            for record in result:
                type_counts[record["type"]] = record["count"]

            return {
                "total_nodes": node_count,
                "total_relationships": rel_count,
                "nodes_by_type": type_counts
            }

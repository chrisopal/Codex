"""Vector DB Repository for EKIP - Recall Layer.

Vector DB stores embeddings for semantic similarity search.

CRITICAL PRINCIPLES:
1. Vector DB is ONLY for recall, NOT governance
2. Stores embeddings + entity_id reference
3. Does NOT store authoritative text
4. Used to supplement Graph traversal with similarity search
"""

from typing import List, Dict, Any, Optional, Tuple
import json

try:
    import chromadb
    from chromadb.config import Settings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False

try:
    from sentence_transformers import SentenceTransformer
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

from ..models.entity import KnowledgeEntity


class VectorRepository:
    """
    Vector DB repository for Knowledge Entity embeddings.

    Uses ChromaDB for storing and querying embeddings.
    """

    def __init__(
        self,
        persist_directory: Optional[str] = None,
        embedding_model: str = "all-MiniLM-L6-v2",
        collection_name: str = "knowledge_entities"
    ):
        """
        Initialize Vector repository.

        Args:
            persist_directory: Directory to persist embeddings
            embedding_model: Sentence transformer model name
            collection_name: Name of the collection

        Raises:
            ImportError: If required packages are not installed
        """
        if not CHROMA_AVAILABLE:
            raise ImportError(
                "chromadb package is required for Vector DB. "
                "Install it with: pip install chromadb"
            )

        if not TRANSFORMERS_AVAILABLE:
            raise ImportError(
                "sentence-transformers package is required. "
                "Install it with: pip install sentence-transformers"
            )

        # Initialize ChromaDB client
        if persist_directory:
            self.client = chromadb.PersistentClient(path=persist_directory)
        else:
            self.client = chromadb.Client()

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}  # Use cosine similarity
        )

        # Initialize embedding model
        self.embedding_model = SentenceTransformer(embedding_model)

    def add_entity(
        self,
        entity: KnowledgeEntity,
        custom_text: Optional[str] = None
    ) -> None:
        """
        Add or update entity in vector store.

        Args:
            entity: Knowledge Entity to add
            custom_text: Custom text to embed (uses entity.text if None)
        """
        # Prepare text to embed
        text_to_embed = custom_text or entity.text

        # Include context if available
        if entity.context:
            text_to_embed = f"{entity.context}\n{text_to_embed}"

        # Generate embedding
        embedding = self.embedding_model.encode(text_to_embed).tolist()

        # Prepare metadata (ONLY metadata, not authoritative text)
        metadata = {
            "entity_type": entity.entity_type.value,
            "domain": entity.domain or "unknown",
            "source_level": entity.source_level,
            "status": entity.status.value,
            "title": entity.title or "",
            "tags": json.dumps(entity.tags),  # Serialize list to JSON string
        }

        # Add to collection
        self.collection.upsert(
            ids=[entity.entity_id],
            embeddings=[embedding],
            metadatas=[metadata],
            documents=[text_to_embed]  # Store for reference, but not authoritative
        )

    def add_entities_batch(
        self,
        entities: List[KnowledgeEntity]
    ) -> None:
        """
        Add multiple entities in batch.

        Args:
            entities: List of entities to add
        """
        if not entities:
            return

        ids = []
        embeddings = []
        metadatas = []
        documents = []

        for entity in entities:
            # Prepare text
            text_to_embed = entity.text
            if entity.context:
                text_to_embed = f"{entity.context}\n{text_to_embed}"

            # Generate embedding
            embedding = self.embedding_model.encode(text_to_embed).tolist()

            # Prepare metadata
            metadata = {
                "entity_type": entity.entity_type.value,
                "domain": entity.domain or "unknown",
                "source_level": entity.source_level,
                "status": entity.status.value,
                "title": entity.title or "",
                "tags": json.dumps(entity.tags),
            }

            ids.append(entity.entity_id)
            embeddings.append(embedding)
            metadatas.append(metadata)
            documents.append(text_to_embed)

        # Batch upsert
        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            metadatas=metadatas,
            documents=documents
        )

    def search_similar(
        self,
        query_text: str,
        entity_type: Optional[str] = None,
        domain: Optional[str] = None,
        top_k: int = 10,
        min_similarity: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Search for similar entities by text.

        Args:
            query_text: Query text to search
            entity_type: Filter by entity type
            domain: Filter by domain
            top_k: Number of results to return
            min_similarity: Minimum similarity score (0.0-1.0)

        Returns:
            List of similar entities with scores
        """
        # Generate query embedding
        query_embedding = self.embedding_model.encode(query_text).tolist()

        # Build where filter
        where_filter = {}
        if entity_type:
            where_filter["entity_type"] = entity_type
        if domain:
            where_filter["domain"] = domain

        # Query collection
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter if where_filter else None
        )

        # Process results
        similar_entities = []

        if results["ids"] and results["ids"][0]:
            for i, entity_id in enumerate(results["ids"][0]):
                # Calculate similarity (ChromaDB returns distances, convert to similarity)
                distance = results["distances"][0][i] if results["distances"] else 0
                similarity = 1 - distance  # For cosine distance

                if similarity >= min_similarity:
                    metadata = results["metadatas"][0][i] if results["metadatas"] else {}

                    similar_entities.append({
                        "entity_id": entity_id,
                        "similarity": similarity,
                        "entity_type": metadata.get("entity_type"),
                        "domain": metadata.get("domain"),
                        "title": metadata.get("title"),
                        "source_level": metadata.get("source_level"),
                        "tags": json.loads(metadata.get("tags", "[]"))
                    })

        return similar_entities

    def search_by_entity(
        self,
        entity: KnowledgeEntity,
        top_k: int = 10,
        exclude_self: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Find entities similar to a given entity.

        Args:
            entity: Entity to find similar ones for
            top_k: Number of results
            exclude_self: Exclude the query entity from results

        Returns:
            List of similar entities
        """
        results = self.search_similar(
            query_text=entity.text,
            entity_type=entity.entity_type.value,
            domain=entity.domain,
            top_k=top_k + 1 if exclude_self else top_k
        )

        if exclude_self:
            results = [r for r in results if r["entity_id"] != entity.entity_id]

        return results[:top_k]

    def delete_entity(self, entity_id: str) -> None:
        """
        Delete an entity from vector store.

        Args:
            entity_id: Entity ID to delete
        """
        self.collection.delete(ids=[entity_id])

    def get_by_ids(self, entity_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Get entities by their IDs.

        Args:
            entity_ids: List of entity IDs

        Returns:
            List of entity metadata
        """
        results = self.collection.get(ids=entity_ids)

        entities = []
        if results["ids"]:
            for i, entity_id in enumerate(results["ids"]):
                metadata = results["metadatas"][i] if results["metadatas"] else {}
                entities.append({
                    "entity_id": entity_id,
                    "entity_type": metadata.get("entity_type"),
                    "domain": metadata.get("domain"),
                    "title": metadata.get("title"),
                    "tags": json.loads(metadata.get("tags", "[]"))
                })

        return entities

    def get_statistics(self) -> Dict[str, Any]:
        """Get vector database statistics."""
        count = self.collection.count()

        return {
            "total_embeddings": count,
            "collection_name": self.collection.name,
            "embedding_model": self.embedding_model.get_sentence_embedding_dimension()
        }

    def clear_all(self) -> None:
        """Clear all embeddings. USE WITH CAUTION!"""
        # Delete and recreate collection
        self.client.delete_collection(self.collection.name)
        self.collection = self.client.create_collection(
            name=self.collection.name,
            metadata={"hnsw:space": "cosine"}
        )

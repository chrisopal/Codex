"""
Basic usage example for EKIP (Enterprise Knowledge Intelligence Platform).

This example demonstrates the complete Knowledge Entity extraction pipeline:
1. Parse a document
2. Detect Knowledge Candidates
3. Score and decide on candidates
4. Store as Knowledge Entities
5. Query the knowledge base
"""

import logging
from pathlib import Path

from ekip.pipeline.orchestrator import KnowledgeExtractionPipeline
from ekip.repository.postgres import PostgresRepository
from ekip.repository.graph import GraphRepository
from ekip.repository.vector import VectorRepository
from ekip.query.hybrid_query import HybridQueryEngine
from ekip.models.enums import EntityType

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Main example function."""

    # ========================================================================
    # Step 1: Initialize repositories
    # ========================================================================
    logger.info("Initializing repositories...")

    # Postgres (authoritative source)
    postgres_repo = PostgresRepository(
        database_url="postgresql://user:password@localhost:5432/ekip"
    )
    postgres_repo.create_tables()

    # Graph DB (optional - semantic layer)
    try:
        graph_repo = GraphRepository(
            uri="bolt://localhost:7687",
            user="neo4j",
            password="password"
        )
        graph_repo.create_indexes()
        logger.info("Graph repository initialized")
    except Exception as e:
        logger.warning(f"Graph repository not available: {e}")
        graph_repo = None

    # Vector DB (optional - recall layer)
    try:
        vector_repo = VectorRepository(
            persist_directory="./data/vector_db",
            embedding_model="all-MiniLM-L6-v2"
        )
        logger.info("Vector repository initialized")
    except Exception as e:
        logger.warning(f"Vector repository not available: {e}")
        vector_repo = None

    # ========================================================================
    # Step 2: Initialize pipeline
    # ========================================================================
    logger.info("Initializing knowledge extraction pipeline...")

    pipeline = KnowledgeExtractionPipeline(
        repository=postgres_repo,
        detection_dsl_path=Path("config/entity_detection.yaml"),
        scoring_dsl_path=Path("config/candidate_scoring.yaml"),
        accept_threshold=0.75,
        review_threshold=0.55
    )

    # Print pipeline statistics
    stats = pipeline.get_pipeline_statistics()
    logger.info(f"Pipeline configuration: {stats}")

    # ========================================================================
    # Step 3: Process a document
    # ========================================================================
    logger.info("Processing document...")

    # Create a sample Markdown document for testing
    sample_doc = Path("examples/sample_sop.md")
    sample_doc.parent.mkdir(exist_ok=True)

    with open(sample_doc, "w", encoding="utf-8") as f:
        f.write("""# 设备点检标准操作规程

## 1. 目的

本规程旨在规范设备日常点检工作，确保设备安全稳定运行。

## 2. 适用范围

本规程适用于所有生产设备的日常点检工作。

## 3. 规则与要求

设备必须每日点检。点检人员应当具备相应资质。

禁止在设备运行时进行维护操作。

## 4. 点检步骤

设备点检应按照以下步骤进行：

1. 检查设备外观是否完好
2. 记录设备运行参数
3. 点检人员确认签字

## 5. 异常处理

如果点检发现异常超过3次，应立即停机并上报主管。

## 6. 关键指标

### 6.1 OEE

OEE（Overall Equipment Effectiveness）是指设备综合效率指标，用于衡量设备有效生产时间的比率。

计算公式：OEE = 可用率 × 性能效率 × 良品率

OEE值越高表示设备利用越充分，目标值应≥85%。

## 7. 约束条件

环境温度超过45°C时，不得进行设备点检操作。
""")

    # Process the document
    result = pipeline.process_document(
        file_path=sample_doc,
        document_title="设备点检标准操作规程",
        source_level="SOP",
        store_candidates=True,
        store_entities=True
    )

    # Print results
    logger.info("=" * 80)
    logger.info("PIPELINE EXECUTION RESULTS")
    logger.info("=" * 80)
    logger.info(f"Document: {result.document_title}")
    logger.info(f"Success: {result.success}")
    logger.info(f"Total time: {result.total_time_seconds:.2f}s")
    logger.info("")
    logger.info(f"Blocks extracted: {result.blocks_extracted}")
    logger.info(f"Segments created: {result.segments_created}")
    logger.info(f"Candidates detected: {result.candidates_detected}")
    logger.info("")
    logger.info(f"Decision outcomes:")
    logger.info(f"  - Accepted: {result.accepted}")
    logger.info(f"  - Rejected: {result.rejected}")
    logger.info(f"  - Review required: {result.review_required}")
    logger.info("")
    logger.info(f"Entities stored: {result.entities_stored}")
    logger.info("=" * 80)

    # ========================================================================
    # Step 4: Query the knowledge base
    # ========================================================================
    logger.info("\nQuerying knowledge base...")

    query_engine = HybridQueryEngine(
        postgres_repo=postgres_repo,
        graph_repo=graph_repo,
        vector_repo=vector_repo
    )

    # Query 1: Find all Rules
    logger.info("\n--- Query 1: Find all Rules ---")
    query_result = query_engine.find_by_type_and_domain(
        entity_type=EntityType.RULE,
        limit=10
    )
    logger.info(f"Found {query_result.total_count} Rules:")
    for entity in query_result.entities:
        logger.info(f"  - [{entity.entity_id}] {entity.text[:50]}...")

    # Query 2: Find all Procedures
    logger.info("\n--- Query 2: Find all Procedures ---")
    query_result = query_engine.find_by_type_and_domain(
        entity_type=EntityType.PROCEDURE,
        limit=10
    )
    logger.info(f"Found {query_result.total_count} Procedures:")
    for entity in query_result.entities:
        logger.info(f"  - [{entity.entity_id}] {entity.text[:50]}...")

    # Query 3: Find all Definitions
    logger.info("\n--- Query 3: Find all Definitions ---")
    query_result = query_engine.find_by_type_and_domain(
        entity_type=EntityType.DEFINITION,
        limit=10
    )
    logger.info(f"Found {query_result.total_count} Definitions:")
    for entity in query_result.entities:
        logger.info(f"  - [{entity.entity_id}] {entity.text[:50]}...")

    # Query 4: Semantic search (if vector DB available)
    if vector_repo:
        logger.info("\n--- Query 4: Semantic search for '设备点检' ---")
        query_result = query_engine.query(
            query_text="设备点检",
            limit=5
        )
        logger.info(f"Found {query_result.total_count} entities:")
        logger.info(f"Execution path: {' -> '.join(query_result.execution_path)}")
        for entity in query_result.entities:
            logger.info(f"  - [{entity.entity_type.value}] {entity.text[:50]}...")

    # ========================================================================
    # Step 5: Repository statistics
    # ========================================================================
    logger.info("\n" + "=" * 80)
    logger.info("REPOSITORY STATISTICS")
    logger.info("=" * 80)

    if vector_repo:
        vector_stats = vector_repo.get_statistics()
        logger.info(f"Vector DB: {vector_stats}")

    if graph_repo:
        graph_stats = graph_repo.get_statistics()
        logger.info(f"Graph DB: {graph_stats}")

    logger.info("=" * 80)
    logger.info("Example completed successfully!")


if __name__ == "__main__":
    main()

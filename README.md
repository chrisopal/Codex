# EKIP - Enterprise Knowledge Intelligence Platform

**Knowledge Entity Architecture for Enterprise Knowledge Management**

EKIP transforms unstructured documents (PDF, Word, Wiki, SOPs) into **governable, reusable, and reasoning-capable Knowledge Entities**, enabling enterprise-grade RAG, knowledge Q&A, decision support, and audit trails.

---

## 🎯 Core Objectives

1. **Automated Knowledge Extraction**: Convert unstructured documents into structured Knowledge Entities
2. **Enterprise Governance**: Every entity is traceable, versionable, and auditable
3. **Intelligent Reasoning**: Support semantic search, relationship traversal, and conflict detection
4. **Avoid "Vector-Only" Trap**: Knowledge Entities are first-class citizens, not just embeddings

---

## 🏗️ Architecture Principles

### Hard Constraints

1. **Knowledge Entity is the minimum governance unit**, not a chunk
2. **LLM participates in "understanding", not "decision-making"**
3. **All automatic outputs must go through**: Candidate → Scoring → Decision
4. **Storage must support**: Versioning, invalidation, provenance, and context
5. **Architecture allows decoupled evolution** of rules and models

---

## 📊 System Architecture

```
Document Upload
  ↓
Document Parser (PDF/DOCX/Markdown)
  ↓
Segmentation Engine
  ↓
Entity Detection DSL
  ↓
Knowledge Candidate
  ↓
Candidate Scoring DSL
  ↓
Decision Engine
  ↓
Knowledge Entity Store
  ├── Postgres (Authoritative)
  ├── Graph DB (Semantic Layer)
  └── Vector DB (Recall Layer)
```

### Query Execution Path

```
User Query
  → Intent Resolver
  → Graph Traversal
  → Postgres Entity Load
  → Vector Recall (Supplemental)
  → LLM Synthesis
```

---

## 📦 Knowledge Entity Types

EKIP supports 7 standard enterprise knowledge entity types:

| Type | Description | Example |
|------|-------------|---------|
| **Rule** | Mandatory/prohibited constraints | "设备必须每日点检" |
| **Procedure** | Step-by-step instructions | "点检步骤：①检查外观 ②记录参数..." |
| **Policy** | Organizational principles | "公司应建立统一的设备管理制度" |
| **Definition** | Term explanations | "OEE: 设备综合效率指标" |
| **Metric** | Calculation formulas | "OEE = 可用率 × 性能效率 × 良品率" |
| **Decision** | Conditional actions | "若异常超过阈值，应立即停机" |
| **Constraint** | Boundary conditions | "高温环境下不得操作" |

---

## 🚀 Quick Start

### Installation

```bash
# Clone repository
git clone https://github.com/your-org/ekip.git
cd ekip

# Install dependencies
pip install -r requirements.txt

# Optional: Install graph and vector DB support
pip install neo4j chromadb sentence-transformers
```

### Database Setup

**Postgres** (Required - Authoritative Source):
```bash
# Create database
createdb ekip

# Run schema
psql ekip < sql/postgres_schema.sql
```

**Neo4j** (Optional - Semantic Layer):
```bash
# Start Neo4j (Docker)
docker run -d \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password \
  neo4j:latest
```

### Basic Usage

```python
from pathlib import Path
from ekip.pipeline.orchestrator import KnowledgeExtractionPipeline
from ekip.repository.postgres import PostgresRepository
from ekip.query.hybrid_query import HybridQueryEngine
from ekip.models.enums import EntityType

# Initialize repository
repo = PostgresRepository("postgresql://user:pass@localhost/ekip")
repo.create_tables()

# Create pipeline
pipeline = KnowledgeExtractionPipeline(
    repository=repo,
    detection_dsl_path=Path("config/entity_detection.yaml"),
    scoring_dsl_path=Path("config/candidate_scoring.yaml")
)

# Process document
stats = pipeline.process_document(
    file_path=Path("docs/sop.pdf"),
    document_title="Equipment Inspection SOP",
    source_level="SOP"
)

print(f"Extracted {stats.entities_stored} entities")
print(f"Accepted: {stats.accepted}, Rejected: {stats.rejected}")

# Query knowledge base
query_engine = HybridQueryEngine(postgres_repo=repo)

# Find all Rules
result = query_engine.find_by_type_and_domain(
    entity_type=EntityType.RULE,
    limit=10
)

for entity in result.entities:
    print(f"[{entity.entity_type.value}] {entity.text}")
```

---

## 🔧 Configuration

### Entity Detection DSL (`config/entity_detection.yaml`)

Define rules for detecting knowledge entities:

```yaml
entity_detection:
  version: "1.0"
  rules:
    - id: rule_mandatory
      when:
        sentence_contains_any: ["必须", "must", "shall"]
      then:
        candidate_type: Rule
        confidence_hint: 0.85
      priority: 1
```

### Candidate Scoring DSL (`config/candidate_scoring.yaml`)

Define quality scoring dimensions:

```yaml
candidate_scoring:
  version: "1.0"
  dimensions:
    atomicity:
      weight: 0.25
      rule:
        - if: "sentence_count <= 2"
          score: 1.0
  decision:
    accept_threshold: 0.75
    review_threshold: 0.55
```

---

## 📁 Project Structure

```
ekip/
├── models/              # Data models (Entity, Candidate, Document)
├── parsers/            # Document parsers (PDF, DOCX, Markdown)
├── segmentation/       # Text segmentation engine
├── detection/          # Entity detection with DSL
├── scoring/            # Candidate scoring with DSL
├── decision/           # Decision engine
├── repository/         # Storage layer (Postgres, Graph, Vector)
├── pipeline/           # End-to-end orchestration
└── query/              # Hybrid query engine

config/                 # DSL configurations
sql/                    # Database schemas
examples/               # Usage examples
tests/                  # Unit and integration tests
```

---

## 🎓 Core Concepts

### Knowledge Entity vs. Chunk

| Aspect | Knowledge Entity | Chunk |
|--------|------------------|-------|
| **Governance** | ✅ Versioned, traceable, auditable | ❌ No lifecycle management |
| **Atomicity** | ✅ Single coherent concept | ❌ Arbitrary text split |
| **Reusability** | ✅ Can be referenced independently | ❌ Context-dependent |
| **Relationships** | ✅ Explicit semantic links | ❌ No structured relationships |
| **Quality Control** | ✅ Scored and decided | ❌ No quality gates |

### Storage Layer Responsibilities

| Layer | Purpose | Authoritative? | Content |
|-------|---------|----------------|---------|
| **Postgres** | System of Record | ✅ YES | Full entity data, provenance, versions |
| **Graph DB** | Semantic Layer | ❌ NO | Relationships, metadata only |
| **Vector DB** | Recall Layer | ❌ NO | Embeddings, metadata only |

**CRITICAL**: Postgres is the ONLY authoritative source. Graph and Vector DBs reference entities by ID.

---

## 🔍 Query Capabilities

### 1. Type-Based Queries
```python
# Find all Rules about equipment
results = query_engine.find_by_type_and_domain(
    entity_type=EntityType.RULE,
    domain="设备管理"
)
```

### 2. Relationship Queries (Graph)
```python
# Find what depends on this entity
results = query_engine.find_related_entities(
    entity_id="ent-123",
    relationship_type="DEPENDS_ON"
)
```

### 3. Similarity Search (Vector)
```python
# Find similar entities
results = query_engine.find_similar_entities(
    entity_id="ent-123",
    top_k=10
)
```

### 4. Hybrid Semantic Search
```python
# Combine graph + vector + postgres
results = query_engine.query(
    query_text="设备点检流程",
    entity_type=EntityType.PROCEDURE,
    limit=10
)
```

---

## ⚙️ Pipeline Stages

### 1. Document Parsing
- **Input**: PDF / DOCX / Markdown
- **Output**: `DocumentBlock[]` with structure metadata

### 2. Segmentation
- Merge list items
- Preserve heading context
- Create semantic segments

### 3. Entity Detection
- Apply DSL rules
- Generate `KnowledgeCandidate[]`
- NOT final entities yet

### 4. Candidate Scoring
- Score across 5 dimensions:
  - Atomicity
  - Independence
  - Reusability
  - Authority
  - Specificity

### 5. Decision Making
- Score ≥ 0.75: Auto-accept
- Score 0.55-0.75: Human review
- Score < 0.55: Auto-reject

### 6. Entity Storage
- Accepted candidates → Knowledge Entities
- Store in Postgres (authoritative)
- Optionally sync to Graph and Vector DBs

---

## 🛡️ Governance Features

### Versioning
Every entity update creates a version record:
```sql
SELECT * FROM knowledge_entity_versions
WHERE entity_id = 'ent-123'
ORDER BY version_number DESC;
```

### Provenance Tracking
Every entity tracks its source:
```sql
SELECT * FROM knowledge_provenance
WHERE entity_id = 'ent-123';
```

### Soft Deletion
Deletion = Invalidation, NOT physical deletion:
```python
repo.invalidate_entity(
    entity_id="ent-123",
    reason="Superseded by new version"
)
```

### Audit Trail
All decisions are logged:
```sql
SELECT * FROM entity_reviews
WHERE entity_id = 'ent-123';
```

---

## 🧪 Testing

```bash
# Run all tests
pytest tests/

# Run with coverage
pytest --cov=ekip tests/

# Run specific test
pytest tests/test_pipeline.py::test_end_to_end
```

---

## 📈 Performance Considerations

### Scaling Guidelines

| Component | Recommended |
|-----------|-------------|
| **Postgres** | Use partitioning for entities by domain |
| **Graph DB** | Index on entity_id, entity_type, domain |
| **Vector DB** | Use HNSW index for large collections |
| **Pipeline** | Process documents in parallel batches |

### Optimization Tips

1. **Batch Processing**: Process multiple documents in one pipeline run
2. **Async I/O**: Use async for database operations
3. **Caching**: Cache frequently accessed entities
4. **Selective Sync**: Only sync to Graph/Vector when needed

---

## 🤝 Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

Key areas for contribution:
- Additional document parsers (HTML, Excel, etc.)
- Enhanced DSL rule templates
- Integration with LLM providers
- Performance optimizations
- Documentation and examples

---

## 📄 License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

This project is inspired by enterprise knowledge management best practices and builds upon:
- Document parsing libraries (pypdf, python-docx)
- Graph databases (Neo4j)
- Vector databases (ChromaDB)
- Semantic understanding (Sentence Transformers)

---

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/your-org/ekip/issues)
- **Discussions**: [GitHub Discussions](https://github.com/your-org/ekip/discussions)
- **Email**: ekip-support@your-org.com

---

**EKIP**: Making enterprise knowledge **governable, reusable, and reasoning-capable** 🚀

-- EKIP Knowledge Entity Repository Schema
-- Postgres is the ONLY authoritative source for Knowledge Entities
--
-- CRITICAL PRINCIPLES:
-- 1. Deletion = Invalidation (update status), NOT physical deletion
-- 2. All entities have provenance (traceable to source)
-- 3. Versioning is mandatory
-- 4. Context is preserved for understanding

-- ============================================================================
-- Core Tables
-- ============================================================================

-- Documents: Original knowledge carriers
CREATE TABLE IF NOT EXISTS documents (
    document_id VARCHAR(50) PRIMARY KEY,
    title VARCHAR(500) NOT NULL,
    source_path TEXT NOT NULL,
    document_type VARCHAR(100) NOT NULL,
    source_level VARCHAR(50) NOT NULL,
    version VARCHAR(50),
    uploaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_documents_source_level ON documents(source_level);
CREATE INDEX idx_documents_uploaded_at ON documents(uploaded_at);


-- Knowledge Entities: The core governance unit
CREATE TABLE IF NOT EXISTS knowledge_entities (
    entity_id VARCHAR(50) PRIMARY KEY,
    entity_type VARCHAR(50) NOT NULL,

    -- Core content
    text TEXT NOT NULL,
    title VARCHAR(500),

    -- Provenance (MUST be traceable)
    source_doc_id VARCHAR(50) NOT NULL REFERENCES documents(document_id),
    source_doc_title VARCHAR(500) NOT NULL,
    source_span TEXT NOT NULL,
    source_level VARCHAR(50) NOT NULL,

    -- Context
    context TEXT,
    domain VARCHAR(200),
    tags TEXT[], -- Array of tags

    -- Lifecycle management
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    version INTEGER NOT NULL DEFAULT 1,
    superseded_by VARCHAR(50) REFERENCES knowledge_entities(entity_id),

    -- Timestamps
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    invalidated_at TIMESTAMP,

    -- Quality metrics
    quality_scores JSONB DEFAULT '{}'::jsonb,

    -- Type-specific data stored as JSONB
    type_specific_data JSONB DEFAULT '{}'::jsonb,

    -- Additional metadata
    metadata JSONB DEFAULT '{}'::jsonb,

    CONSTRAINT valid_status CHECK (status IN ('active', 'deprecated', 'superseded', 'invalid'))
);

CREATE INDEX idx_entities_type ON knowledge_entities(entity_type);
CREATE INDEX idx_entities_status ON knowledge_entities(status);
CREATE INDEX idx_entities_domain ON knowledge_entities(domain);
CREATE INDEX idx_entities_source_doc ON knowledge_entities(source_doc_id);
CREATE INDEX idx_entities_created_at ON knowledge_entities(created_at);
CREATE INDEX idx_entities_tags ON knowledge_entities USING GIN(tags);
CREATE INDEX idx_entities_type_specific ON knowledge_entities USING GIN(type_specific_data);


-- Knowledge Entity Version History
-- Tracks all changes to entities
CREATE TABLE IF NOT EXISTS knowledge_entity_versions (
    version_id SERIAL PRIMARY KEY,
    entity_id VARCHAR(50) NOT NULL REFERENCES knowledge_entities(entity_id),
    version_number INTEGER NOT NULL,

    -- Snapshot of entity at this version
    text TEXT NOT NULL,
    title VARCHAR(500),
    status VARCHAR(50) NOT NULL,
    type_specific_data JSONB DEFAULT '{}'::jsonb,
    quality_scores JSONB DEFAULT '{}'::jsonb,

    -- Version metadata
    change_type VARCHAR(50) NOT NULL, -- 'created', 'updated', 'deprecated', 'superseded', 'invalidated'
    change_reason TEXT,
    changed_by VARCHAR(200),
    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    metadata JSONB DEFAULT '{}'::jsonb,

    UNIQUE(entity_id, version_number)
);

CREATE INDEX idx_versions_entity ON knowledge_entity_versions(entity_id);
CREATE INDEX idx_versions_changed_at ON knowledge_entity_versions(changed_at);


-- Knowledge Provenance
-- Detailed tracking of where knowledge came from
CREATE TABLE IF NOT EXISTS knowledge_provenance (
    provenance_id SERIAL PRIMARY KEY,
    entity_id VARCHAR(50) NOT NULL REFERENCES knowledge_entities(entity_id),

    -- Source information
    source_type VARCHAR(50) NOT NULL, -- 'document', 'manual_entry', 'derived', 'imported'
    source_id VARCHAR(50), -- Reference to source (e.g., document_id)
    source_title VARCHAR(500),
    source_span TEXT,

    -- Extraction metadata
    extraction_method VARCHAR(100), -- 'dsl_rule', 'llm_extraction', 'manual'
    extraction_confidence FLOAT,
    extraction_timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- Validation
    validated BOOLEAN DEFAULT FALSE,
    validated_by VARCHAR(200),
    validated_at TIMESTAMP,

    metadata JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX idx_provenance_entity ON knowledge_provenance(entity_id);
CREATE INDEX idx_provenance_source ON knowledge_provenance(source_id);


-- Knowledge Context
-- Stores contextual information needed to understand entities
CREATE TABLE IF NOT EXISTS knowledge_context (
    context_id SERIAL PRIMARY KEY,
    entity_id VARCHAR(50) NOT NULL REFERENCES knowledge_entities(entity_id),

    -- Context types
    context_type VARCHAR(50) NOT NULL, -- 'heading', 'section', 'paragraph', 'list_context'
    context_text TEXT NOT NULL,
    context_position INTEGER, -- Order/position of context

    -- Reference to source
    source_block_id VARCHAR(50),

    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX idx_context_entity ON knowledge_context(entity_id);
CREATE INDEX idx_context_type ON knowledge_context(context_type);


-- ============================================================================
-- Candidate Tables (before they become entities)
-- ============================================================================

-- Knowledge Candidates
-- Pending entities that haven't been decided yet
CREATE TABLE IF NOT EXISTS knowledge_candidates (
    candidate_id VARCHAR(50) PRIMARY KEY,
    text TEXT NOT NULL,
    suggested_type VARCHAR(50) NOT NULL,

    -- Provenance
    source_doc_id VARCHAR(50) NOT NULL REFERENCES documents(document_id),
    source_doc_title VARCHAR(500) NOT NULL,
    source_span TEXT NOT NULL,

    -- Detection metadata
    confidence_hint FLOAT DEFAULT 0.0,
    detection_rule VARCHAR(200),

    -- Scoring
    scores JSONB DEFAULT '{}'::jsonb,
    total_score FLOAT,

    -- Decision
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    rejection_reason TEXT,

    -- Timestamps
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at TIMESTAMP,

    -- Extracted fields
    extracted_fields JSONB DEFAULT '{}'::jsonb,

    CONSTRAINT valid_candidate_status CHECK (status IN ('pending', 'accepted', 'rejected', 'review_required'))
);

CREATE INDEX idx_candidates_status ON knowledge_candidates(status);
CREATE INDEX idx_candidates_type ON knowledge_candidates(suggested_type);
CREATE INDEX idx_candidates_source_doc ON knowledge_candidates(source_doc_id);
CREATE INDEX idx_candidates_created_at ON knowledge_candidates(created_at);


-- ============================================================================
-- Relationship Tables (for Graph integration)
-- ============================================================================

-- Entity Relationships
-- Captures semantic relationships between entities
CREATE TABLE IF NOT EXISTS entity_relationships (
    relationship_id VARCHAR(50) PRIMARY KEY,
    from_entity_id VARCHAR(50) NOT NULL REFERENCES knowledge_entities(entity_id),
    to_entity_id VARCHAR(50) NOT NULL REFERENCES knowledge_entities(entity_id),
    relationship_type VARCHAR(50) NOT NULL,

    -- Relationship metadata
    strength FLOAT DEFAULT 1.0,
    context TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'::jsonb,

    CONSTRAINT valid_relationship_type CHECK (relationship_type IN (
        'DEPENDS_ON', 'CONFLICTS_WITH', 'REFINES', 'DERIVED_FROM',
        'IMPLEMENTS', 'SUPERSEDES'
    ))
);

CREATE INDEX idx_relationships_from ON entity_relationships(from_entity_id);
CREATE INDEX idx_relationships_to ON entity_relationships(to_entity_id);
CREATE INDEX idx_relationships_type ON entity_relationships(relationship_type);


-- ============================================================================
-- Audit and Governance Tables
-- ============================================================================

-- Entity Review History
-- Tracks all manual reviews and decisions
CREATE TABLE IF NOT EXISTS entity_reviews (
    review_id SERIAL PRIMARY KEY,
    entity_id VARCHAR(50) REFERENCES knowledge_entities(entity_id),
    candidate_id VARCHAR(50) REFERENCES knowledge_candidates(candidate_id),

    review_type VARCHAR(50) NOT NULL, -- 'candidate_review', 'entity_audit', 'conflict_resolution'
    reviewer VARCHAR(200) NOT NULL,
    decision VARCHAR(50) NOT NULL,
    comments TEXT,

    reviewed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX idx_reviews_entity ON entity_reviews(entity_id);
CREATE INDEX idx_reviews_candidate ON entity_reviews(candidate_id);
CREATE INDEX idx_reviews_reviewer ON entity_reviews(reviewer);


-- ============================================================================
-- Views for Common Queries
-- ============================================================================

-- Active entities with full provenance
CREATE OR REPLACE VIEW active_entities_with_provenance AS
SELECT
    e.*,
    d.title as document_title,
    d.source_level as document_source_level,
    p.extraction_method,
    p.extraction_confidence,
    p.validated
FROM knowledge_entities e
JOIN documents d ON e.source_doc_id = d.document_id
LEFT JOIN knowledge_provenance p ON e.entity_id = p.entity_id
WHERE e.status = 'active';


-- Candidates pending review
CREATE OR REPLACE VIEW candidates_pending_review AS
SELECT
    c.*,
    d.title as document_title,
    d.source_level
FROM knowledge_candidates c
JOIN documents d ON c.source_doc_id = d.document_id
WHERE c.status = 'review_required'
ORDER BY c.total_score DESC;


-- ============================================================================
-- Functions and Triggers
-- ============================================================================

-- Update timestamp trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply update timestamp trigger to knowledge_entities
CREATE TRIGGER update_knowledge_entities_updated_at
    BEFORE UPDATE ON knowledge_entities
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Apply update timestamp trigger to documents
CREATE TRIGGER update_documents_updated_at
    BEFORE UPDATE ON documents
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();


-- Function to create entity version on update
CREATE OR REPLACE FUNCTION create_entity_version()
RETURNS TRIGGER AS $$
BEGIN
    -- Only create version if content changed
    IF OLD.text != NEW.text OR OLD.status != NEW.status THEN
        INSERT INTO knowledge_entity_versions (
            entity_id,
            version_number,
            text,
            title,
            status,
            type_specific_data,
            quality_scores,
            change_type,
            change_reason,
            changed_at
        ) VALUES (
            NEW.entity_id,
            NEW.version,
            NEW.text,
            NEW.title,
            NEW.status,
            NEW.type_specific_data,
            NEW.quality_scores,
            CASE
                WHEN OLD.status = 'active' AND NEW.status = 'deprecated' THEN 'deprecated'
                WHEN OLD.status = 'active' AND NEW.status = 'superseded' THEN 'superseded'
                WHEN OLD.status = 'active' AND NEW.status = 'invalid' THEN 'invalidated'
                ELSE 'updated'
            END,
            'Automatic version on update',
            CURRENT_TIMESTAMP
        );
    END IF;

    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply versioning trigger
CREATE TRIGGER create_entity_version_on_update
    AFTER UPDATE ON knowledge_entities
    FOR EACH ROW
    EXECUTE FUNCTION create_entity_version();


-- ============================================================================
-- Sample Queries
-- ============================================================================

-- Find all active rules
-- SELECT * FROM knowledge_entities WHERE entity_type = 'Rule' AND status = 'active';

-- Find entities from SOP documents
-- SELECT * FROM active_entities_with_provenance WHERE document_source_level = 'SOP';

-- Find entities that depend on a specific entity
-- SELECT e.* FROM knowledge_entities e
-- JOIN entity_relationships r ON e.entity_id = r.from_entity_id
-- WHERE r.to_entity_id = 'ent-xxx' AND r.relationship_type = 'DEPENDS_ON';

-- Find all versions of an entity
-- SELECT * FROM knowledge_entity_versions
-- WHERE entity_id = 'ent-xxx'
-- ORDER BY version_number DESC;

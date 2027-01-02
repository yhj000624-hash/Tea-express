-- Tea-Express recommendation data extension, version 1.
-- Additive migration for tea_express_offline_ready.db.
-- Run on a new snapshot, not against the original database.
PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;

CREATE TABLE tea_menu_items (
    menu_item_id INTEGER PRIMARY KEY CHECK (menu_item_id > 0),
    tea_house_id INTEGER NOT NULL,
    item_name TEXT NOT NULL CHECK (LENGTH(TRIM(item_name)) > 0),
    item_category TEXT CHECK (item_category IS NULL OR item_category IN
        ('tea', 'coffee', 'dessert', 'food', 'set', 'other', 'unknown')),
    tea_type TEXT,

    -- All canonical prices are expressed in KRW.
    price INTEGER CHECK (price >= 0),

    serving_unit TEXT,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    UNIQUE (tea_house_id, menu_item_id),
    FOREIGN KEY (tea_house_id) REFERENCES tea_houses(tea_house_id) ON DELETE RESTRICT
) STRICT;

CREATE TABLE tea_experience_programs (
    program_id INTEGER PRIMARY KEY CHECK (program_id > 0),
    tea_house_id INTEGER NOT NULL,
    program_name TEXT NOT NULL CHECK (LENGTH(TRIM(program_name)) > 0),
    program_type TEXT NOT NULL DEFAULT 'unknown' CHECK (program_type IN
        ('learning', 'hands_on', 'tasting', 'mixed', 'other', 'unknown')),
    description TEXT,
    participation_method TEXT,
    korean_tea_context TEXT,
    english_learning_support TEXT NOT NULL DEFAULT 'unknown'
        CHECK (english_learning_support IN ('yes', 'no', 'unknown')),
    english_experience_support TEXT NOT NULL DEFAULT 'unknown'
        CHECK (english_experience_support IN ('yes', 'no', 'unknown')),
    reservation_available TEXT NOT NULL DEFAULT 'unknown'
        CHECK (reservation_available IN ('yes', 'no', 'unknown')),
    reservation_conditions TEXT,

    -- All canonical prices are expressed in KRW.
    price INTEGER CHECK (price >= 0),

    serving_unit TEXT,
    available_from TEXT,
    available_until TEXT,
    availability_status TEXT NOT NULL DEFAULT 'unknown'
        CHECK (availability_status IN ('available', 'unavailable', 'ended', 'unknown')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (available_from IS NULL OR available_until IS NULL OR available_from <= available_until),
    UNIQUE (tea_house_id, program_id),
    FOREIGN KEY (tea_house_id) REFERENCES tea_houses(tea_house_id) ON DELETE RESTRICT
) STRICT;

-- Atomic factual attributes; scope_key distinguishes different subjects, e.g.
-- venue, destination:<stable-id>, or a contextual observation scope.
-- A NULL value represents an unresolved/unknown canonical fact.
-- JSON permits booleans, numbers, strings and structured relationship data.
CREATE TABLE tea_house_attributes (
    attribute_id INTEGER PRIMARY KEY CHECK (attribute_id > 0),
    tea_house_id INTEGER NOT NULL,
    attribute_name TEXT NOT NULL CHECK (LENGTH(TRIM(attribute_name)) > 0),
    scope_key TEXT NOT NULL DEFAULT 'venue' CHECK (LENGTH(TRIM(scope_key)) > 0),
    attribute_value_json TEXT CHECK (
        attribute_value_json IS NULL OR
        (json_valid(attribute_value_json) AND json_type(attribute_value_json) != 'null')
    ),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    UNIQUE (tea_house_id, attribute_name, scope_key),
    UNIQUE (tea_house_id, attribute_id),
    FOREIGN KEY (tea_house_id) REFERENCES tea_houses(tea_house_id) ON DELETE RESTRICT
) STRICT;

-- Per-field workflow metadata, separate from canonical facts.
-- A venue-level field has all three optional target IDs NULL.
-- For an item/program/attribute field exactly one ID is populated.
-- Absence of a state row is UNTRACKED, not evidence of no collection.
CREATE TABLE recommendation_field_states (
    field_state_id INTEGER PRIMARY KEY CHECK (field_state_id > 0),
    tea_house_id INTEGER NOT NULL,
    menu_item_id INTEGER,
    program_id INTEGER,
    attribute_id INTEGER,
    field_name TEXT NOT NULL CHECK (LENGTH(TRIM(field_name)) > 0),
    collection_status TEXT NOT NULL DEFAULT 'not_collected'
        CHECK (collection_status IN ('not_collected', 'not_found', 'collected')),
    verification_status TEXT NOT NULL DEFAULT 'unverified'
        CHECK (verification_status IN ('unverified', 'verified', 'rejected')),
    conflict_status TEXT NOT NULL DEFAULT 'unchecked'
        CHECK (conflict_status IN ('unchecked', 'no_known_conflict', 'conflicting', 'resolved')),
    freshness_status TEXT NOT NULL DEFAULT 'unchecked'
        CHECK (freshness_status IN ('unchecked', 'current', 'stale')),
    applicability_status TEXT NOT NULL DEFAULT 'unknown'
        CHECK (applicability_status IN ('applicable', 'not_applicable', 'unknown')),
    last_attempted_at TEXT,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK ((menu_item_id IS NOT NULL) + (program_id IS NOT NULL)
           + (attribute_id IS NOT NULL) <= 1),
    CHECK (verification_status != 'verified' OR collection_status = 'collected'),
    FOREIGN KEY (tea_house_id) REFERENCES tea_houses(tea_house_id) ON DELETE RESTRICT,
    FOREIGN KEY (tea_house_id, menu_item_id)
        REFERENCES tea_menu_items(tea_house_id, menu_item_id) ON DELETE RESTRICT,
    FOREIGN KEY (tea_house_id, program_id)
        REFERENCES tea_experience_programs(tea_house_id, program_id) ON DELETE RESTRICT,
    FOREIGN KEY (tea_house_id, attribute_id)
        REFERENCES tea_house_attributes(tea_house_id, attribute_id) ON DELETE RESTRICT
) STRICT;

-- SQLite treats NULL values as distinct in ordinary UNIQUE constraints.
-- Positive IDs and coalescing NULL to 0 enforce uniqueness for all scopes.
CREATE UNIQUE INDEX uq_recommendation_field_scope
ON recommendation_field_states (
    tea_house_id, COALESCE(menu_item_id, 0), COALESCE(program_id, 0),
    COALESCE(attribute_id, 0), field_name
);

-- Many observations/evidence records can support a field state.
-- Preserve old provenance by reference rather than automatically promoting it.
-- evidence verification is separate from semantic Reviewer outcomes.
CREATE TABLE recommendation_evidence (
    recommendation_evidence_id INTEGER PRIMARY KEY,
    field_state_id INTEGER NOT NULL,
    observed_value_json TEXT NOT NULL CHECK (json_valid(observed_value_json)),
    source_type TEXT,
    source_url TEXT,
    quote TEXT,
    reference_note TEXT,
    collected_at TEXT,
    published_on TEXT,
    checked_at TEXT,
    source_verification_status TEXT NOT NULL DEFAULT 'unverified'
        CHECK (source_verification_status IN ('unverified', 'verified', 'rejected')),
    branch_match_status TEXT NOT NULL DEFAULT 'unchecked'
        CHECK (branch_match_status IN ('unchecked', 'matched', 'mismatch', 'uncertain')),
    quote_verification_status TEXT NOT NULL DEFAULT 'unchecked'
        CHECK (quote_verification_status IN ('unchecked', 'verified', 'mismatch', 'not_applicable')),
    legacy_evidence_id INTEGER,
    legacy_candidate_id INTEGER,
    CHECK ((legacy_evidence_id IS NOT NULL) + (legacy_candidate_id IS NOT NULL) <= 1),
    CHECK (
        legacy_evidence_id IS NOT NULL OR legacy_candidate_id IS NOT NULL OR
        (
            NULLIF(TRIM(source_type), '') IS NOT NULL AND
            (NULLIF(TRIM(source_url), '') IS NOT NULL OR
             NULLIF(TRIM(reference_note), '') IS NOT NULL)
        )
    ),
    CHECK (source_verification_status != 'verified' OR checked_at IS NOT NULL),
    CHECK (quote_verification_status != 'verified' OR
        NULLIF(TRIM(quote), '') IS NOT NULL OR legacy_evidence_id IS NOT NULL),
    FOREIGN KEY (field_state_id)
        REFERENCES recommendation_field_states(field_state_id) ON DELETE RESTRICT,
    FOREIGN KEY (legacy_evidence_id) REFERENCES detail_evidence(evidence_id) ON DELETE RESTRICT,
    FOREIGN KEY (legacy_candidate_id) REFERENCES enrichment_candidates(candidate_id) ON DELETE RESTRICT
) STRICT;

-- Reject cross-venue legacy links both on insertion and update.
CREATE TRIGGER recommendation_evidence_venue_insert
BEFORE INSERT ON recommendation_evidence
BEGIN
    SELECT CASE WHEN NEW.legacy_evidence_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM detail_evidence e
        JOIN recommendation_field_states s ON s.tea_house_id = e.tea_house_id
        WHERE e.evidence_id = NEW.legacy_evidence_id AND s.field_state_id = NEW.field_state_id
    ) THEN RAISE(ABORT, 'Legacy evidence venue mismatch') END;
    SELECT CASE WHEN NEW.legacy_candidate_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM enrichment_candidates c
        JOIN recommendation_field_states s ON s.tea_house_id = c.tea_house_id
        WHERE c.candidate_id = NEW.legacy_candidate_id AND s.field_state_id = NEW.field_state_id
    ) THEN RAISE(ABORT, 'Legacy candidate venue mismatch') END;
END;

CREATE TRIGGER recommendation_evidence_venue_update
BEFORE UPDATE OF field_state_id, legacy_evidence_id, legacy_candidate_id ON recommendation_evidence
BEGIN
    SELECT CASE WHEN NEW.legacy_evidence_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM detail_evidence e
        JOIN recommendation_field_states s ON s.tea_house_id = e.tea_house_id
        WHERE e.evidence_id = NEW.legacy_evidence_id AND s.field_state_id = NEW.field_state_id
    ) THEN RAISE(ABORT, 'Legacy evidence venue mismatch') END;
    SELECT CASE WHEN NEW.legacy_candidate_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM enrichment_candidates c
        JOIN recommendation_field_states s ON s.tea_house_id = c.tea_house_id
        WHERE c.candidate_id = NEW.legacy_candidate_id AND s.field_state_id = NEW.field_state_id
    ) THEN RAISE(ABORT, 'Legacy candidate venue mismatch') END;
END;

-- Scope identity is immutable once registered; change metadata instead.
CREATE TRIGGER recommendation_field_scope_immutable
BEFORE UPDATE OF tea_house_id, menu_item_id, program_id, attribute_id, field_name
ON recommendation_field_states
WHEN NEW.tea_house_id IS NOT OLD.tea_house_id
  OR NEW.menu_item_id IS NOT OLD.menu_item_id
  OR NEW.program_id IS NOT OLD.program_id
  OR NEW.attribute_id IS NOT OLD.attribute_id
  OR NEW.field_name IS NOT OLD.field_name
BEGIN
    SELECT RAISE(ABORT, 'Field scope is immutable');
END;

CREATE INDEX idx_tea_menu_items_venue ON tea_menu_items(tea_house_id);
CREATE INDEX idx_tea_experience_programs_venue ON tea_experience_programs(tea_house_id);
CREATE INDEX idx_tea_house_attributes_venue ON tea_house_attributes(tea_house_id);
CREATE INDEX idx_recommendation_evidence_field ON recommendation_evidence(field_state_id);
CREATE INDEX idx_recommendation_evidence_legacy ON recommendation_evidence(legacy_evidence_id);
CREATE INDEX idx_recommendation_evidence_candidate ON recommendation_evidence(legacy_candidate_id);

COMMIT;

-- =====================================================
-- Tea-Express Database Schema
-- Version: 0.1.0
-- Created: 2026-12-25
-- Database: SQLite
-- =====================================================

PRAGMA foreign_keys = ON;

BEGIN TRANSACTION;

-- =====================================================
-- Table 1: Canonical Tea House Information
-- =====================================================

CREATE TABLE IF NOT EXISTS tea_houses (

    tea_house_id INTEGER PRIMARY KEY,

    name_ko TEXT,
    name_en TEXT,

    road_address TEXT,
    jibun_address TEXT,

    latitude REAL,
    longitude REAL,

    phone TEXT,
    category TEXT,

    business_status TEXT NOT NULL DEFAULT 'unknown',

    district TEXT,
    website_url TEXT,

    created_at TEXT NOT NULL DEFAULT (
        strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
    ),

    updated_at TEXT NOT NULL DEFAULT (
        strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
    ),

    CHECK (
        NULLIF(TRIM(name_ko), '') IS NOT NULL
        OR
        NULLIF(TRIM(name_en), '') IS NOT NULL
    ),

    CHECK (
        NULLIF(TRIM(road_address), '') IS NOT NULL
        OR
        NULLIF(TRIM(jibun_address), '') IS NOT NULL
        OR
        (latitude IS NOT NULL AND longitude IS NOT NULL)
    ),

    CHECK (latitude BETWEEN -90 AND 90),

    CHECK (longitude BETWEEN -180 AND 180),

    CHECK (
        (latitude IS NULL AND longitude IS NULL)
        OR
        (latitude IS NOT NULL AND longitude IS NOT NULL)
    ),

    CHECK (
        business_status IN (
            'operational',
            'temporarily_closed',
            'permanently_closed',
            'unknown'
        )
    ),

    CHECK (
        category IN (
            'traditional_tea_house',
            'tea_house',
            'specialty_tea_shop',
            'tea_experience_venue',
            'other',
            'unknown'
        )
    )

) STRICT;

-- =====================================================
-- Table 2: Provider-specific Place Information
-- =====================================================

CREATE TABLE IF NOT EXISTS place_sources (

    source_record_id INTEGER PRIMARY KEY,

    tea_house_id INTEGER NOT NULL,

    provider TEXT NOT NULL,
    source_place_id TEXT NOT NULL,

    source_name TEXT NOT NULL,
    source_address TEXT,

    source_latitude REAL,
    source_longitude REAL,

    source_phone TEXT,
    source_category TEXT,
    source_business_status TEXT,

    rating REAL,
    review_count INTEGER,

    source_url TEXT,
    source_website_url TEXT,

    first_collected_at TEXT NOT NULL,

    last_collected_at TEXT NOT NULL,

    FOREIGN KEY (tea_house_id)
        REFERENCES tea_houses (tea_house_id)
        ON DELETE RESTRICT,
    -- 동일 지도 서비스에서 반복적으로 발견되는 매장 레코드의 중복 저장을 방지
    UNIQUE (provider, source_place_id),

    CHECK (
        provider IN (
            'google_maps',
            'kakao_map',
            'sbiz_public_data',
            'seoul_license',
            'visitseoul'
        )
    ),

    CHECK (LENGTH(TRIM(source_place_id)) > 0),

    CHECK (LENGTH(TRIM(source_name)) > 0),

    CHECK (source_latitude BETWEEN -90 AND 90),

    CHECK (source_longitude BETWEEN -180 AND 180),

    CHECK (
        (source_latitude IS NULL AND source_longitude IS NULL)
        OR
        (source_latitude IS NOT NULL
         AND source_longitude IS NOT NULL)
    ),

    CHECK (rating BETWEEN 0 AND 5),

    CHECK (review_count >= 0),

    CHECK (last_collected_at >= first_collected_at)

) STRICT;

-- =====================================================
-- Table 3: Facilities and International User Support
-- =====================================================

CREATE TABLE IF NOT EXISTS tea_house_details (

    tea_house_id INTEGER PRIMARY KEY,

    opening_hours TEXT,
    closed_days TEXT,
    menu TEXT,

    price_min INTEGER,
    price_max INTEGER,
    currency TEXT,

    reservation_available TEXT NOT NULL DEFAULT 'unknown',

    parking_available TEXT NOT NULL DEFAULT 'unknown',

    english_menu TEXT NOT NULL DEFAULT 'unknown',

    english_speaking_staff TEXT NOT NULL DEFAULT 'unknown',

    english_tea_experience TEXT NOT NULL DEFAULT 'unknown',

    english_website TEXT NOT NULL DEFAULT 'unknown',

    updated_at TEXT NOT NULL DEFAULT (
        strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
    ),

    FOREIGN KEY (tea_house_id)
        REFERENCES tea_houses (tea_house_id)
        ON DELETE RESTRICT,

    CHECK (
        opening_hours IS NULL
        OR json_valid(opening_hours)
    ),

    CHECK (
        closed_days IS NULL
        OR json_valid(closed_days)
    ),

    CHECK (
        menu IS NULL
        OR json_valid(menu)
    ),

    CHECK (price_min >= 0),

    CHECK (price_max >= 0),

    CHECK (
        price_min IS NULL
        OR price_max IS NULL
        OR price_min <= price_max
    ),

    CHECK (
        (price_min IS NULL AND price_max IS NULL)
        OR
        (
            currency IS NOT NULL
            AND LENGTH(TRIM(currency)) = 3
        )
    ),

    CHECK (
        reservation_available IN ('yes', 'no', 'unknown')
    ),

    CHECK (
        parking_available IN ('yes', 'no', 'unknown')
    ),

    CHECK (
        english_menu IN ('yes', 'no', 'unknown')
    ),

    CHECK (
        english_speaking_staff IN ('yes', 'no', 'unknown')
    ),

    CHECK (
        english_tea_experience IN ('yes', 'no', 'unknown')
    ),

    CHECK (
        english_website IN ('yes', 'no', 'unknown')
    )

) STRICT;

-- =====================================================
-- Table 4: Data Collection History
-- =====================================================

CREATE TABLE IF NOT EXISTS collection_logs (

    collection_id INTEGER PRIMARY KEY,

    source_record_id INTEGER NOT NULL,

    search_keyword TEXT NOT NULL,
    search_region TEXT NOT NULL,

    collected_at TEXT NOT NULL,

    collection_method TEXT NOT NULL,

    run_id TEXT NOT NULL,

    FOREIGN KEY (source_record_id)
        REFERENCES place_sources (source_record_id)
        ON DELETE RESTRICT,

    CHECK (LENGTH(TRIM(search_keyword)) > 0),

    CHECK (LENGTH(TRIM(search_region)) > 0),

    CHECK (LENGTH(TRIM(run_id)) > 0),

    CHECK (
        collection_method IN (
            'api',
            'browser_automation',
            'manual',
            'csv_import'
        )
    )

) STRICT;

-- =====================================================
-- Table 5: Evidence and Field-level Provenance
-- =====================================================

CREATE TABLE IF NOT EXISTS detail_evidence (

    evidence_id INTEGER PRIMARY KEY,

    tea_house_id INTEGER NOT NULL,

    source_record_id INTEGER,

    field_name TEXT NOT NULL,
    observed_value TEXT NOT NULL,

    source_type TEXT NOT NULL,
    source_url TEXT,

    quote TEXT,
    reference_note TEXT,

    checked_at TEXT NOT NULL,

    FOREIGN KEY (tea_house_id)
        REFERENCES tea_houses (tea_house_id)
        ON DELETE RESTRICT,

    FOREIGN KEY (source_record_id)
        REFERENCES place_sources (source_record_id)
        ON DELETE RESTRICT,

    CHECK (
        field_name IN (
            'name_ko',
            'name_en',
            'road_address',
            'jibun_address',
            'latitude',
            'longitude',
            'phone',
            'category',
            'district',
            'business_status',
            'license_business_status',
            'website_url',
            'opening_hours',
            'closed_days',
            'menu',
            'price_min',
            'price_max',
            'currency',
            'reservation_available',
            'parking_available',
            'english_menu',
            'english_speaking_staff',
            'english_tea_experience',
            'english_website'
        )
    ),

    CHECK (
        source_type IN (
            'google_maps',
            'kakao_map',
            'sbiz_public_data',
            'seoul_license',
            'visitseoul',
            'official_website',
            'official_social_media',
            'third_party_website',
            'direct_confirmation'
        )
    ),

    CHECK (LENGTH(TRIM(observed_value)) > 0),

    CHECK (
        (
            source_type = 'direct_confirmation'
            AND NULLIF(TRIM(reference_note), '') IS NOT NULL
        )
        OR
        (
            source_type != 'direct_confirmation'
            AND NULLIF(TRIM(source_url), '') IS NOT NULL
        )
    )

) STRICT;

-- =====================================================
-- Database Indexes
-- =====================================================

CREATE INDEX IF NOT EXISTS idx_tea_houses_name_ko
ON tea_houses (name_ko);

CREATE INDEX IF NOT EXISTS idx_tea_houses_name_en
ON tea_houses (name_en);

CREATE INDEX IF NOT EXISTS idx_tea_houses_district
ON tea_houses (district);

CREATE INDEX IF NOT EXISTS idx_tea_houses_category
ON tea_houses (category);

CREATE INDEX IF NOT EXISTS idx_tea_houses_coordinates
ON tea_houses (latitude, longitude);

CREATE INDEX IF NOT EXISTS idx_place_sources_tea_house_id
ON place_sources (tea_house_id);

CREATE INDEX IF NOT EXISTS idx_collection_logs_source_id
ON collection_logs (source_record_id);

CREATE INDEX IF NOT EXISTS idx_collection_logs_run_id
ON collection_logs (run_id);

CREATE INDEX IF NOT EXISTS idx_detail_evidence_field
ON detail_evidence (tea_house_id, field_name);

CREATE INDEX IF NOT EXISTS idx_detail_evidence_source
ON detail_evidence (source_record_id);

-- =====================================================
-- End of Schema
-- =====================================================

COMMIT;
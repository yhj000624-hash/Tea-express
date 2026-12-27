
# Tea-Express Data Dictionary

**English** | [한국어](./data_dictionary.ko.md)

- Version: 0.1.0
- Created: 2026-12-25
- Status: Draft
- Database: SQLite

## 1. Overview

This document defines the fields, data types, constraints,
data sources, and missing value policies for the
Tea-Express database.

The database separates canonical tea house information,
provider-specific records, collection metadata,
and evidence-based supplementary information.

## 2. Field Definition Conventions

### Required Status

| Value | Description |
|---|---|
| Yes | A value must be stored |
| No | NULL is permitted |
| Conditional | Required under specified conditions |

### Data Source Types

| Source | Description |
|---|---|
| Provider | Google Maps or Kakao Map |
| System | Generated internally by the database or pipeline |
| Derived | Generated through normalization or integration |
| Enrichment | Verified through supplementary sources |

### Data Types

| Type | Description |
|---|---|
| INTEGER | Integer values |
| REAL | Floating-point values |
| TEXT | Strings and ISO 8601 timestamps |
| JSON (TEXT) | Structured JSON stored as text |

All timestamps should be stored in UTC using ISO 8601.

Example: 2026-12-25T10:00:00Z

## 3. Table: tea_houses

Stores canonical information about unique physical tea houses.

One record represents one physical establishment.

| Field | Type | Required | Source | Description |
|---|---|---|---|---|
| tea_house_id | INTEGER | Yes | System | Primary key |
| name_ko | TEXT | Conditional | Provider / Enrichment | Korean name |
| name_en | TEXT | Conditional | Provider / Enrichment | English name |
| road_address | TEXT | Conditional | Provider / Derived | Road name address |
| jibun_address | TEXT | Conditional | Provider / Derived | Land lot address |
| latitude | REAL | Conditional | Provider | Latitude |
| longitude | REAL | Conditional | Provider | Longitude |
| phone | TEXT | No | Provider / Enrichment | Phone number |
| category | TEXT | No | Derived | Standardized category |
| business_status | TEXT | Yes | Provider / Enrichment | Business operating status |
| district | TEXT | No | Derived | Administrative district |
| website_url | TEXT | No | Provider / Enrichment | Official website |
| created_at | TEXT | Yes | System | Initial creation timestamp |
| updated_at | TEXT | Yes | System | Last update timestamp |

### Constraints

- tea_house_id: PRIMARY KEY
- At least one non-empty name must exist.
- At least one address or a valid coordinate pair must exist.
- Latitude must be between -90 and 90.
- Longitude must be between -180 and 180.
- Latitude and longitude must be provided together.
- Phone numbers must be stored as text.

### Business Status

Allowed values:

- operational
- temporarily_closed
- permanently_closed
- unknown

Default: unknown

### Missing Value Policy

- Missing optional fields: NULL
- Unverified business status: unknown
- Missing both names: exclude from the canonical table
- Missing all location information: manual review

## 4. Table: place_sources

Stores provider-specific information.

Multiple provider records may refer to the same tea house.

| Field | Type | Required | Source | Description |
|---|---|---|---|---|
| source_record_id | INTEGER | Yes | System | Primary key |
| tea_house_id | INTEGER | Yes | System | Foreign key |
| provider | TEXT | Yes | System | Data provider |
| source_place_id | TEXT | Yes | Provider | Provider-specific place ID |
| source_name | TEXT | Yes | Provider | Original place name |
| source_address | TEXT | No | Provider | Original address |
| source_latitude | REAL | No | Provider | Original latitude |
| source_longitude | REAL | No | Provider | Original longitude |
| source_phone | TEXT | No | Provider | Original phone number |
| source_category | TEXT | No | Provider | Original category |
| source_business_status | TEXT | No | Provider | Original business status |
| rating | REAL | No | Provider | Provider-specific rating |
| review_count | INTEGER | No | Provider | Number of reviews |
| source_url | TEXT | No | Provider | Map listing URL |
| source_website_url | TEXT | No | Provider | Listed website URL |
| first_collected_at | TEXT | Yes | System | First collection timestamp |
| last_collected_at | TEXT | Yes | System | Latest collection timestamp |

### Constraints

- source_record_id: PRIMARY KEY
- tea_house_id: FOREIGN KEY
- UNIQUE(provider, source_place_id)
- provider: google_maps or kakao_map
- rating: between 0 and 5 when using a verified five-point scale
- review_count: non-negative integer

### Missing Value Policy

- Missing optional provider information: NULL
- Missing provider place ID: manual review
- Missing rating: NULL, not zero
- Missing review count: NULL
- Confirmed zero reviews: 0

Provider-specific values must not be overwritten by
values from another provider.

## 5. Table: tea_house_details

Stores supplementary facilities, services,
and international user support information.

| Field | Type | Required | Source | Description |
|---|---|---|---|---|
| tea_house_id | INTEGER | Yes | System | Primary and foreign key |
| opening_hours | JSON (TEXT) | No | Provider / Enrichment | Weekly opening hours |
| closed_days | JSON (TEXT) | No | Provider / Enrichment | Regular closing days |
| menu | JSON (TEXT) | No | Provider / Enrichment | Menu information |
| price_min | INTEGER | No | Provider / Enrichment | Minimum verified price |
| price_max | INTEGER | No | Provider / Enrichment | Maximum verified price |
| currency | TEXT | Conditional | Provider / Enrichment | Currency code |
| reservation_available | TEXT | Yes | Provider / Enrichment | Reservation availability |
| parking_available | TEXT | Yes | Provider / Enrichment | Parking availability |
| english_menu | TEXT | Yes | Enrichment | English menu availability |
| english_speaking_staff | TEXT | Yes | Enrichment | English-speaking staff |
| english_tea_experience | TEXT | Yes | Enrichment | English tea experience |
| english_website | TEXT | Yes | Enrichment | English website availability |
| updated_at | TEXT | Yes | System | Last update timestamp |

### Availability Status

Allowed values:

- yes: supported by affirmative evidence
- no: supported by negative evidence
- unknown: insufficient evidence

Default: unknown

### Constraints

- tea_house_id: PRIMARY KEY and FOREIGN KEY
- price_min and price_max must be non-negative.
- price_min must not exceed price_max when both exist.
- Currency is required when a price is available.
- Currency should use ISO 4217 codes, such as KRW.
- JSON fields must contain valid JSON when provided.

### Missing Value Policy

- Missing opening hours, menu, or prices: NULL
- Unverified availability: unknown
- Absence of information must not be interpreted as no.

## 6. Table: collection_logs

Stores successful place discovery events
and collection metadata.

| Field | Type | Required | Source | Description |
|---|---|---|---|---|
| collection_id | INTEGER | Yes | System | Primary key |
| source_record_id | INTEGER | Yes | System | Foreign key |
| search_keyword | TEXT | Yes | System | Search keyword |
| search_region | TEXT | Yes | System | Target search region |
| collected_at | TEXT | Yes | System | Collection timestamp |
| collection_method | TEXT | Yes | System | Collection method |
| run_id | TEXT | Yes | System | Collection run identifier |

### Constraints

- collection_id: PRIMARY KEY
- source_record_id: FOREIGN KEY
- All metadata fields must be provided.

### Collection Method

Allowed values:

- api
- browser_automation
- manual

Failed searches and searches returning no results
are recorded separately in execution logs.

## 7. Table: detail_evidence

Stores evidence supporting supplementary information.

| Field | Type | Required | Source | Description |
|---|---|---|---|---|
| evidence_id | INTEGER | Yes | System | Primary key |
| tea_house_id | INTEGER | Yes | System | Foreign key |
| field_name | TEXT | Yes | System | Supported field |
| observed_value | TEXT | Yes | Provider / Enrichment | Observed value |
| source_type | TEXT | Yes | System | Evidence source type |
| source_url | TEXT | Conditional | Provider / Enrichment | Evidence URL |
| quote | TEXT | No | Provider / Enrichment | Permitted evidence excerpt |
| checked_at | TEXT | Yes | System | Verification timestamp |

### Evidence Source Types

- google_maps
- kakao_map
- official_website
- official_social_media
- third_party_website
- direct_confirmation

### Constraints

- evidence_id: PRIMARY KEY
- tea_house_id: FOREIGN KEY
- field_name must refer to a supported database field.
- Online evidence must include a source URL.
- Non-URL evidence requires a separate traceable record.

### Missing Value Policy

- Unavailable permitted excerpt: NULL
- Untraceable evidence must not support a verified claim.

## 8. General Data Quality Rules

- Do not impute missing factual information.
- Do not convert unknown values into negative values.
- Preserve provider-specific ratings and identifiers.
- Normalize data without losing source traceability.
- Store only data permitted by the provider's policies.
- Keep ambiguous records separate until reviewed.

## 9. Future Extension

The following tables are reserved for future development:

- evaluations
- evaluation_evidence

AI agent evaluations will be managed separately
from factual place information.

## 10. Current Limitations

Field availability and storage permissions have not yet
been verified against actual provider responses.

The schema may be revised after collection tests.

## 11. Related Documents

- [Schema Design](./schema.md)
- [Data Policy](./data_policy.md)
- [SQL Schema](./schema.sql)

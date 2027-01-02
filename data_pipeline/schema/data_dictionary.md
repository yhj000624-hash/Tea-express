# Tea-Express Data Dictionary

**English** | [한국어](./data_dictionary.ko.md)

- Version: 0.3.0
- Created: 2026-12-25
- Last updated: 2027-01-02
- Status: Implementation and improvement in progress
- Database: SQLite

## 1. Overview

This document defines the fields, data types, constraints, data sources, and missing value management rules of the Tea-Express database.

Canonical establishment information, provider-specific records, detailed attributes, collection metadata, and supporting evidence are managed separately.

The database is designed to support multi-source data integration and enrichment using public datasets, tourism data, and additional web-based information.

It is intended to provide structured establishment information for the future LangGraph-based Tea-Express V5 agent.

## 2. Common Field Definitions

### 2.1 Required Fields

| Value | Description |
|---|---|
| Yes | A value must be stored |
| No | NULL is permitted |
| Conditional | Required under specific conditions |

### 2.2 Data Source Types

| Type | Description |
|---|---|
| Provider | Information collected from external data providers, including public datasets, tourism data, and map APIs |
| System | Information generated internally by the database or pipeline |
| Derived | Information generated through normalization, classification, deduplication, or data integration |
| Enrichment | Information obtained through additional data sources and supporting evidence |

### 2.3 Primary Data Providers

| Data Provider | Information Used |
|---|---|
| SEMAS commercial establishment data | Basic establishment information, addresses, coordinates, and business categories |
| Seoul restaurant licensing data | Establishment information, addresses, licensing, and operational information |
| Visit Seoul | Tourism and tea house-related information |
| Korea Tourism Organization TourAPI | Tourism, experiences, and detailed establishment information |
| OpenStreetMap | Geographic and establishment information |
| Good Price Store public data | Price-related and establishment information |
| Official websites and publicly accessible web pages | Opening hours, menus, facilities, and international visitor support |
| Google Places API | Initial collection experiments and permitted retrieval |
| Kakao Local API | Initial collection experiments and permitted retrieval |

Tavily is used as a web search tool, while Gemini is used for information extraction and structuring. Neither tool is treated as an original source of factual establishment information.

### 2.4 Data Types

| Type | Description |
|---|---|
| INTEGER | Integer values |
| REAL | Floating-point values |
| TEXT | Strings and timestamp information |
| JSON (TEXT) | Valid JSON structures stored as TEXT |

All timestamps should be stored in UTC using an ISO 8601 format.

Example: `2026-12-25T10:00:00Z`

### 2.5 Missing Value Representation

| Representation | Meaning |
|---|---|
| NULL | Information is absent or has not been obtained |
| unknown | Insufficient evidence to determine the status |
| no | Evidence confirms that a service or feature is unavailable |
| 0 | A numerical value has been confirmed to be zero |

NULL, unknown, no, and zero represent different conditions and must be managed separately.

## 3. Table: tea_houses

Stores canonical tea house information after entity resolution and deduplication.

Each record is intended to represent one physical establishment.

### 3.1 Field Definitions

| Field Name | Type | Required | Source | Description |
|---|---|---|---|---|
| tea_house_id | INTEGER | Yes | System | Internal unique identifier and primary key |
| name_ko | TEXT | Conditional | Provider / Enrichment | Korean establishment name |
| name_en | TEXT | Conditional | Provider / Enrichment | English establishment name |
| road_address | TEXT | Conditional | Provider / Derived | Road-name address |
| jibun_address | TEXT | Conditional | Provider / Derived | Land-lot address |
| latitude | REAL | Conditional | Provider / Enrichment | Canonical latitude |
| longitude | REAL | Conditional | Provider / Enrichment | Canonical longitude |
| phone | TEXT | No | Provider / Enrichment | Canonical phone number |
| category | TEXT | No | Derived | Standardized establishment category |
| business_status | TEXT | Yes | Provider / Derived / Enrichment | Integrated business status |
| district | TEXT | No | Provider / Derived | Administrative district of Seoul |
| website_url | TEXT | No | Provider / Enrichment | Verified official website URL |
| created_at | TEXT | Yes | System | Initial registration timestamp |
| updated_at | TEXT | Yes | System | Last update timestamp |

### 3.2 Constraints

- `tea_house_id`: Primary Key.
- At least one Korean or English establishment name must exist.
- An address or a valid latitude and longitude pair must exist.
- Latitude range: -90 to 90.
- Longitude range: -180 to 180.
- Latitude and longitude must both exist or both be NULL.
- Phone numbers are stored as strings rather than numerical values.

### 3.3 Establishment Categories

| Value | Description |
|---|---|
| traditional_tea_house | Traditional Korean tea house |
| tea_house | General tea house or tea room |
| specialty_tea_shop | Specialty tea shop |
| tea_experience_venue | Tea ceremony or tea culture experience venue |
| other | Other establishment |
| unknown | Unclassified establishment |

Canonical categories are determined through normalization and review when necessary, rather than automatically copying source-specific business categories.

### 3.4 Business Status

| Value | Description |
|---|---|
| operational | Currently operating |
| temporarily_closed | Temporarily closed |
| permanently_closed | Permanently closed |
| unknown | Unverified status |

Default value: `unknown`

Administrative licensing status may not always reflect the actual operational status of an establishment. Source meaning and information freshness should therefore be considered.

### 3.5 Missing Value Management

- Missing optional fields: NULL.
- Unverified business status: unknown.
- Both establishment names missing: exclude from canonical storage.
- Both address and coordinates missing: retain for review.
- Unverified official website: NULL.

## 4. Table: place_sources

Stores provider-specific establishment information and original source identifiers.

Multiple records from different providers may reference the same canonical tea house.

### 4.1 Field Definitions

| Field Name | Type | Required | Source | Description |
|---|---|---|---|---|
| source_record_id | INTEGER | Yes | System | Source record primary key |
| tea_house_id | INTEGER | Yes | System | Canonical establishment foreign key |
| provider | TEXT | Yes | System | Data provider identifier |
| source_place_id | TEXT | Yes | Provider / Derived | Unique source-specific record identifier |
| source_name | TEXT | Yes | Provider | Establishment name provided by the source |
| source_address | TEXT | No | Provider | Address provided by the source |
| source_latitude | REAL | No | Provider | Latitude provided by the source |
| source_longitude | REAL | No | Provider | Longitude provided by the source |
| source_phone | TEXT | No | Provider | Phone number provided by the source |
| source_category | TEXT | No | Provider | Original establishment category |
| source_business_status | TEXT | No | Provider / Derived | Source-specific operational or administrative status |
| rating | REAL | No | Provider | Source-specific rating |
| review_count | INTEGER | No | Provider | Source-specific review count |
| source_url | TEXT | No | Provider / Enrichment | Original dataset or establishment information URL |
| source_website_url | TEXT | No | Provider | Website URL provided by the source |
| first_collected_at | TEXT | Yes | System | Initial collection timestamp |
| last_collected_at | TEXT | Yes | System | Latest collection timestamp |

### 4.2 Source Identifier Management

Provider-issued unique identifiers are preferred whenever available.

Examples include:

- Commercial establishment identification numbers
- Business licensing management numbers
- TourAPI content IDs
- OpenStreetMap element identifiers
- Map service place IDs

If an original unique identifier is unavailable, the record should only be stored when a reproducible and collision-resistant identifier generation rule has been defined.

The permitted `provider` codes and source identifier formats follow the definitions in the SQL schema and respective database loading modules.

### 4.3 Constraints

- `source_record_id`: Primary Key.
- `tea_house_id`: Foreign Key.
- UNIQUE(provider, source_place_id).
- Source name and source identifier must not be empty.
- Ratings using a five-point scale must be between 0 and 5.
- Review counts must be non-negative integers.
- Latitude and longitude must remain within valid ranges.
- Coordinate pair integrity must be maintained.
- The latest collection timestamp must not precede the initial collection timestamp.

### 4.4 Missing Value Management

- Missing optional fields: NULL.
- Missing source identifier: review or apply an approved identifier generation rule.
- Unavailable rating: NULL.
- Unavailable review count: NULL.
- Confirmed zero reviews: 0.

Information from one provider must not overwrite records belonging to another provider.

## 5. Table: tea_house_details

Stores detailed establishment attributes, visitor facilities, and international visitor support information.

### 5.1 Field Definitions

| Field Name | Type | Required | Source | Description |
|---|---|---|---|---|
| tea_house_id | INTEGER | Yes | System | Primary key and establishment foreign key |
| opening_hours | JSON (TEXT) | No | Provider / Enrichment | Opening hours by day |
| closed_days | JSON (TEXT) | No | Provider / Enrichment | Regular closing days |
| menu | JSON (TEXT) | No | Provider / Enrichment | Verified menu information |
| price_min | INTEGER | No | Provider / Enrichment | Confirmed minimum price (KRW in the recommendation database) |
| price_max | INTEGER | No | Provider / Enrichment | Confirmed maximum price (KRW in the recommendation database) |
| currency | TEXT | Conditional | Provider / Enrichment | Currency code (legacy databases only) |
| reservation_available | TEXT | Yes | Provider / Enrichment | Reservation availability |
| parking_available | TEXT | Yes | Provider / Enrichment | Parking availability |
| english_menu | TEXT | Yes | Provider / Enrichment | English menu availability |
| english_speaking_staff | TEXT | Yes | Provider / Enrichment | English-speaking staff availability |
| english_tea_experience | TEXT | Yes | Provider / Enrichment | English-language tea experience availability |
| english_website | TEXT | Yes | Provider / Enrichment | English website availability |
| updated_at | TEXT | Yes | System | Last update timestamp |

### 5.2 Availability Status

| Value | Meaning |
|---|---|
| yes | Evidence confirms availability |
| no | Evidence confirms unavailability |
| unknown | Insufficient supporting evidence |

Default value: `unknown`

### 5.3 Constraints

- `tea_house_id`: Primary Key and Foreign Key
- Prices must be non-negative integers.
- When both minimum and maximum prices are available, the minimum price must not exceed the maximum price.
- Currency is required when price information exists in legacy databases.
- Currency codes in legacy databases follow ISO 4217 (e.g. KRW).
- Prices in the recommendation database are standardized to KRW without a separate currency column.
- JSON fields must contain valid JSON structures.

### 5.4 Missing Value Management

- Unavailable opening hours, menus, and prices: NULL.
- Unverified availability: unknown.
- Missing information must not be interpreted as no.
- Missing prices must not be represented as zero.

### 5.5 Enrichment Principles

- Add information with identifiable sources.
- Review LLM-extracted values together with their original evidence and entity matching results.
- Manage price information based on confirmed menu or service prices.
- Do not infer English-language support from the existence of an English establishment name.
- Conflicting information or insufficient evidence requires further review.

### 5.6 Recommendation Database Price Normalization Policy

As of 2027-01-02, all canonical prices in the recommendation database (`tea_express_recommendation_v1.db`) are standardized to Korean won (KRW). Accordingly, the separate `currency` column has been removed from the menu, venue details, and experience programme tables.

#### Price Storage Structure

| Table | Price fields | Data type | Unit |
|---|---|---|---|
| `tea_house_details` | `price_min`, `price_max` | INTEGER | KRW |
| `tea_menu_items` | `price` | INTEGER | KRW |
| `tea_experience_programs` | `price` | INTEGER | KRW |

#### Data Management Principles

- Unconfirmed prices remain NULL.
- Zero is stored only when explicit evidence confirms that an item or service is free.
- Foreign-currency prices are not arbitrarily converted or loaded as KRW prices.
- Currency information contained in raw observations and evidence JSON is preserved.
- Existing currency field states and associated evidence are retained for historical traceability. New standalone currency field states are not generated.
- Historical price observations are not promoted to canonical prices without verification.
- Admission fees, tea menu prices, and experience programme prices are managed as distinct pricing scopes.

#### Legacy Database Compatibility

- Currency fields and associated constraints in the legacy `schema.sql` and legacy databases remain unchanged.
- The KRW-only price schema is applied when generating new recommendation snapshots.
- Data quality profiling tools account for schema differences between legacy and recommendation databases.
- The legacy Tavily enrichment pipeline rejects recommendation snapshots.
- Recommendation-specific data enrichment is handled through `tavily_recommendation_pilot.py`.

## 6. Table: collection_logs

Stores establishment discovery and data collection history.

### 6.1 Field Definitions

| Field Name | Type | Required | Source | Description |
|---|---|---|---|---|
| collection_id | INTEGER | Yes | System | Collection log primary key |
| source_record_id | INTEGER | Yes | System | Source record foreign key |
| search_keyword | TEXT | Yes | System | Search keyword or screening criterion |
| search_region | TEXT | Yes | System | Target collection region |
| collected_at | TEXT | Yes | System | Collection timestamp |
| collection_method | TEXT | Yes | System | Data collection method |
| run_id | TEXT | Yes | System | Collection execution identifier |

### 6.2 Collection Methods

The current pipeline uses the following categories of data collection methods.

| Method | Description |
|---|---|
| Official API | Data retrieval through official REST APIs |
| Public Dataset Import | Importing public CSV or structured data files |
| Browser Automation | Browser-based data collection experiments |
| Web Search | Discovering additional information through web search |
| LLM-assisted Extraction | Structuring web information and extracting attributes |
| Manual | Manual collection and review |

The table represents conceptual collection methods. Actual permitted `collection_method` codes follow the SQL schema and database loading module definitions.

### 6.3 Constraints

- `collection_id`: Primary Key.
- `source_record_id`: Foreign Key.
- All collection metadata fields are required.
- Search keywords, regions, and execution identifiers must not be empty.

### 6.4 Management Principles

- Repeated collections are maintained as collection history.
- Repeated discovery must not automatically create duplicate canonical establishments.
- Failed collection attempts and empty search results are managed through separate execution logs.
- File-based imports should preserve traceability to the dataset and screening criteria.

## 7. Table: detail_evidence

Stores supporting evidence for basic establishment information and detailed attributes.

### 7.1 Field Definitions

| Field Name | Type | Required | Source | Description |
|---|---|---|---|---|
| evidence_id | INTEGER | Yes | System | Evidence record primary key |
| tea_house_id | INTEGER | Yes | System | Canonical establishment foreign key |
| source_record_id | INTEGER | No | System | Related source record foreign key |
| field_name | TEXT | Yes | System | Database attribute supported by the evidence |
| observed_value | TEXT | Yes | Provider / Enrichment | Value observed in the supporting evidence |
| source_type | TEXT | Yes | System | Evidence source type |
| source_url | TEXT | Conditional | Provider / Enrichment | Supporting evidence URL |
| quote | TEXT | No | Provider / Enrichment | Evidence excerpt permitted for storage |
| reference_note | TEXT | Conditional | System / Enrichment | Additional source details or traceable confirmation notes |
| checked_at | TEXT | Yes | System | Evidence verification timestamp |

### 7.2 Evidence Source Classification

| Source Type | Description |
|---|---|
| Public Dataset | Public institutions and open datasets |
| Tourism Dataset | Tourism datasets and tourism APIs |
| Official Website | Official establishment website |
| Official Social Media | Official establishment social media |
| Third-party Website | External information websites |
| Map Provider | Map service information permitted for use |
| Direct Confirmation | Directly confirmed information |

Actual permitted `source_type` codes follow the SQL schema and database loading module definitions.

### 7.3 Constraints

- `evidence_id`: Primary Key.
- `tea_house_id`: Foreign Key.
- `source_record_id`: Optional Foreign Key.
- `field_name` must reference a supported database attribute.
- `observed_value` must not be empty.
- Online evidence requires a source URL.
- Evidence without a URL, such as direct confirmation, requires traceable confirmation notes.

### 7.4 Missing Value Management

- No associated source record: NULL.
- No evidence excerpt permitted for storage: NULL.
- Information without traceable provenance must not be treated as verified evidence.

### 7.5 Evidence and LLM-extracted Information

Web pages discovered through Tavily are recorded as the original information sources.

Values extracted through Gemini should be linked to the corresponding information observed in the original evidence.

LLM-generated inferences must be distinguished from verified facts. The extraction model itself is not treated as an original source of factual information.

## 8. Common Data Quality Principles

- Do not fabricate or arbitrarily replace missing factual information.
- Do not convert unknown into no.
- Preserve provider-specific identifiers, ratings, and review counts.
- Maintain data provenance during normalization.
- Store only data permitted under applicable usage conditions.
- Avoid automatic merging when establishment identity is ambiguous.
- Review general cafés and potentially irrelevant establishments separately.
- Consider supporting evidence and freshness during enrichment.
- Distinguish collected information from LLM extraction results.
- Review supporting evidence when information conflicts across sources.

## 9. Future Extensions

The following tables are planned for future implementation:

- `evaluations`
- `evaluation_evidence`

AI agent evaluation results will be managed separately from factual establishment information.

Future extensions will support user requirements, criterion-level evaluation results, evidence verification status, and personalized recommendations.

## 10. Current Limitations

- Field availability and information accuracy vary across data providers.
- Detailed attributes and English-language support information are not available for every establishment.
- Enrichment may reveal conflicting or ambiguous information.
- Some English establishment names and detailed categories require further verification.
- Entity resolution criteria require further real-world validation.
- Data freshness management and periodic updates require continued improvement.
- Consistency between the SQL schema and data dictionary must be maintained as data sources and collection methods evolve.

## 11. Related Documentation

- [Data Pipeline README](../README.md)
- [Database Schema Design](./schema.md)
- [Data Management Policy](./data_policy.md)
- [SQL Schema](./schema.sql)
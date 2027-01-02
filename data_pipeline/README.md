# Tea-Express Data Pipeline

Korean documentation: [README.ko.md](README.ko.md)

A modular data collection and processing pipeline for Tea-Express, an AI-powered tea house recommendation system focused on Seoul, South Korea.

This pipeline is designed to collect, normalize, validate, deduplicate, integrate, and manage tea house information from multiple data sources. It will serve as the data foundation for the future Tea-Express V5 LangGraph-based agent architecture.

**Current milestone (2026-12-28):** Offline research database and read-only evidence lookup implemented following the public-data MVP. 219 candidates, 19 classified places, 26 detail rows, 264 integrated evidence rows and 296 web candidates. The latest run reported 127 completed tests; database integrity passed with zero foreign-key violations. Current operation, full verification and V5 integration remain separate tasks.

## 1. Project Objectives

- Collect tea house information using multiple data providers.
- Standardize heterogeneous API response structures.
- Validate data quality and handle missing values.
- Identify duplicate entities across different providers.
- Integrate complementary information into canonical tea house records.
- Preserve source provenance and collection history.
- Ensure database integrity through constraints and transactions.
- Build a reusable data foundation for AI agent-based recommendations.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.14.7 |
| Database | SQLite 3.50.4 |
| HTTP Requests | requests |
| HTML Parsing | BeautifulSoup4 |
| Browser Automation | Playwright |
| Environment Management | python-dotenv |
| Testing | pytest |
| Search and structured extraction | Tavily + Gemini (configured model: `gemini-3.6-flash`) |
| Data Providers | Kakao Local API, Google Places API (New), SBIZ, Seoul license, Visit Seoul public CSV, TourAPI, OpenStreetMap, Good Price public data, Tavily search |
| Development Environment | VS Code, PowerShell |
| Version Control | Git, GitHub |

Map collectors use official APIs. Public CSV import provides the persistent real-world data foundation. BeautifulSoup was tested on a tourism detail page; Playwright was explored, but general-purpose website crawling is not implemented.

## 3. System Architecture

The pipeline follows an ETL (Extract, Transform, Load) architecture with modular components.

```mermaid
flowchart TD
    A[Pipeline Orchestrator] --> B{Mode}
    B -->|demo| C[Synthetic data]
    B -->|live| D[Kakao / Google APIs]
    B -->|public_data| P[SBIZ CSV]
    C --> F[Normalization and validation]
    D --> G[In-memory normalization / validation / statistics]
    P --> F
    F --> Y[Deduplication and fusion]
    Y -->|demo| M[(Demo SQLite)]
    Y -->|public_data| Q[(SBIZ candidate DB)]
    Q --> R[Seoul license CSV matching]
    R --> I[(Integrated candidate DB)]
    I --> S[Manual screening and link review]
    S --> T[Reuse prior category evidence]
    T --> U[Visit Seoul CSV matching / enrichment / discovery]
    U --> W[(MVP baseline DB: 213)]
    W --> E1[TourAPI matching and enrichment]
    E1 --> E2[Public price and OSM enrichment]
    E2 --> T1[Tavily search and Gemini candidate extraction]
    T1 --> T2[Review and evidence-preserving loading]
    T2 --> N[(Offline DB: 219)]
    N --> V[Observations view and read-only lookup]
    V -. planned .-> Z[V5 Agent]
```

Live map data is not used in the persistent public-data branch. Public-data integration, screening and enrichment use separate loaders and reviewed CSVs.

### Pipeline Components

| Component | Responsibility |
|---|---|
| Collector | Retrieves data from external providers |
| Normalizer | Converts heterogeneous responses into a common structure |
| Validator | Checks required fields and data integrity |
| Deduplicator | Identifies records representing the same tea house |
| Data Fusion | Combines complementary source information |
| Database Manager | Manages database operations and transactions |
| Pipeline Orchestrator | Coordinates the complete execution workflow |

## 4. Project Structure

```text
data_pipeline/
├── collectors/
│   ├── __init__.py
│   ├── base_collector.py
│   ├── kakao_collector.py
│   └── google_collector.py
│
├── preprocessing/
│   ├── __init__.py
│   ├── normalizer.py
│   ├── validator.py
│   ├── deduplicator.py
│   └── data_fusion.py
│
├── database/
│   ├── __init__.py
│   ├── db_manager.py
│   ├── load_verified_db.py
│   ├── load_integrated_candidates.py
│   ├── merge_reviewed_candidates.py
│   ├── reuse_verified_reviews.py
│   ├── load_visitseoul_enrichment.py
│   ├── load_visitseoul_discovery.py
│   ├── tea_express.db
│   ├── tea_express_demo.db
│   ├── tea_express_candidates.db
│   ├── tea_express_verified.db
│   ├── tea_express_seoul_candidates.db
│   ├── tea_express_integrated_candidates.db
│   ├── tea_express_screened_candidates.db
│   ├── tea_express_enriched.db
│   ├── tea_express_visitseoul_enriched.db
│   ├── tea_express_visitseoul_completed.db
│   ├── migrate_tourapi_snapshot.py
│   ├── load_tourapi_enrichment.py
│   ├── load_tourapi_new_candidates.py
│   ├── load_tourapi_mixed_enrichment.py
│   ├── load_good_price_enrichment.py
│   ├── load_osm_enrichment.py
│   ├── tea_express_tourapi_enriched.db
│   ├── tea_express_tavily_staged.db
│   ├── tea_express_final.db
│   └── tea_express_offline_ready.db
│
├── schema/
│   ├── schema.sql
│   ├── schema.md
│   ├── schema.ko.md
│   ├── data_dictionary.md
│   ├── data_dictionary.ko.md
│   ├── data_policy.md
│   └── data_policy.ko.md
│
├── experiments/
│   ├── playwright_demo.py
│   ├── kakao_api_demo.py
│   ├── google_api_demo.py
│   ├── fusion_demo.py
│   ├── sbiz_csv_demo.py
│   ├── create_sbiz_review.py
│   ├── merge_sbiz_candidates.py
│   ├── license_csv_demo.py
│   ├── license_matching_demo.py
│   ├── visitseoul_batch_demo.py
│   ├── web_crawling_demo.py
│   ├── api_verification_demo.py
│   ├── collect_tourapi_enrichment.py
│   ├── collect_tourapi_extended_candidates.py
│   ├── collect_tourapi_extended_enrichment.py
│   └── collect_osm_enrichment.py
│
├── quality/
│   ├── build_tourapi_matching_review.py
│   ├── build_tourapi_enrichment_stage.py
│   ├── evaluate_tourapi_enrichment.py
│   ├── tavily_enrichment.py
│   └── offline_lookup.py
│
├── tests/
│   ├── __init__.py
│   ├── test_database.py
│   ├── test_kakao_collector.py
│   ├── test_google_collector.py
│   ├── test_normalizer.py
│   ├── test_validator.py
│   ├── test_deduplicator.py
│   ├── test_data_fusion.py
│   ├── test_database_loading.py
│   └── test_pipeline.py
│
├── data/
│   ├── raw/
│   └── processed/
│
├── logs/
├── __init__.py
├── run_pipeline.py
├── README.md
└── README.ko.md
```

Database files are generated locally during initialization and execution.

## 5. Database Design

The database uses a relational SQLite schema that separates canonical tea house information, provider-specific records, detailed attributes, collection history, and supporting evidence.

### 5.1 Database Tables

| Table | Description |
|---|---|
| `tea_houses` | Canonical tea house records |
| `place_sources` | Provider-specific records and source identifiers |
| `tea_house_details` | Detailed tea house attributes |
| `collection_logs` | Data collection history |
| `detail_evidence` | Supporting evidence for individual attributes |

### 5.2 Entity Relationship Diagram

```mermaid
erDiagram
    TEA_HOUSES ||--o{ PLACE_SOURCES : has
    TEA_HOUSES ||--o| TEA_HOUSE_DETAILS : contains
    PLACE_SOURCES ||--o{ COLLECTION_LOGS : generates
    TEA_HOUSES ||--o{ DETAIL_EVIDENCE : supported_by
    PLACE_SOURCES o|--o{ DETAIL_EVIDENCE : provides
```

### 5.3 Data Attributes

The schema supports the following categories of information:

| Category | Attributes |
|---|---|
| Basic Information | Korean name, English name, address, coordinates, phone, category |
| Business Information | Business status, opening hours, closed days |
| Menu and Pricing | Menu, minimum price, maximum price (KRW in the recommendation database) |
| Convenience | Reservation, parking |
| International Accessibility | English menu, English-speaking staff, English tea experiences, English website |
| Provider Information | Provider ID, rating, review count, source URL |
| Data Management | Collection timestamps, run ID, source provenance, supporting evidence |

Not all attributes are currently collected. Unavailable information is represented using `NULL` or `unknown`, depending on the field definition.

### 5.4 Database Integrity

The schema implements:

- Primary keys and foreign keys.
- UNIQUE constraints for provider-specific identifiers.
- NOT NULL constraints for required attributes.
- CHECK constraints for valid values.
- SQLite STRICT tables.
- Coordinate range and coordinate pair validation.
- JSON validation for structured attributes.
- Indexes for frequently accessed fields.

### 5.5 Schema Documentation

- [Database Schema](schema/schema.md)
- [Data Dictionary](schema/data_dictionary.md)
- [Data Management Policy](schema/data_policy.md)
- [SQL Schema](schema/schema.sql)

### 5.6 Public-data schema extension

The schema was extended for public-data providers (`sbiz_public_data`, `seoul_license`, `visitseoul`) and `csv_import`. Administrative-status, category and field evidence are kept in `detail_evidence`. `CREATE TABLE IF NOT EXISTS` does not migrate constraints in an existing DB; loaders create new snapshots. The separate schema, dictionary and policy documents still need synchronization with the runtime schema and loaders.

### 5.7 Enrichment and offline retrieval schema extension

A separate snapshot migration extended the provider/source constraints in `place_sources` and `detail_evidence` to allow `tourapi`. The later enrichment workflow separates candidates from integrated evidence and exposes a read-only union.

| New object | Role |
|---|---|
| `enrichment_candidates` | Structured web candidates, URL, timestamp and review status |
| `offline_field_observations` | View of integrated evidence and candidate observations |
| Item-level price information | Distinguishes observed menu-item prices from store-wide price ranges |

The view distinguishes `integrated_evidence`, `unreviewed_candidate` and `already_in_evidence`. Exact matching uses store, field, value and URL; it is not semantic deduplication or an independent-source count.

## 6. Data Collection

### 6.1 Collection Strategy

- **SBIZ commercial CSV:** candidate discovery by name, industry and district; addresses and coordinates.
- **Seoul food-service license CSV:** independent registration data, phone and administrative-status evidence.
- **Visit Seoul food and attractions CSVs:** enrichment and new candidate discovery.
- **Kakao / Google official APIs:** in-memory collection and verification only; no persistent storage or fusion of real map responses.
- **Tourism / brand websites:** source-based manual classification and limited HTML extraction experiments.

Public CSV processing is separated from real map API processing.

Subsequent enrichment also uses TourAPI, OSM, Good Price public data and Tavily + Gemini. Visit Seoul API activation is deferred; the public CSVs and public pages are separate inputs.

### 6.2 Common Collector Interface

Both collectors implement a shared abstract interface defined in `base_collector.py`.

```python
class BaseCollector(ABC):

    @property
    @abstractmethod
    def provider(self) -> str:
        ...

    @abstractmethod
    def collect(self, query: str) -> list:
        ...
```

This design allows the pipeline orchestrator to interact with different providers through a consistent interface.

### 6.3 Kakao Local API

Endpoint:

```text
GET https://dapi.kakao.com/v2/local/search/keyword.json
```

Collected attributes include:

- Provider-specific place ID
- Place name
- Road or land-lot address
- Latitude and longitude
- Phone number
- Category
- Place URL

An individual API collection experiment using the query `서울 종로구 찻집` returned:

| Metric | Observed Result |
|---|---:|
| Total matching results reported by API | 105 |
| Accessible results | 45 |
| Collected records | 45 |
| API requests | 3 |

The returned records are search candidates and are not necessarily verified tea houses.

### 6.4 Google Places API (New)

Endpoint:

```text
POST https://places.googleapis.com/v1/places:searchText
```

The collector uses the following field mask:

```text
places.id
places.displayName
places.formattedAddress
places.location
places.primaryType
places.businessStatus
places.googleMapsUri
nextPageToken
```

The field mask limits the requested information and avoids unnecessary higher-cost fields.

Ratings, reviews, phone numbers, opening hours, and website URLs are not requested in the current Google collector.

Both individual API tests and the integrated Live Mode execution succeeded (see Section 11).

### 6.5 Collection Configuration

| Parameter | Kakao | Google |
|---|---:|---:|
| Page Size | 15 | 20 |
| Maximum Pages | 3 | 3 |
| Maximum Records per Query | 45 | 60 |
| Request Timeout | 10 seconds | 10 seconds |
| Maximum Retries | 2 | 2 |
| Maximum Requests per Query | 9 | 9 |
| Request Interval | 0.5 seconds | 2.1 seconds |

The request budget includes retry attempts.

### 6.6 Reliability and Harness Engineering

The collectors implement:

- Pagination and termination conditions.
- Request budgets.
- Request timeouts.
- Bounded retries.
- Exponential backoff.
- Retry handling for temporary server errors.
- Immediate failure handling for non-retryable HTTP errors.
- API response structure validation.
- Repeated pagination token detection in the Google collector.

These mechanisms reduce uncontrolled API calls and improve execution reliability.

### 6.7 Public CSV collection

| Source | Extraction / role |
|---|---|
| [SBIZ Commercial District Information](https://www.data.go.kr/data/15083033/fileData.do) | Seoul September 2026 snapshot (2026-09-30; portal modification 2026-10-30), UTF-8 CSV |
| [Seoul food-service license information](https://data.seoul.go.kr/dataList/OA-23059/S/1/datasetView.do) | Tea-related administrative registration, status and address |
| [Visit Seoul food](https://data.seoul.go.kr/dataList/OA-21054/S/1/datasetView.do) | Name, address, phone, website, hours, representative menu |
| [Visit Seoul attractions](https://data.seoul.go.kr/dataList/OA-21050/S/1/datasetView.do) | Hours, closed days, tags and other information |

SBIZ discovery expanded from 28 candidates in 16 legal-dong areas to sequential processing of all 25 Seoul districts. Name keywords, industry filters and a source-ID exclusion list are combined. Excluding particular business IDs, rather than all businesses sharing a name, reduces false exclusions. Industry codes alone do not establish tea-house eligibility.

Visit Seoul files were decoded using CP949; only Korean (`ko`) rows were used. Factual fields retain provenance, and masked phone values (`***`) are treated as missing. Public CSV and website terms are separate; check each release's applicable terms. CSV import requires no map API key or request.

### 6.8 Website extraction proof of concept

A requests/BeautifulSoup proof of concept extracted heading and definition-list (`dt/dd`) fields from Visit Seoul pages. A batch dry run for Jidaebang, Cha-teul and the Beautiful Tea Museum passed 3/3 name/address identity checks with 4 HTTP requests including robots and zero DB writes. No extracted web data or raw HTML was persisted; actual enrichment used public CSVs. Robots permission is not a storage or redistribution license. General-purpose crawling is not implemented.

### 6.9 Subsequent enrichment sources

TourAPI classification codes and regional search identify Seoul café/tea records. `detailCommon2`, `detailIntro2` and `detailInfo2` retrieve detailed fields. OSM and Good Price public data provide additional candidates. Tavily searches for missing attributes, with Gemini extracting structured candidate facts and source URLs. Full reviews and images are not copied into public deliverables, and access does not imply redistribution permission.

## 7. Data Preprocessing

### 7.1 Normalization

The normalization module converts provider-specific responses into a common data structure.

| Normalized Field | Kakao Field | Google Field |
|---|---|---|
| `source_place_id` | `id` | `id` |
| `source_name` | `place_name` | `displayName.text` |
| `source_address` | `road_address_name` or `address_name` | `formattedAddress` |
| `source_latitude` | `y` | `location.latitude` |
| `source_longitude` | `x` | `location.longitude` |
| `source_phone` | `phone` | Not requested |
| `source_category` | `category_name` | `primaryType` |
| `source_business_status` | unknown | `businessStatus` |
| `source_url` | `place_url` | `googleMapsUri` |

Additional normalization operations include:

- Whitespace removal.
- Empty-string conversion to `None`.
- Numeric type conversion.
- Coordinate range validation.
- Business status standardization.
- UTC collection timestamp assignment.

For `sbiz_public_data`, `normalize_sbiz` maps 상가업소번호 to the stable source ID, 상호명 to the name, 도로명주소 and 지번주소 to separate address fields, 시군구명 to district and 위도/경도 to latitude/longitude. The source category comes from 상권업종소분류명. Business status remains `unknown`; absent phone, ratings and website are `None`. The UTC `collected_at` is the import/processing time, not the snapshot date or a verified observation of current operation.

Seoul license status `영업/정상` is retained as administrative evidence, while canonical business status remains `unknown`. License coordinates are not imported without a verified coordinate transformation. Visit Seoul food/attraction observations sharing the same content ID are consolidated at source-ID level.

### 7.2 Validation

The validator checks:

- Supported provider.
- Required source identifier.
- Required place name.
- Availability of address or valid coordinates.
- Coordinate consistency.
- Supported business status.
- Valid UTC timestamp.

Valid and invalid records are separated before subsequent processing.

Validation currently checks structural integrity rather than whether a candidate is genuinely a tea house.

### 7.3 Entity Resolution and Deduplication

The deduplication module uses weighted similarity to determine whether records represent the same physical tea house.

| Feature | Weight |
|---|---:|
| Place name | 0.35 |
| Address | 0.30 |
| Phone number | 0.20 |
| Geographic coordinates | 0.15 |
| **Total** | **1.00** |

Text similarity is calculated using normalized text and Python's `SequenceMatcher`.

Geographic distance is calculated using the Haversine formula. Coordinate similarity decreases linearly with distance and reaches zero at 100 meters.

The weighted similarity score is calculated using available features:

```text
Coverage = sum of available feature weights

Similarity Score =
    sum(weight × feature similarity) / Coverage
```

A candidate pair is classified as a match only when:

- Similarity score is at least 0.90.
- Evidence coverage is at least 0.70.
- Name similarity is at least 0.80.
- Additional matching evidence is available.
- No phone number or geographic coordinate conflict is detected.

Missing information is not automatically treated as a mismatch.

These thresholds are initial heuristic parameters and have not yet been calibrated against labeled real-world data.

Public-data name/road-address comparison proposes links for review; shared buildings or names alone are not sufficient for automatic fusion. Separate review CSVs authorize links. Different premises, floors, aliases and possible relocations require attention; original source IDs are preserved.

### 7.4 Data Fusion

The data fusion module groups matched records and creates canonical tea house records.

Current fusion rules include:

- Remove duplicate provider-specific identifiers.
- Preserve distinct records from the same provider when their identifiers differ.
- Merge cross-provider records only when matching conditions are satisfied.
- Avoid automatic merging when multiple candidate groups match.
- Prefer Kakao names and addresses when available.
- Preserve latitude and longitude as a coordinate pair from the same source.
- Select available phone information.
- Use a known business status when consistent.
- Assign `unknown` when known business statuses conflict.
- Preserve all associated source records.

Kakao preference is an initial design decision for Korean local information, not an empirically validated accuracy ranking.

In the public-data branch, explicit road/land-lot address and district fields are preserved through fusion and loading. Distinct IDs from the single SBIZ provider are not automatically merged. Real map data is not fused into public records.

## 8. Database Loading

The database manager converts fused records into relational SQLite records.

Subsequent public-data loaders produce staged DB snapshots. Detail JSON preserves observed text and source IDs; menus are arrays. Unverified opening-hour rules are not inferred. Website language is distinct from English menu and staff availability.

### 8.1 Implemented Operations

- Canonical tea house insertion.
- Existing canonical record updates.
- Source-level UPSERT.
- Provider identifier-based record lookup.
- Source provenance preservation.
- Collection history tracking.
- Existing identity conflict detection.
- Transaction management.
- Automatic rollback upon failure.

### 8.2 Duplicate Prevention

The following composite identifier uniquely identifies provider-specific records:

```text
(provider, source_place_id)
```

When an existing source identifier is encountered, the pipeline reuses the associated canonical tea house rather than creating another record.

Collection logs are appended for each execution.

### 8.3 Transaction Management

Database loading operations are executed within a transaction.

```mermaid
flowchart TD
    A[Begin Transaction] --> B[Insert or Update Tea House]
    B --> C[Upsert Source Records]
    C --> D[Insert Collection Logs]
    D --> E{Successful?}
    E -->|Yes| F[Commit]
    E -->|No| G[Rollback]
```

If an operation fails, the transaction is rolled back to prevent partial database updates.

The current loading implementation uses `tea_houses`, `place_sources`, and `collection_logs`.

The initial verified DB loader stores category evidence in `detail_evidence`. Subsequent Visit Seoul loaders also populate `tea_house_details` and field-level evidence.

## 9. Installation and Configuration

### 9.1 Create a Virtual Environment

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 9.2 Install Dependencies

```powershell
python -m pip install requests beautifulsoup4 playwright python-dotenv pytest
```

For browser automation experiments:

```powershell
python -m playwright install chromium
```

### 9.3 Configure Environment Variables

Create a `.env` file in the repository root.

```env
KAKAO_REST_API_KEY=your_kakao_rest_api_key
GOOGLE_MAPS_API_KEY=your_google_maps_api_key
```

The Kakao Maps API and Google Places API (New) must be enabled in their respective developer consoles.

API keys must not be committed to GitHub.

### 9.4 Initialize the Database

```powershell
python -m data_pipeline.database.db_manager
```

## 10. Running the Pipeline

### 10.1 Demo Mode

```powershell
python -m data_pipeline.run_pipeline --mode demo
```

Demo Mode executes the complete pipeline using synthetic records:

1. Synthetic data extraction.
2. Normalization.
3. Validation.
4. Entity resolution and deduplication.
5. Data fusion.
6. SQLite loading.
7. Execution summary.

The demo database is stored separately:

```text
data_pipeline/database/tea_express_demo.db
```

### 10.2 Live Mode

```powershell
python -m data_pipeline.run_pipeline --mode live --region "서울 종로구" --keyword "찻집"
```

Live Mode collects actual API responses and performs provider-level normalization and validation.

Cross-provider data fusion and persistent storage are disabled in Live Mode pending clarification of applicable data usage permissions.

| Feature | Demo Mode | Live Mode |
|---|---|---|
| Synthetic Data | Enabled | Disabled |
| Actual API Calls | Disabled | Enabled |
| Normalization | Enabled | Enabled |
| Validation | Enabled | Enabled |
| Deduplication | Enabled | Disabled |
| Data Fusion | Enabled | Disabled |
| Database Loading | Enabled | Disabled |
| Execution Statistics | Enabled | Enabled |

**Current status:** Demo and Live Mode verified.

### 10.3 Public Data Mode and reviewed DB

Run from the repository root. Download the source CSVs into local `data_pipeline/data/raw/`; keep review files under `data_pipeline/data/processed/`.

```powershell
python -m data_pipeline.experiments.sbiz_csv_demo --district "종로구"
python -m data_pipeline.experiments.sbiz_csv_demo --district "성북구"
python -m data_pipeline.experiments.merge_sbiz_candidates
python -m data_pipeline.run_pipeline --mode public_data --region "서울특별시" --keyword "찻집" --csv-path "data_pipeline/data/processed/sbiz_tea_candidates_seoul.csv" --db-path "data_pipeline/database/tea_express_seoul_candidates.db"
```

Generate and review files for all 25 districts before merging. Maintain source IDs in `sbiz_exclusions.csv`. The region/keyword flags are run metadata for the prefiltered CSV, not dynamic search. An UPSERT does not remove obsolete candidates; load a newly screened snapshot into a fresh candidate DB.

The following staged commands were executed with the prerequisite local CSVs, reviewed decisions and earlier DBs prepared:

```powershell
python -m data_pipeline.database.load_integrated_candidates --approve-proposed-links
python -m data_pipeline.database.merge_reviewed_candidates --apply-reviewed-links
python -m data_pipeline.database.reuse_verified_reviews
python -m data_pipeline.database.load_visitseoul_enrichment
python -m data_pipeline.database.load_visitseoul_discovery
```

The initial verified DB was produced using `create_sbiz_review` and `load_verified_db`. License matching, Visit Seoul profiling/matching/discovery used experiment modules and ad hoc PowerShell/Python reviews. The MVP baseline snapshot is `data_pipeline/database/tea_express_visitseoul_completed.db`; it serves as an input to subsequent enrichment.

**Reproducibility:** Raw CSVs, manual decisions and database snapshots are excluded from Git. The present code requires these local inputs and review artifacts; a clean clone is not yet a fully automated rebuild. Reproducible preparation of permitted inputs and reviewed decisions remains future work. Approval flags should only be used after review.

Optional independent experiments (no map/web persistence):

```powershell
python -m data_pipeline.experiments.web_crawling_demo
python -m data_pipeline.experiments.api_verification_demo
python -m data_pipeline.experiments.visitseoul_batch_demo
```

### 10.4 Subsequent enrichment and offline retrieval

The following are selected executed stages with prerequisite local inputs and reviewed decisions prepared, not a fully automated reconstruction from a clean clone. Collection commands make external calls and need not be rerun when using the existing snapshot.

```powershell
python -m data_pipeline.database.migrate_tourapi_snapshot
python -m data_pipeline.quality.build_tourapi_enrichment_stage
python -m data_pipeline.database.load_tourapi_enrichment
python -m data_pipeline.database.load_tourapi_new_candidates
python -m data_pipeline.database.load_tourapi_mixed_enrichment
python -m data_pipeline.database.load_good_price_enrichment
python -m data_pipeline.database.load_osm_enrichment
```

Private configuration variables include `TOUR_API_KEY` for TourAPI and `TAVILY_API_KEY` / `GOOGLE_API_KEY` for search and extraction. Local review CSVs and completed-store ID lists were used to avoid repeat searches. The final offline snapshot was built after review/loading and addition of the observations view.

#### Offline lookup (no API calls)

Requires the locally generated offline snapshot above. Creating a fresh demo DB is not a substitute for that snapshot.

```powershell
python -m data_pipeline.quality.offline_lookup 74 opening_hours
python -m data_pipeline.quality.offline_lookup 240 opening_hours
python -m data_pipeline.quality.offline_lookup 62 closed_days
python -m data_pipeline.quality.offline_lookup 91 opening_hours
python -m data_pipeline.quality.offline_lookup 138 opening_hours
```

Python interface:

```python
from data_pipeline.quality.offline_lookup import get_store_evidence

result = get_store_evidence(74, "opening_hours")
```

The function returns the store, canonical details, observations, source metadata and an observation count. It opens SQLite read-only and returns `no_evidence` for absent observations and `store_not_found` for an invalid ID. Review status and source scope must be interpreted before using observations in a recommendation.

## 11. Experimental Results

### 11.1 End-to-End Demo Execution

The same synthetic dataset was processed in two consecutive executions.

| Metric | First Run | Second Run |
|---|---:|---:|
| Raw Records | 3 | 3 |
| Normalized Records | 3 | 3 |
| Valid Records | 3 | 3 |
| Invalid Records | 0 | 0 |
| Validation Pass Rate | 100% | 100% |
| Records Before Fusion | 3 | 3 |
| Records After Fusion | 2 | 2 |
| Processed Canonical Records | 2 | 2 |
| Execution Time | 0.020 s | 0.023 s |
| Execution Status | Completed | Completed |

The experiment demonstrates successful integration of the complete synthetic ETL workflow.

Execution times exclude actual API request latency and should not be interpreted as large-scale processing performance.

### 11.2 Cross-Provider Data Fusion

| Attribute | Synthetic Kakao Record | Synthetic Google Record | Fused Record |
|---|---|---|---|
| Name | 가상찻집 | 가상 찻집 | 가상찻집 |
| Phone | 02-0000-0000 | NULL | 02-0000-0000 |
| Business Status | unknown | operational | operational |

Complementary information was successfully combined into a canonical record while preserving the original source relationships.

### 11.3 Repeated Execution Verification

| Database Table | First Run | Second Run |
|---|---:|---:|
| `tea_houses` | 2 | 2 |
| `place_sources` | 3 | 3 |
| `collection_logs` | 3 | 6 |
| `tea_house_details` | 0 | 0 |
| `detail_evidence` | 0 | 0 |

Repeated execution did not increase the number of canonical tea houses or provider-specific records.

Collection logs increased as intended.

This verifies logical idempotency with respect to canonical and source record counts for the tested dataset, rather than complete database-level idempotency.

### 11.4 Integrated Live API test

Query: `서울 종로구 찻집`

| Metric | Kakao | Google | Total |
|---|---:|---:|---:|
| Raw records | 45 | 60 | 105 |
| Normalized | 45 | 60 | 105 |
| Structurally valid | 45 | 60 | 105 |
| Invalid | 0 | 0 | 0 |
| API requests | 3 | 3 | 6 |

Execution time: **9.411 s**; status: completed. Both collectors stayed within their individual 9-request budgets. The SHA-256 hashes of the existing main and demo database files were identical before and after the run. No SQLite sidecar files were present at the post-run directory check. This verifies unchanged files at the measured checkpoints, not a continuous write trace. The 105 search hits are neither unique tea houses nor semantic validations.

### 11.5 Public data pipeline

| Metric | First run | Second run (after address mapping fix) |
|---|---:|---:|
| CSV candidates | 28 | 28 |
| Normalized / valid | 28 | 28 |
| Invalid | 0 | 0 |
| After fusion | 28 | 28 |
| Canonical rows | 28 | 28 |
| Source rows | 28 | 28 |
| Collection logs | 28 | 56 |
| Time | 0.107 s | 0.008 s |

The first run exposed missing canonical addresses and district despite valid coordinates. The SBIZ normalizer, fusion and loading flow were checked and the field mapping repaired. After re-running, none of the 28 rows lacked road address, land-lot address or district. SQLite integrity check returned `ok`; foreign-key check found no violations. Timings cover the prefiltered import only, not download or candidate extraction. Repeated source IDs do not duplicate entities; collection history intentionally grows.

### 11.6 Map verification experiment

For one public-data reference (Jidaebang), each provider returned one valid result with one request.

| Metric | Kakao | Google |
|---|---:|---:|
| Match count | 0 | 1 |
| Weighted similarity | 0.7734 | 0.9930 |
| Evidence coverage | 0.80 | 0.80 |

A geographically close Kakao result was rejected because name similarity was 0.60, below the 0.80 minimum; the aggregate score was also below 0.90. No strong conflicts were reported. This illustrates a possible missed match caused by name variation, not a measured error rate or confirmed identity. A future alias/manual-review path is preferable to indiscriminately lowering thresholds. No real API response or provider-specific IDs were persisted.

### 11.7 Reviewed real-world database

Manual review identified 7 confirmed candidates, 3 provisional candidates and 18 pending candidates. Confirmation refers to tea-house eligibility from reviewed sources, not live business status or independent verification of every field.

| Table | Rows |
|---|---:|
| tea_houses | 7 |
| place_sources | 7 |
| collection_logs | 7 |
| tea_house_details | 0 |
| detail_evidence | 7 |

Categories: 4 traditional tea houses, 2 tea houses, 1 tea experience venue. SQLite integrity check returned `ok`; foreign-key violations: 0. All 7 retained source evidence. Business status and other unconfirmed attributes remain unknown or NULL. This was the initial checkpoint; its seven classifications were later reused in the integrated snapshot (Section 11.8).

### 11.8 Seoul-wide public-data integration

| Stage | Result |
|---|---:|
| Merged SBIZ district files | 25 districts, 132 unique source IDs |
| SBIZ after exclusions and corrections | 106, represented in 23 districts |
| License normalization | 143/143 valid, 143 unique IDs |
| Initial integration | 249 source records, 10 approved links, 239 canonical candidates |
| Additional screening and consolidation | 19 exclusions, 9 fewer canonical rows across 8 reviewed groups |
| Screened snapshot | 211 candidates, 230 sources/logs, 124 evidence rows |
| Reused prior reviews | 7 categories, 204 unclassified, 131 evidence rows |

The 106 SBIZ rows had no missing address/district but were not 106 semantically confirmed tea houses. A repeated temporary license-only DB test retained 143 canonical/source rows; history grew from 143 to 286. All 143 administrative statuses were normal/active, but canonical current operating status remained unknown. Reported integrity checks were ok and FK violations were zero.

### 11.9 Visit Seoul public CSV analysis and enrichment

| Dataset | All rows | Korean rows |
|---|---:|---:|
| Food | 7,204 | 1,513 |
| Attractions | 2,623 | 532 |
| Total | 9,827 | 2,045 |

Matching against 211 candidates yielded 65 proposed pairs covering 35 candidates: 6 strong pairs, 58 address-review pairs and 1 name-review pair. Businesses merely sharing an address were not automatically linked. Repeated content IDs across the two CSVs (e.g. Jidaebang) are not duplicated at source level.

Eight approved CSV observations (7 unique source IDs) enriched 6 places. The snapshot retained 211 candidates and contained 237 sources/logs, 6 detail rows and 150 evidence rows (+19); no existing-value conflicts were reported. No new semantic categories were applied in this stage.

### 11.10 Discovery and initial MVP baseline snapshot

Of 6 additional candidates, 2 were excluded and 1 (신옛찻집 / 그옛찻집) held for review. 반짝반짝빛나는 was linked to the existing 다인茶人 record using concordant address and phone evidence. 편강 율 플래그십&티하우스 and 을지다방 were added as two new canonical candidates. Five additional semantic classifications were applied.

| Table / metric | Final result |
|---|---:|
| tea_houses | 213 |
| place_sources | 240 |
| collection_logs | 240 |
| tea_house_details | 9 |
| detail_evidence | 165 |
| Source-reviewed classifications | 12 |
| Unclassified | 201 |
| SQLite integrity / FK violations | ok / 0 |
| Map API requests during enrichment/discovery | 0 |

| Classified place | Category | Detail row |
|---|---|---|
| 동양찻집 수락산점 | traditional_tea_house | Yes |
| 다인茶人 | traditional_tea_house | Yes |
| 아름다운차박물관 | tea_experience_venue | Yes |
| 옛찻집 | traditional_tea_house | – |
| 오설록티하우스북촌점 | tea_house | Yes |
| 오설록현대미술관점 | tea_house | – |
| 월하보이 | tea_experience_venue | – |
| 전통다원 | traditional_tea_house | Yes |
| 지대방 | traditional_tea_house | Yes |
| 차마시는뜰 | traditional_tea_house | Yes |
| 편강 율 플래그십&티하우스 | tea_experience_venue | Yes |
| 을지다방 | tea_house | Yes |

Nine of twelve (75%) have a detail row; this does not imply all detail fields are populated. Classification denotes source-reviewed eligibility, not independently verified current operation, freshness of menus/hours or complete attributes. The 213 candidates are not all confirmed recommendations.

### 11.11 TourAPI and other public-source enrichment

- Initial Seoul food smoke test: HTTP 200, result code 0000, five retrieved records out of 1,826 available.
- Café/tea category collection: 302 records — 287 cafés, 13 tea houses, 2 other beverage shops.
- Batch 01: 15 targets, 45 detail API calls, 30 successful non-empty endpoint results and 15 empty results. Opening hours, representative menus and descriptions were available for all 15 targets.
- Six exact-name/same-building matches were enriched. Four new tea-focused stores were added after candidate review.
- Extended discovery: 7,577 tourism records across content types 12, 14, 38 and 39; 77 requests.
- Batch 02: eight targets, 22 reported requests; five reviewed additions/enrichments (including two new stores) and three exclusions. Retail evidence for existing multi-purpose venues was kept distinct from café evidence.
- Canonical store count increased from 213 to 219 through six reviewed additions. Other ambiguous building/name matches were not automatically merged.

**Additional experiments:** OSM retrieval reported 49,894 records and 11 potential matches. Reviewed enrichment loaded hours and phone for 나무새찻집 and phone evidence for 카페진정성. Good Price data matched 찻집순수 and provided a single Americano price of KRW 2,000. These are source observations, not live merchant checks.

### 11.12 Tavily / Gemini enrichment

The extraction workflow identifies missing fields, searches by store identity, extracts structured claims with source URLs, stages candidates, then applies selected reviewed rows to a new snapshot.

| Batch | Search targets | Candidate observations |
|---|---:|---:|
| 01 | 10 | 23 |
| 02 | 50 | 85 |
| 03 | 50 | 89 |
| 04 | 50 | 54 |
| 05 | 50 | 35 |
| 06 | 8 | 10 |
| **Total** | **218** | **296** |

218 of 219 stores (99.5%) completed the search attempt; 82 stores had candidate observations. The remaining store, ID 138, lacked a road address in the search workflow. A completed search is not a successful enrichment or a verification of the business.

The six batches reported one Tavily and one Gemini attempt per target (218 attempts each). This is an attempt count, not a token or billing metric. Earlier experiments are excluded. Search evidence included official sites, tourism pages, blogs and reviews; source type or domain alone does not establish accuracy.

A final official-source review selected 14 observations; the apply run reported 10 filled operations, one appended observation and three evidence-only operations. Evidence rows increased from 253 to 264; the original staging snapshot was preserved.

### 11.13 Final offline snapshot and quality

Local snapshot: `data_pipeline/database/tea_express_offline_ready.db`.

| Object | Count |
|---|---:|
| `tea_houses` | 219 |
| `place_sources` | 256 |
| `collection_logs` | 300 |
| `tea_house_details` | 26 |
| `detail_evidence` | 264 |
| `enrichment_candidates` | 296 |
| `offline_field_observations` | 560 |

The view contains 264 integrated evidence rows, 287 unreviewed candidate rows and 9 candidates with an exact store/field/value/URL match already in evidence. The 560 rows are not independent verified facts. Only 19 of 219 stores have a non-unknown canonical tea category.

#### Field coverage (denominator: 219 stores)

| Field | Canonical | Evidence coverage |
|---|---:|---:|
| Phone | 48 (21.9%) | 46 (21.0%) |
| Website | 8 (3.7%) | 10 (4.6%) |
| Category | 19 (8.7%) | 19 (8.7%) |
| Business status | 0 (0.0%) | 0 (0.0%) |
| Opening hours | 24 (11.0%) | 77 (35.2%) |
| Closed days | 14 (6.4%) | 38 (17.4%) |
| Menu | 16 (7.3%) | 57 (26.0%) |
| Minimum price | 0 | 0 |
| Maximum price | 0 | 0 |
| Reservation | 1 (0.5%) | 20 (9.1%) |
| Parking | 5 (2.3%) | 31 (14.2%) |
| English menu | 0 | 1 (0.5%) |
| English-speaking staff | 0 | 1 (0.5%) |
| English tea experience | 0 | 1 (0.5%) |
| English website | 3 (1.4%) | 3 (1.4%) |

Canonical coverage counts populated representative fields. Evidence coverage counts distinct stores with observations in the union view, including unreviewed candidates and excluding candidate rows already matched exactly to evidence. It is not the accuracy rate or the union of canonical and evidence coverage; phone counts can therefore be lower than canonical coverage. Four `price_range` candidates exist but are not counted as separate `price_min`/`price_max` evidence; the single good-price menu item is also separate. License status evidence exists for 123 stores; it is distinct from canonical operating status.

### 11.14 Conflict preservation and lookup tests

Example from the frozen database (not live opening information):

| Store | Observations | Expected agent behavior (planned) |
|---|---|---|
| 전통다원 (74) | Visit Seoul 11:00–21:20; TourAPI 10:30–21:20 | Warn that 10:45 opening is uncertain |
| 편강 율 (240) | 10:00–18:00 vs 11:00–19:00; separate retail observation | Preserve venue scope and acknowledge disagreement |
| 월하보이 (62) | Different closing-day claims, only unreviewed web candidates | Report uncertainty rather than choose a schedule |
| 오설록 현대미술관점 (91) | Official website observations and blog candidates | Prefer appropriate reviewed evidence; distinguish format duplicates |
| 가화당 (138) | No opening-hour evidence | Abstain and explain missing information |

The lookup tool retrieves evidence; it does not yet implement semantic schedule normalization, automatic conflict resolution or trustworthy open-now calculations.

## 12. Automated Testing

The project uses pytest for unit and integration testing.

| Test Module | Number of Tests |
|---|---:|
| Database Schema | 20 |
| Kakao Collector | 15 |
| Google Collector | 18 |
| Normalizer | 14 |
| Validator | 12 |
| Deduplicator | 14 |
| Data Fusion | 15 |
| Database Loading | 8 |
| Pipeline Integration | 5 |
| **Historical MVP total** | **121** |

### Test Coverage

- Database constraints and referential integrity.
- API pagination and request budgets.
- Retry and timeout handling.
- Invalid API response handling.
- Missing-value normalization.
- Coordinate and timestamp validation.
- Entity matching and conflict detection.
- Cross-provider data fusion.
- Database insertion and updates.
- Duplicate prevention.
- Transaction rollback.
- End-to-end synthetic pipeline execution.
- Repeated execution verification.
- Invalid execution mode handling.

Temporary databases are created using pytest's `tmp_path` fixture to isolate database tests.

External API requests are mocked in collector unit tests.

### Run All Tests

```powershell
python -m pytest data_pipeline/tests -v
```

### Run Pipeline Integration Tests

```powershell
python -m pytest data_pipeline/tests/test_pipeline.py -v
```

**Automated test result: 121 passed in 1.76s.** Recorded after Visit Seoul enrichment; the user also reported all tests passed after discovery. Passing the existing 121 tests does not establish dedicated automated coverage of every new CSV loader. License repeat loading, detail inspection and final database integrity were checked separately. The pytest-asyncio fixture-scope warning was non-fatal.

**Subsequent tests (2026-12-28):** the latest run was reported as 127 completed tests. The full pytest summary was not supplied, so do not claim all 127 passed or a pass rate without the log. The 121 passes above are historical. The five offline lookup cases (74, 240, 62, 91, 138) were manually exercised. Final SQLite integrity was `ok` and foreign-key violations were zero. LLM extraction accuracy and automatic semantic conflict resolution remain future validation tasks.

## 13. Data Governance and Security

The pipeline follows these data management principles:

- Preserve source provenance.
- Record collection timestamps in UTC.
- Do not fabricate unavailable information.
- Represent missing values explicitly.
- Preserve provider-specific identifiers.
- Keep API credentials outside version control.
- Use synthetic data for persistent database testing.
- Do not persist actual map API responses without confirming applicable permissions.

Relevant provider documentation:

- [Kakao Local API Documentation](https://developers.kakao.com/docs/latest/ko/local/common)
- [Kakao Developers Policies](https://developers.kakao.com/terms/latest/ko/site-policies)
- [Google Places API Documentation](https://developers.google.com/maps/documentation/places/web-service/overview)
- [Google Places API Policies](https://developers.google.com/maps/documentation/places/web-service/policies)

The implementation does not assume that access to an API automatically grants unrestricted rights to store, redistribute, or combine its data.

Public data is stored locally with provenance; the Kakao/Google APIs and the initial direct web experiment remained in memory. Later Tavily enrichment stores structured factual candidates and URLs in the private research snapshot; broader reuse and redistribution rights have not been established. OSM collection recorded OpenStreetMap contributors and ODbL 1.0; applicable obligations must be assessed before distribution. Public CSV `checked_at` denotes local review/import time, not original observation or real-time merchant verification. The earlier MVP path preflight also confirmed the two Visit Seoul raw CSVs, two matching/discovery CSVs, final DB and .env were ignored. The Git preflight confirmed that `.env`, the raw/processed CSVs and candidate/verified SQLite files are ignored, and that no corresponding files were tracked. `git add --dry-run .gitignore data_pipeline/` listed only the intended code, documentation and tests. This is a path-level check, not a scan of hard-coded credentials or secrets in file contents or Git history. Do not commit raw data, databases, keys or copied map/website responses. Recheck ignore/tracked status for all new snapshots and staging files before committing.

## 14. Current Limitations

- Only 19 of 219 candidates have a non-unknown tea category; 200 remain unclassified. Current operation and detail freshness are not verified.
- Keyword/industry filtering does not exhaustively cover Seoul; precision and recall are unmeasured.
- Permissions for storage and fusion of real map data remain unresolved.
- Matching heuristics are not calibrated on labeled data. Reviewed links are possible, but ordering, aliases, relocations and co-located businesses remain challenges.
- Stale observation/conflict policies and coordinate transformation need improvement.
- Detail coverage is incomplete, including prices, reservation, parking and English menus. General web crawling and real-time status checks are not implemented.
- Raw/review CSVs are excluded from Git; rebuilding from a clean clone requires additional manual steps.
- Dedicated public-data regression tests, schema-document synchronization, hardcoded-secret review and V5 database tool registration remain outstanding.

## 15. Development Roadmap

### Phase 1 — Database Foundation

- [x] Database schema design
- [x] Data dictionary
- [x] Data management policy
- [x] SQLite initialization
- [x] Database schema testing

### Phase 2 — Data Collection

- [x] Static and dynamic collection experiments
- [x] Common collector interface
- [x] Kakao Local API integration
- [x] Google Places API integration
- [x] Pagination and request budgets
- [x] Retry and timeout handling
- [x] Collector unit tests

### Phase 3 — Data Preprocessing

- [x] Normalization
- [x] Validation
- [x] Weighted similarity calculation
- [x] Entity resolution
- [x] Deduplication
- [x] Data fusion
- [x] Preprocessing unit tests

### Phase 4 — Database Loading

- [x] Canonical record insertion and updates
- [x] Source-level UPSERT
- [x] Source provenance
- [x] Collection history
- [x] Transaction rollback
- [x] Database loading tests

### Phase 5 — Pipeline integration and MVP

- [x] Demo and live API tests, non-persistence checks
- [x] SBIZ extraction across 25 districts, screening and merging
- [x] Seoul license integration and reviewed links
- [x] Visit Seoul public CSV enrichment and discovery
- [x] 12 source-reviewed classifications (target 10–30), 9 detail rows
- [x] DB integrity and existing 121-test suite
- [x] Git ignore / dry-run path checks

### Phase 6 — Subsequent enrichment and offline retrieval

- [x] TourAPI classification, collection, matching and reviewed loading
- [x] OSM and public menu-item price experiments
- [x] Tavily + Gemini targeted search and candidate staging
- [x] Official-source review and provenance-preserving observations
- [x] 219-store snapshot, 560-row view and read-only lookup
- [x] Final integrity checks and lookup smoke tests

### Phase 7 — Next steps

- [ ] Secret review of file content/history, documentation synchronization and publication
- [ ] Dedicated public-data regression tests and reproducible input preparation
- [ ] Current-status/detail verification and remaining candidate review
- [ ] LangChain/LangGraph learning and V5 registration of the read-only database tool and condition-aware retrieval

## 16. Future Integration with Tea-Express V5

The data pipeline is intended to provide a structured data foundation for the future LangGraph-based Tea-Express V5 architecture.

```mermaid
flowchart LR
    A[Permitted Data Sources] --> B[Data Pipeline]
    B --> C[(Tea House Database)]
    C --> D[Database Search Tool]
    D --> E[LangGraph ReAct Agent]
    E --> F[Main Orchestrator]
    F --> G[Personalized Recommendation]
```

The planned database tool will allow the agent to retrieve structured tea house information, reduce unnecessary external search calls, and support evidence-based recommendations.

This architecture is a future design objective and has not yet been implemented.

For initial V5 experiments, target `tea_express_offline_ready.db` in read-only mode. The `get_store_evidence` function in `offline_lookup.py` is implemented and manually exercised, but is not yet registered with LangGraph and does not perform condition-based recommendations. Filter to reviewed categories (`traditional_tea_house`, `tea_house`, `specialty_tea_shop`, `tea_experience_venue`), distinguish source/review status and venue scope, and abstain or communicate uncertainty when observations disagree. Evaluate offline-only conditions separately from online follow-up search. Accuracy, latency and cost improvements remain hypotheses.

## 17. Current Development Status

| Deliverable | Status |
|---|---|
| Core pipeline / demo / live API | Implemented and verified: 105 live hits, no persistence |
| Seoul public-data MVP baseline | 213 candidates, 240 sources, 12 classified, 9 details, 165 evidence rows |
| Final offline DB | 219 candidates, 256 sources, 19 classified, 26 details, 264 evidence rows |
| Web candidates and retrieval view | 296 candidates, 560 view rows including repeats and unreviewed claims |
| Initial 10–30 MVP target | Met for source-reviewed semantic eligibility |
| Tests and DB integrity | Historical 121 passed; latest 127 completed reported; integrity ok; 0 FK violations |
| Offline lookup | Implemented; five manual lookup cases exercised |
| GitHub | Earlier path preflight complete; new changes need security review and commit |
| V5 | Design and implementation pending |

**Final local DB:** `data_pipeline/database/tea_express_offline_ready.db`

Next: finish documentation/security checks, then LangChain/LangGraph and design V5. The 200 unclassified candidates can be reviewed incrementally. This is an initial offline research dataset, not a production-ready place directory, particularly given sparse operation, pricing and English-support evidence.

---

Last updated: December 28, 2026

Development checkpoint: Data Pipeline V1 — post-MVP multi-source enrichment, offline database and evidence lookup.

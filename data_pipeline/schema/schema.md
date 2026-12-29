# Tea-Express Database Schema Design

**English** | [한국어](./schema.ko.md)

- Version: 0.2.0
- Initial creation date: 2026-12-25
- Last updated: 2026-12-29
- Status: Implemented / In Development
- Database Management System: SQLite

## 1. Project Overview

Tea-Express is an AI agent-based tea house recommendation system designed for both Korean and international users.

The database provides structured tea house information with traceable data provenance and is intended to serve as a database retrieval tool for the future LangGraph-based Tea-Express V5 architecture.

It establishes a data foundation aimed at reducing repetitive external searches, response latency, and information inconsistency in the existing search-oriented recommendation system.

## 2. Objectives

- Build a tea house database covering the 25 administrative districts of Seoul.
- Standardize and integrate data from multiple sources.
- Identify duplicate entities representing the same tea house.
- Maintain data provenance, supporting evidence, and collection timestamps.
- Improve the quality and reliability of tea house information.
- Support detailed information requirements for Korean and international users.
- Comply with provider-specific data usage and storage policies.
- Support integration with the LangGraph-based V5 agent architecture.

## 3. Data Collection Scope

### 3.1 Geographic Scope

All 25 administrative districts of Seoul, South Korea.

### 3.2 Target Entities

- Tea houses and tea rooms
- Traditional Korean tea houses
- Specialty tea shops
- Tea ceremony and tea culture experience venues

General cafés and potentially irrelevant businesses returned by search sources are subject to additional screening and verification.

### 3.3 Data Sources

| Data Source | Primary Purpose |
|---|---|
| SEMAS commercial establishment data | Basic business information and initial candidate discovery |
| Seoul restaurant licensing data | Business identification and licensing or operational information |
| Visit Seoul open datasets | Tourism and tea house candidate discovery |
| Korea Tourism Organization TourAPI | Tourism, experience, and detailed attribute enrichment |
| OpenStreetMap | Geographic and establishment information enrichment |
| Good Price Store public data | Price-related and establishment information enrichment |
| Official websites and publicly accessible web pages | Detailed information and supporting evidence |

Tavily is used as a web search tool, while Gemini is used to extract and structure relevant information from search results.

Tavily and Gemini are not treated as original sources of establishment information. The original web pages and supporting evidence should be recorded whenever available.

### 3.4 Map API Usage

Google Places API and Kakao Local API were explored during the initial data collection experiments.

API connectivity, pagination, response processing, and collector implementations were completed. However, restrictions concerning persistent storage and cross-provider data integration were identified during the policy review.

The primary strategy for persistent database construction was therefore shifted toward public datasets and external sources with confirmed usage conditions.

Persistent storage and redistribution of map API data are limited to explicitly permitted uses.

## 4. Database Design Principles

### 4.1 Separation of Concerns

Canonical establishment information, provider-specific records, detailed attributes, collection history, and supporting evidence are managed separately.

Future AI agent evaluation results will also be maintained independently of basic establishment information.

This separation supports independent retrieval, validation, and updates.

### 4.2 Canonical Record Management

Each physical tea house is represented by a unique internal identifier (`tea_house_id`).

When the same establishment appears in multiple data sources, its provider-specific identifiers and attributes are preserved and linked to a single canonical establishment.

### 4.3 Data Provenance

The following information is managed throughout data collection and enrichment:

- Data provider
- Provider-specific identifier
- Original information source and URL
- Collection timestamp
- Update timestamp
- Supporting evidence for individual attributes

This structure supports the assessment of information origin, reliability, and freshness.

### 4.4 Data Integrity

The database uses the following integrity mechanisms:

- Primary keys
- Foreign keys
- UNIQUE constraints
- NOT NULL constraints
- CHECK constraints
- STRICT tables
- Transactions and rollback

The combination of provider and source-specific identifier is used to prevent duplicate source records.

Latitude and longitude are maintained as a valid coordinate pair.

### 4.5 Missing Value Management

Unverified information must not be fabricated or replaced with unsupported assumptions.

| Data Type | Missing Value Representation |
|---|---|
| Textual and numerical information | NULL |
| Business status | unknown |
| Reservation and parking availability | yes / no / unknown |
| English-language support | yes / no / unknown |
| Opening hours and menus | NULL or valid JSON |

The value `unknown` indicates that information has not been verified and must be distinguished from `no`, which indicates confirmed unavailability.

### 4.6 Entity Resolution

A weighted similarity approach is used to determine whether records from different sources represent the same physical establishment.

| Matching Feature | Initial Weight |
|---|---:|
| Store name similarity | 0.35 |
| Address similarity | 0.30 |
| Phone number matching | 0.20 |
| Geographic distance | 0.15 |
| Total | 1.00 |

In addition to the similarity score, the matching process considers evidence coverage and conflicting information.

Ambiguous matches are excluded from automatic merging and retained for further review.

The current weights and thresholds are initial heuristic parameters that require further real-world validation and calibration.

### 4.7 Data Enrichment

Missing information from initial data sources is supplemented using additional public datasets, tourism information, and publicly accessible web pages.

The enrichment process follows these principles:

- Distinguish original data from enriched information.
- Verify establishment identity before linking additional records.
- Add information based on identifiable supporting evidence.
- Separate conflicting or ambiguous information for review.
- Do not automatically treat LLM-extracted information as verified facts.

## 5. Database Structure

### 5.1 Core Tables

| Table | Responsibility |
|---|---|
| `tea_houses` | Canonical tea house information after entity resolution and deduplication |
| `place_sources` | Provider-specific establishment information and source identifiers |
| `tea_house_details` | Opening hours, menus, prices, facilities, and international visitor support |
| `collection_logs` | Collection history and execution metadata |
| `detail_evidence` | Supporting evidence for individual establishment attributes |

### 5.2 Planned Extension Tables

| Table | Responsibility |
|---|---|
| `evaluations` | Establishment-level AI agent evaluation results |
| `evaluation_evidence` | Supporting evidence for agent evaluation results |

The planned extension tables are distinguished from the current core database structure.

## 6. Entity Relationship Diagram (ERD)

### 6.1 Core Database Structure

```mermaid
erDiagram
    TEA_HOUSES ||--o{ PLACE_SOURCES : has
    TEA_HOUSES ||--o| TEA_HOUSE_DETAILS : has
    PLACE_SOURCES ||--o{ COLLECTION_LOGS : generates
    TEA_HOUSES ||--o{ DETAIL_EVIDENCE : supported_by
    PLACE_SOURCES o|--o{ DETAIL_EVIDENCE : provides
```

### 6.2 Planned Agent Evaluation Structure

```mermaid
erDiagram
    TEA_HOUSES ||--o{ EVALUATIONS : receives
    EVALUATIONS ||--o{ EVALUATION_EVIDENCE : supported_by
```

## 7. Data Classification

### 7.1 Basic Establishment Information

- Korean store name
- English store name
- Road-name address
- Land-lot address
- Administrative district
- Latitude and longitude
- Phone number
- Establishment category
- Business status
- Official website URL

### 7.2 Facilities and Visitor Information

- Opening hours
- Regular closing days
- Menu
- Price range and currency
- Reservation availability
- Parking availability

### 7.3 International Visitor Support

- English menu availability
- English-speaking staff availability
- English-language tea ceremonies and tea experiences
- English website availability

### 7.4 Provider-specific Information

- Data provider
- Provider-specific place identifier
- Provider-specific name and address
- Provider-specific geographic information
- Provider-specific phone number and category
- Provider-specific business status
- Rating and review count
- Source URL

Ratings and review counts from different providers are not arbitrarily combined.

### 7.5 Collection and Evidence Management

- Internal unique identifier
- First and latest collection timestamps
- Last update timestamp
- Search keyword
- Search region
- Collection method
- Execution identifier (Run ID)
- Evidence-related attribute
- Observed value
- Evidence URL
- Evidence verification timestamp

Not every attribute is available for every establishment. Data availability varies depending on the source.

## 8. Database Construction and Management Workflow

```mermaid
flowchart TD
    A[Public and Tourism Datasets] --> B[Initial Candidate Discovery]
    B --> C[Data Normalization]
    C --> D[Validation and Candidate Screening]
    D --> E[Entity Resolution and Deduplication]
    E --> F[(Integrated Tea House DB)]

    G[TourAPI / OSM / Additional Public Data] --> H[Data Enrichment]
    I[Web Search and Information Extraction] --> H

    F --> H
    H --> J[Evidence and Data Quality Review]
    J --> K[(Enriched Tea House DB)]
    K -. Planned Integration .-> L[LangGraph V5 Database Tool]
```

Data collection, normalization, candidate screening, integration, and enrichment are managed as separate processing stages.

Intermediate database snapshots generated during development and verification are used to support reproducibility and comparison of processing results.

## 9. Implementation Scope and Development Phases

### Phase 1. Database Foundation

- [x] Database schema design and SQLite implementation
- [x] Data dictionary development
- [x] Data quality policy definition
- [x] Database constraints and basic testing

### Phase 2. Data Collection

- [x] Google and Kakao API collection experiments
- [x] Data usage policy and restriction review
- [x] Public-data-based collection strategy
- [x] Candidate collection across the 25 districts of Seoul
- [x] Tourism and additional data source integration

### Phase 3. Data Integration and Quality Management

- [x] Data normalization
- [x] Missing value handling
- [x] Entity resolution and deduplication
- [x] Candidate screening and integration
- [x] Data enrichment pipeline implementation
- [ ] Further real-world entity matching evaluation
- [ ] Continuous data quality and freshness improvement

### Phase 4. Future Agent Integration

- [ ] LangGraph-based database tool implementation and integration
- [ ] Evidence-based AI agent evaluation
- [ ] User preference-based database retrieval
- [ ] Personalized recommendation and ranking
- [ ] Extension of the agent evaluation data structure

## 10. Current Limitations and Considerations

- Complete coverage of all tea houses in Seoul cannot be guaranteed.
- Information accuracy and freshness may vary across data sources.
- Entity resolution weights and thresholds require further validation.
- English-language support, menu, pricing, and tea experience information may require additional evidence.
- Web search and LLM-based extraction may introduce incorrect information.
- Usage conditions and attribution requirements must be assessed for each public and external data source.
- Periodic updates and closed establishment management require further improvement.
- Actual V5 agent integration and recommendation performance evaluation remain future work.

## 11. Related Documentation

- [Data Pipeline README](../README.md)
- [Data Dictionary](./data_dictionary.md)
- [Data Management Policy](./data_policy.md)
- [SQL Schema](./schema.sql)
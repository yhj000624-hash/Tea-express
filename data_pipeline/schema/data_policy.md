# Tea-Express Data Management Policy

**English** | [한국어](./data_policy.ko.md)

- Version: 0.2.0
- Created: 2026-12-25
- Last updated: 2026-12-29
- Status: MVP

## 1. Purpose

This document defines the policies for data collection, validation, normalization, missing value handling, entity resolution, data integration, enrichment, and quality assurance.

The objective is to build a reliable, traceable, reproducible, and maintainable tea house database that supports the Tea-Express AI recommendation system.

## 2. Data Collection Policy

### 2.1 Primary Data Sources

The database primarily uses public datasets and open geographic data.

| Data Source | Purpose |
|---|---|
| Small Enterprise and Market Service (SEMAS) | Business establishment information |
| Seoul Restaurant Licensing Data | Restaurant registration and business status |
| Visit Seoul Public Dataset | Tourism-related tea houses and destinations |
| Korea Tourism Organization TourAPI | Tourism and cultural experience information |
| OpenStreetMap (OSM) | Geographic and establishment information |
| Good Price Store Public Dataset | Supplementary establishment information |

Individual datasets are subject to their respective licenses, attribution requirements, and usage conditions.

### 2.2 Google Maps and Kakao Map

Google Maps Places API and Kakao Map API were explored and tested during the initial data collection phase.

However, policy restrictions concerning long-term storage, integration, and redistribution led to a transition toward public datasets and open geographic data.

Google Maps and Kakao Map are therefore not used as primary sources for constructing the persistent database.

Future use of these services must comply with their applicable terms and storage restrictions.

Restricted data must not be transferred into the permanent database or retained indirectly through normalization, integration, or AI processing.

### 2.3 Supplementary Data Sources

Additional information may be collected from:

- Official business websites
- Official social media accounts
- Public tourism websites
- Third-party websites
- Direct business confirmation
- Web search through Tavily

Gemini is used to extract structured information from retrieved content.

Tavily and Gemini are processing tools rather than independent factual evidence sources. The original source of each factual claim must remain traceable.

### 2.4 Geographic Scope

All 25 administrative districts of Seoul, South Korea.

Geographic eligibility must be verified independently of search keywords and provider results.

### 2.5 Search Keywords

Initial search keywords include:

- 찻집
- 전통찻집
- 전통차
- 차 전문점
- 티하우스
- 티룸
- 다도
- 차 체험
- Tea house
- Tea room

Keywords and filtering conditions may be expanded according to dataset characteristics and observed collection results.

### 2.6 Collection Methods

Supported collection approaches include:

- CSV and structured public dataset processing
- Official API requests
- Web search
- Manual research and verification

Collection methods must be documented for each data source.

### 2.7 Collection Restrictions

- Review applicable terms and licenses before collecting data.
- Prefer authorized interfaces and public datasets.
- Respect API quotas and access restrictions.
- Do not bypass CAPTCHAs or other access controls.
- Store and redistribute only permitted information.
- Comply with source-specific attribution and retention requirements.
- Suspend collection or storage when authorization is uncertain.

Public accessibility does not automatically grant unrestricted reuse rights.

## 3. Data Provenance Policy

Each source record must maintain, where applicable:

- Data provider
- Source-specific record identifier
- First collection timestamp
- Latest collection timestamp
- Original source URL

If a dataset does not provide a stable identifier, a documented internal identification method may be used. Generated identifiers must not be represented as original provider identifiers.

Each successful collection event must retain:

- Search keyword or filtering condition
- Search region
- Collection timestamp
- Collection method
- Collection run identifier

Dataset releases, file versions, and download dates should also be recorded when available.

All timestamps must use a consistent UTC ISO 8601 format.

Failed requests and zero-result searches should be recorded separately in execution logs.

## 4. Data Validation Policy

### 4.1 Required Information

A canonical tea house record must contain:

- Internal identifier
- At least one non-empty business name
- At least one valid address or coordinate pair
- Business status
- Creation and update timestamps

A source record must contain:

- Provider identifier
- Source-specific or documented internal record identifier
- Original business name
- Collection timestamps

Incomplete records must be excluded from canonical integration or assigned to manual review.

### 4.2 Value Validation

- Latitude: -90 to 90
- Longitude: -180 to 180
- Latitude and longitude must appear together.
- Ratings must follow the verified provider scale.
- Review counts must be non-negative integers.
- Prices must be non-negative.
- Minimum price must not exceed maximum price.
- JSON fields must contain valid JSON.
- Required strings must not be empty.
- Foreign key relationships must be valid.

Valid coordinate ranges alone do not establish geographic eligibility for Seoul.

### 4.3 Tea House Relevance

Valid business information does not necessarily mean that a business is a relevant tea house.

Candidate relevance must be assessed using:

- Business name
- Business category
- Available descriptions
- Menu information
- Tea-related products or experiences

Ambiguous businesses should be assigned to manual review rather than automatically accepted or excluded.

## 5. Missing Value Policy

Missing factual information must not be imputed without supporting evidence.

| Data Type | Missing Value |
|---|---|
| Optional text | NULL |
| Optional numerical value | NULL |
| Opening hours | NULL |
| Menu information | NULL |
| Price information | NULL |
| Business status | unknown |
| Reservation availability | unknown |
| Parking availability | unknown |
| English language support | unknown |

A confirmed zero review count must be stored as 0. An unavailable review count must be stored as NULL.

For availability fields:

- `yes`: affirmative evidence exists
- `no`: negative evidence exists
- `unknown`: sufficient evidence is unavailable

The absence of information must not be interpreted as `no`.

### 5.1 Database Requirements and Recommendation Requirements

Database storage requirements must be distinguished from recommendation requirements derived from user queries.

Information necessary to identify an establishment must be available. Reservation availability, parking, prices, opening hours, and language support are treated as conditionally required information depending on the user's requirements.

Even when a field satisfies a `NOT NULL` constraint, an `unknown` value does not establish that the corresponding recommendation requirement has been satisfied.

### 5.2 Information Status Management

Actual attribute values must be managed separately from their collection, verification, conflict resolution, freshness, and applicability statuses.

| Management Category | Status Values |
|---|---|
| Collection Status | not_collected, not_found, collected |
| Verification Status | unverified, verified, rejected |
| Information Conflict Status | unchecked, no_known_conflict, conflicting, resolved |
| Freshness Status | unchecked, current, stale |
| Applicability Status | applicable, not_applicable, unknown |

These statuses do not replace existing attribute values. Their storage structures and state transition conditions will be defined as part of the database extension design.

Successful data collection must not be interpreted as successful source verification. Previously verified information may require additional review depending on its freshness or the presence of conflicting evidence.

### 5.3 User Requirement-Based Information Processing

- Do not assume that a mandatory recommendation requirement has been satisfied when the relevant information remains unverified.
- Do not exclude recommendation candidates solely because optional information is missing.
- Do not interpret the absence of search results as evidence that a service is unavailable.
- When conflicting information is identified, preserve the existing evidence and conduct additional verification.
- Distinguish previously confirmed information from current availability.
- When information is insufficient, consider additional searches, user clarification, or a qualified response.
- Define freshness assessment criteria according to the characteristics of each information type.

### 5.4 Database Integration of Newly Retrieved Information

New information discovered through web searches by AI agents should be stored as enrichment candidates after examining its provenance and potential conflicts with existing information.

The verification process should consider:

- Consistency with the original source content
- Establishment and branch identity
- Information relevance
- Information freshness
- Applicable data storage permissions

Only information that satisfies the established verification policies should be incorporated into canonical establishment records and detailed attributes.

Unverified information must not automatically overwrite previously confirmed database values.

The proposed status management and integration mechanisms are part of the planned database extension and should be distinguished from currently implemented functionality.

## 6. Data Normalization Policy

Original source values must be preserved where storage is permitted.

Normalized values are used for comparison, validation, and canonical data integration.

### 6.1 Business Names

- Apply Unicode normalization.
- Remove unnecessary whitespace.
- Standardize repeated whitespace.
- Apply case folding for English comparisons.
- Preserve meaningful business names and branch identifiers.
- Do not invent English translations.

### 6.2 Addresses

- Standardize whitespace and punctuation.
- Extract administrative district information where possible.
- Preserve road name and land lot addresses.
- Preserve building numbers and unit identifiers.
- Do not assume that different address formats represent conflicting locations.
- Compare equivalent addresses when verified.

### 6.3 Phone Numbers

- Remove formatting characters for comparison.
- Standardize Korean country code formats.
- Store phone numbers as text.
- Preserve original values where permitted.

### 6.4 Coordinates

- Use WGS84 latitude and longitude.
- Validate the original coordinate reference system.
- Transform coordinates when necessary.
- Calculate geographic distances using the Haversine formula.
- Do not invent missing coordinates.

### 6.5 Business Categories

Source-specific categories are mapped to a standardized taxonomy:

- `traditional_tea_house`
- `tea_house`
- `specialty_tea_shop`
- `tea_experience_venue`
- `other`
- `unknown`

Category mappings must be documented and reviewed.

## 7. Entity Resolution Policy

### 7.1 Within-source Deduplication

Use the composite identifier:

`(provider, source_place_id)`

Repeated discoveries of the same source record must not create duplicate source records.

Collection events should be retained separately.

### 7.2 Cross-source Candidate Generation

Potential matching records are identified using:

- Normalized business names
- Normalized addresses
- Normalized phone numbers
- Geographic proximity

Candidate identification should not depend exclusively on a single feature.

### 7.3 Matching Features and Weights

| Matching Feature | Initial Weight |
|---|---:|
| Business name similarity | 0.35 |
| Address similarity | 0.30 |
| Phone number match | 0.20 |
| Geographic proximity | 0.15 |
| Total | 1.00 |

These weights represent the initial matching configuration and are subject to further validation.

### 7.4 Feature Scoring

| Feature | Scoring Rule |
|---|---|
| Business name | String similarity between 0 and 1 |
| Address | 1 for verified equivalent addresses; 0 for verified non-equivalent addresses |
| Phone number | 1 for matching normalized numbers; 0 for different numbers |
| Geographic proximity | 1 within 30 m; 0.5 above 30 m and within 100 m; 0 above 100 m |

Unavailable features are excluded from score calculation rather than treated as mismatches.

### 7.5 Matching Score and Evidence Coverage

The matching score is calculated using the available features:

`score = sum(weight_i × similarity_i) / sum(available_weight_i)`

Evidence coverage is calculated as:

`coverage = sum(available_weight_i)`

Both values must be considered when determining whether records represent the same business.

If no matching features are available, the score is undefined and the records must not be automatically merged.

### 7.6 Initial Matching Decision Rules

| Decision | Conditions |
|---|---|
| Automatic merge candidate | Score ≥ 0.90, coverage ≥ 0.70, name similarity ≥ 0.80, sufficient corroborating evidence, and no unresolved conflicts |
| Manual review | Score ≥ 0.70 without satisfying automatic merge requirements, insufficient coverage, or conflicting information |
| Separate entity candidate | Score below 0.70, coverage ≥ 0.70, and no unresolved conflicts |

Independent corroboration requires:

- Matching addresses and phone numbers; or
- A matching address or phone number together with a geographic distance of no more than 30 meters.

Automatic merge candidates should be manually validated during pilot testing.

These thresholds are experimental rather than empirically optimized.

### 7.7 Conflict Handling

Automatic merging must be prevented when:

- Verified addresses conflict.
- Normalized phone numbers conflict.
- Geographic distance exceeds 100 meters.
- Branch identifiers indicate different locations.
- Multiple plausible matches remain unresolved.

Matching phone numbers or coordinates alone are insufficient to establish entity identity.

### 7.8 Cluster Consistency

Records must not be merged solely because individual matching pairs form a connected chain.

Address, branch, phone number, and location consistency should be checked across the entire entity group.

## 8. Data Integration Policy

### 8.1 Canonical Records

Each identified physical tea house receives one internal `tea_house_id`.

Multiple source records may reference the same canonical record.

### 8.2 Source Preservation

The following source-specific information must remain traceable:

- Source identifiers
- Original business names
- Original addresses
- Ratings and review counts
- Collection timestamps

Ratings from different providers must not be automatically averaged.

### 8.3 Conflicting Information

When sources provide conflicting values:

- Preserve permitted source-specific information.
- Prefer directly verified and authoritative information.
- Consider source reliability, relevance, and recency.
- Do not assume newer information is always correct.
- Record the selected value and its supporting source.
- Assign unresolved conflicts to manual review.

Verified values must not be overwritten by missing values.

## 9. Data Enrichment and Evidence Verification Policy

### 9.1 Data Enrichment

Data enrichment supplements missing or incomplete information in the canonical database.

Target fields include:

- Business operating status
- Opening hours and closed days
- Menu and price information
- Reservation availability
- Parking availability
- Official website
- English language support
- Tea-related experiences

### 9.2 AI-Assisted Enrichment

Tavily is used to retrieve relevant web information, and Gemini is used to extract structured information.

The enrichment process follows these principles:

- Extract factual information from retrieved sources.
- Do not generate unsupported business information.
- Verify that the evidence refers to the correct establishment.
- Preserve the original source URL.
- Validate extracted values before database integration.
- Retain `NULL` or `unknown` when evidence is insufficient.
- Assign ambiguous or contradictory results to manual review.

AI-generated information alone is not considered verified evidence.

### 9.3 Evidence Management

Evidence records should identify:

- Related tea house
- Target field
- Observed value
- Source type
- Original source URL or traceable direct confirmation
- Verification timestamp

Evidence excerpts may only be retained when permitted.

AI-generated summaries must not substitute for original factual evidence.

## 10. Update and Maintenance Policy

- Preserve the original `created_at` timestamp.
- Update `last_collected_at` after successful collection.
- Update `updated_at` when stored information changes.
- Recheck conflicting or potentially outdated information.
- Respect source-specific retention requirements.
- Maintain review records for unresolved issues.

Permanently closed businesses must be excluded from active recommendations.

Temporarily closed businesses should be handled according to the user's request and recommendation context.

Retention of closed business records remains subject to applicable data policies.

## 11. Data Quality Metrics

### 11.1 Collection Quality

- Total collected records
- Valid and invalid record counts
- Collection success and failure counts
- Missing value rate by field
- Geographic coverage

### 11.2 Integration Quality

- Within-source duplicate count
- Cross-source matched count
- Unique canonical tea house count
- Manual review count
- Unresolved conflict count

### 11.3 Enrichment Quality

- Number of enriched records
- Field completeness before and after enrichment
- Evidence-backed field count
- Unresolved or ambiguous information count

Field completeness does not necessarily indicate factual accuracy.

### 11.4 Entity Resolution Evaluation

Future evaluation should include:

- Precision
- Recall
- F1-score
- False merge count
- Missed match count

Reliable evaluation requires manually labeled reference pairs.

## 12. Logging and Reproducibility

Each collection or processing run should record:

- Run identifier
- Data source
- Dataset version or search configuration
- Start and end timestamps
- Collection method
- Processing results
- Error messages
- Pipeline version
- Matching configuration version

Intermediate datasets, database snapshots, and review queues may be retained when permitted.

API keys, credentials, personal information, and restricted provider content must not be included in public repositories or execution logs.

## 13. Database and Agent Integration

The canonical database is intended to support the planned LangGraph-based V5 architecture.

The database will provide structured candidate information through dedicated database tools.

Agent-generated evaluations must remain separate from factual establishment information.

Recommendation decisions should consider:

- Database information
- User requirements
- Evidence quality
- Information freshness
- Additional verification when required

Agent recommendations must not automatically modify verified database information.

## 14. Current Limitations

- Public datasets do not provide an exhaustive inventory of Seoul tea houses.
- Business names and categories may differ between sources.
- Source records may contain outdated information.
- Some businesses require manual relevance verification.
- Google Maps and Kakao Map data retention and integration are restricted by provider policies.
- English language support information remains difficult to verify.
- AI-assisted enrichment may produce incomplete or incorrect extractions.
- Matching weights and thresholds require further empirical evaluation.
- Data licenses and redistribution conditions must be reviewed separately for each source.

## 15. Related Documents

- [Schema Design](./schema.md)
- [Data Dictionary](./data_dictionary.md)
- [SQL Schema](./schema.sql)
- [Data Pipeline README](../README.md)
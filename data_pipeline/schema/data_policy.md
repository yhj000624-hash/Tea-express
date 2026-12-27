
# Tea-Express Data Management Policy

**English** | [한국어](./data_policy.ko.md)

- Version: 0.1.0
- Created: 2026-12-25
- Status: Draft

## 1. Purpose

This document defines the policies for data collection,
validation, normalization, missing value handling,
entity resolution, data integration, and quality assurance.

The objective is to build a reliable, traceable,
and reproducible tea house database.

## 2. Data Collection Policy

### 2.1 Target Sources

- Google Maps
- Kakao Map

Supplementary sources may include:

- Official business websites
- Official social media accounts
- Public tourism websites
- Direct business confirmation

### 2.2 Geographic Scope

All 25 administrative districts of Seoul, South Korea.

### 2.3 Initial Search Keywords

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

Search keywords may be revised after pilot collection.

### 2.4 Collection Restrictions

- Review provider terms before automated collection.
- Verify permitted collection and storage methods.
- Prefer authorized interfaces where available.
- Respect applicable rate limits and access restrictions.
- Do not bypass CAPTCHAs or access controls.
- Store only data permitted by the relevant policies.
- Stop collection when authorization is uncertain.

Free automation libraries do not automatically grant
permission to collect or retain provider data.

## 3. Data Provenance Policy

Each provider record must maintain:

- Data provider
- Provider-specific place identifier
- First collection timestamp
- Latest collection timestamp

Each successful discovery event must maintain:

- Search keyword
- Search region
- Collection timestamp
- Collection method
- Collection run identifier

All timestamps must use UTC and ISO 8601 format.

Failed searches and zero-result searches must be
recorded in separate execution logs.

## 4. Data Validation Policy

### 4.1 Required Information

A canonical tea house record must contain:

- Internal identifier
- At least one non-empty business name
- At least one valid address or coordinate pair
- Business status
- Creation and update timestamps

A provider record must contain:

- Provider name
- Provider-specific place ID
- Original business name
- Collection timestamps

Incomplete records must be excluded from the canonical
database or assigned to manual review.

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

Geographic eligibility for Seoul must be verified
separately from coordinate range validation.

## 5. Missing Value Policy

Missing factual information must not be imputed.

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

A confirmed zero review count must be stored as 0.

A missing review count must be stored as NULL.

For availability fields:

- yes: affirmative evidence exists
- no: negative evidence exists
- unknown: evidence is insufficient

Absence of information must not be interpreted as no.

## 6. Data Normalization Policy

Original provider values must be preserved where
storage is permitted.

Normalized values are used for comparison
and canonical data integration.

### 6.1 Business Names

- Apply Unicode normalization.
- Remove leading and trailing whitespace.
- Standardize repeated whitespace.
- Apply case folding for English comparisons.
- Preserve meaningful branch identifiers.
- Do not invent English translations.
- Do not remove meaningful business name components.

### 6.2 Addresses

- Standardize whitespace and punctuation.
- Separate administrative district information.
- Preserve road name and land lot addresses.
- Preserve building numbers and unit identifiers.
- Do not assume different address formats are conflicts.
- Compare equivalent addresses when verified.

### 6.3 Phone Numbers

- Remove formatting characters for comparison.
- Standardize Korean country code formats.
- Preserve the original value where permitted.
- Store phone numbers as text.

### 6.4 Coordinates

- Use WGS84 latitude and longitude.
- Validate the coordinate reference system.
- Calculate distances using the Haversine formula.
- Do not invent missing coordinates.

### 6.5 Categories

Map provider-specific categories to a standardized
category taxonomy.

Initial categories:

- traditional_tea_house
- tea_house
- specialty_tea_shop
- tea_experience_venue
- other
- unknown

Category mappings must be documented and validated.

## 7. Entity Resolution Policy

### 7.1 Within-provider Deduplication

Use the following composite identifier:

(provider, source_place_id)

Repeated discoveries of the same provider record
must not create duplicate provider records.

Collection events must be retained separately.

### 7.2 Cross-provider Candidate Generation

Generate potential matching pairs using:

- Geographic proximity
- Normalized business names
- Normalized phone numbers
- Normalized addresses

Candidate generation must not rely exclusively
on one field or administrative district.

### 7.3 Initial Matching Features

| Feature | Initial Weight |
|---|---:|
| Business name similarity | 0.35 |
| Address similarity | 0.30 |
| Phone number match | 0.20 |
| Geographic proximity | 0.15 |

The weights are provisional and must be validated
using manually labeled matching pairs.

### 7.4 Feature Scoring

Business name:

- Fuzzy string similarity normalized to 0–1.

Address:

- 1.0: verified equivalent address
- 0.0: verified non-equivalent address
- Missing: insufficient information

Phone number:

- 1.0: normalized numbers match
- 0.0: normalized numbers differ
- Missing: insufficient information

Geographic proximity:

- 1.0: distance <= 30 meters
- 0.5: distance > 30 and <= 100 meters
- 0.0: distance > 100 meters
- Missing: insufficient coordinate information

Distance thresholds are experimental.

### 7.5 Missing Feature Handling

Unavailable features must not be treated as mismatches.

Matching score:

    score = sum(weight_i * similarity_i)
            / sum(available_weight_i)

Evidence coverage:

    coverage = sum(available_weight_i)

The matching score and evidence coverage
must be evaluated together.

### 7.6 Initial Matching Decision Rules

Automatic merge candidate:

- Matching score >= 0.90
- Evidence coverage >= 0.70
- Business name similarity >= 0.80
- Sufficient independent corroborating evidence
- No unresolved conflicting information

Independent corroboration requires:

- Matching address and phone number; or
- Matching address or phone number,
  together with geographic distance <= 30 meters.

Manual review:

- Matching score >= 0.70 but automatic merge
  requirements are not satisfied; or
- Evidence coverage < 0.70; or
- Conflicting information exists.

Separate entity candidate:

- Matching score < 0.70
- Evidence coverage >= 0.70
- No unresolved conflicting information

All automatic merge candidates must be manually
validated during the initial pilot.

### 7.7 Conflict Handling

Do not automatically merge records when:

- Verified addresses conflict.
- Normalized phone numbers conflict.
- Geographic distance exceeds 100 meters.
- Branch identifiers indicate different locations.
- Multiple plausible matches remain unresolved.

Potential conflicts must be reviewed.

Matching phone numbers or coordinates alone
are not sufficient proof of entity identity.

### 7.8 Cluster Consistency

Do not merge multiple records solely because
individual matching pairs form a connected chain.

Check for contradictory branch, address,
and location information across the entire group.

## 8. Data Integration Policy

### 8.1 Canonical Records

Each verified physical tea house receives
one internal tea_house_id.

Multiple provider records may reference
the same canonical tea house.

### 8.2 Source Preservation

Provider-specific information must remain separate.

In particular:

- Provider IDs
- Ratings
- Review counts
- Original business names
- Original addresses
- Collection timestamps

Ratings from different providers must not
be automatically averaged.

### 8.3 Conflicting Values

When provider values differ:

- Preserve permitted source-specific values.
- Prefer directly verified official information.
- Consider source reliability and information recency.
- Do not assume that newer information is always correct.
- Record the selected value and its supporting source.
- Assign unresolved conflicts to manual review.

## 9. Evidence Verification Policy

Additional factual claims require traceable evidence.

This includes:

- English menu availability
- English-speaking staff
- English tea experiences
- English website availability
- Reservation availability
- Parking availability

Verified claims must be supported by evidence records.

Online evidence must include a source URL.

Direct confirmation requires a traceable record.

Evidence excerpts may only be stored when permitted.

AI-generated assumptions are not factual evidence.

## 10. Update Policy

- Preserve the original created_at timestamp.
- Update last_collected_at after successful collection.
- Update updated_at when stored information changes.
- Do not overwrite verified values with missing values.
- Recheck conflicting or potentially outdated information.
- Respect provider-specific retention requirements.

Permanently closed businesses must be excluded
from active recommendations.

Retention of closed business records is subject
to applicable storage policies.

## 11. Data Quality Metrics

The pipeline should report:

- Total collected records
- Valid record count
- Invalid record count
- Missing value rate by field
- Within-provider duplicate count
- Cross-provider matched count
- Manual review count
- Unresolved conflict count
- Unique canonical tea house count
- Collection success and failure counts

Entity resolution should additionally be evaluated using:

- Precision
- Recall
- F1-score
- False merge count
- Missed match count

Evaluation requires manually labeled reference pairs.

## 12. Logging and Reproducibility

Each collection run should record:

- Run identifier
- Provider
- Search configuration
- Start and end timestamps
- Collection method
- Result counts
- Error messages
- Pipeline version
- Matching configuration version

Do not include credentials or prohibited provider
content in execution logs.

## 13. Current Limitations

- Provider collection and storage permissions
  have not yet been verified.
- Actual field availability remains unknown.
- Matching weights and thresholds are experimental.
- A labeled entity resolution dataset is not yet available.
- English language support may require manual verification.
- Seoul-wide search coverage does not guarantee
  an exhaustive inventory of tea houses.

## 14. Related Documents

- [Schema Design](./schema.md)
- [Data Dictionary](./data_dictionary.md)
- [SQL Schema](./schema.sql)

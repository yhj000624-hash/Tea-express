# Tea-Express — Database Quality Audit

- Audit date: 2027-01-01
- Status: pre-improvement baseline (based on read-only SQL/Python output supplied by the user)
- Target: `data_pipeline/database/tea_express_offline_ready.db`
- Related document: [Recommendation Requirements](RECOMMENDATION_REQUIREMENTS.md)

## 1. Purpose and methodology

Assess the existing SQLite database against the recommendation requirements. Separate all 219 candidate venues from the 19 venues assigned to an eligible category. Use a LEFT JOIN so venues without a detail row remain in the denominator. Treat NULL, empty strings, unknown, null, [], and {} (as strings) as missing, but retain confirmed no and numerical zero as values. This measures canonical field presence, not the internal structure or semantic completeness of JSON, factual accuracy, freshness, or evidence suitability.

## 2. Actual database objects

| Object | Type | Row count |
|---|---|---:|
| `tea_houses` | table | 219 |
| `place_sources` | table | 256 |
| `tea_house_details` | table | 26 |
| `collection_logs` | table | 300 |
| `detail_evidence` | table | 264 |
| `enrichment_candidates` | table | 296 |
| `offline_field_observations` | view | 560 |

Integrity check: ok. Foreign key violations: 0. Counts match the final snapshot reported in the existing README. The 560 view rows do not represent 560 independently verified facts. The base schema.sql does not include enrichment_candidates or offline_field_observations; inspect the actual DDL and migrations before synchronising the documentation.

## 3. Category distribution

| Category | Venues |
|---|---:|
| unknown | 200 |
| traditional_tea_house | 8 |
| tea_house | 5 |
| tea_experience_venue | 5 |
| specialty_tea_shop | 1 |

Classified: 19/219 (8.7%). Unclassified: 200/219 (91.3%). Classification alone does not establish current operation or satisfaction of individual recommendation criteria.

## 4. Field coverage

| Field | All available (219) | All missing rate | Classified available (19) | Classified missing rate | Intended use |
|---|---:|---:|---:|---:|---|
| `name_ko` | 219 (100.0%) | 0.0% | 19 (100.0%) | 0.0% | Venue identification |
| `name_en` | 0 (0.0%) | 100.0% | 0 (0.0%) | 100.0% | English display name |
| `road_address` | 218 (99.5%) | 0.5% | 19 (100.0%) | 0.0% | Address and location search |
| `jibun_address` | 213 (97.3%) | 2.7% | 13 (68.4%) | 31.6% | Alternative address and entity resolution |
| `latitude` | 111 (50.7%) | 49.3% | 13 (68.4%) | 31.6% | Distance and entity resolution |
| `longitude` | 111 (50.7%) | 49.3% | 13 (68.4%) | 31.6% | Distance and entity resolution |
| `district` | 219 (100.0%) | 0.0% | 19 (100.0%) | 0.0% | District filtering |
| `category` | 19 (8.7%) | 91.3% | 19 (100.0%) | 0.0% | Recommendation eligibility |
| `business_status` | 0 (0.0%) | 100.0% | 0 (0.0%) | 100.0% | Operating status |
| `phone` | 48 (21.9%) | 78.1% | 16 (84.2%) | 15.8% | Contact and confirmation |
| `website_url` | 8 (3.7%) | 96.3% | 7 (36.8%) | 63.2% | Official information access |
| `opening_hours` | 24 (11.0%) | 89.0% | 18 (94.7%) | 5.3% | Visit time constraints |
| `closed_days` | 14 (6.4%) | 93.6% | 13 (68.4%) | 31.6% | Closing-day constraints |
| `menu` | 16 (7.3%) | 92.7% | 13 (68.4%) | 31.6% | Tea and menu search |
| `price_min` | 0 (0.0%) | 100.0% | 0 (0.0%) | 100.0% | Price comparison (scope needs definition) |
| `price_max` | 0 (0.0%) | 100.0% | 0 (0.0%) | 100.0% | Price range (scope needs definition) |
| `currency` | 0 (0.0%) | 100.0% | 0 (0.0%) | 100.0% | Price units and comparison |
| `reservation_available` | 1 (0.5%) | 99.5% | 1 (5.3%) | 94.7% | Reservation constraints |
| `parking_available` | 5 (2.3%) | 97.7% | 5 (26.3%) | 73.7% | Parking constraints |
| `english_menu` | 0 (0.0%) | 100.0% | 0 (0.0%) | 100.0% | English menu constraints |
| `english_speaking_staff` | 0 (0.0%) | 100.0% | 0 (0.0%) | 100.0% | English staff constraints |
| `english_tea_experience` | 0 (0.0%) | 100.0% | 0 (0.0%) | 100.0% | English tea experience constraints |
| `english_website` | 3 (1.4%) | 98.6% | 3 (15.8%) | 84.2% | English website constraints |

## 5. Key findings

- All 219 candidates have Korean names and districts; 218 have road-name addresses. Basic identification coverage is relatively strong.
- Detail rows exist for 26/219 venues (11.9%). A detail row does not imply completeness of its attributes.
- Classified venues have higher opening-hour (94.7%), menu (68.4%), and phone (84.2%) coverage than the overall pool, making them promising pilot candidates subject to evidence and freshness checks.
- Canonical operating status and price ranges have 0% coverage in both populations. Item-level prices and unverified observations may exist elsewhere; zero canonical coverage does not establish a total absence of price data.
- English names and most English-support attributes have 0% coverage. An official English name is not required for Korean recommendations or for generating an English-language answer. English-language experience availability must be confirmed for relevant requests.
- The base schema provides limited dedicated storage for atmosphere, rest and conversation suitability, cultural activities, tea expertise, programme-level experiences, and the eight existing evaluation criteria. Inspect existing evidence before extending the model. No missing rate was calculated for fields that do not exist.

## 6. Proposed improvement priorities

| Priority | Attributes to examine | Reason |
|---|---|---|
| 1 — Eligibility | category, business_status, name and address | Establish venue identity, tea relevance and operating status |
| 2 — Core recommendation data | menu, tea types, item-level prices, hours and closing days, evidence for the eight existing criteria | General and experience-focused recommendations |
| 3 — Query-specific constraints | distance, reservations, parking, programme-specific English support | Necessary when requested |
| 4 — Supplementary information | English name, phone, website, alternative address | User convenience and source checks |

This is a proposal, not equivalent to SQL NOT NULL constraints. Query-level requirements depend on user wording. High missingness alone does not justify deleting or filling a field.

## 7. Next steps

1. Inspect the field distribution and review status of evidence and enrichment candidates, and examine the existing canonical menu JSON structure.
2. Assess reusable information and finalise field purposes and classifications as required, conditionally required, optional, processing-related, or metadata.
3. Map the eight existing evaluation criteria to factual attributes and evidence before designing physical schema extensions.
4. Review the 19 classified venues and validate additional unclassified candidates as needed to select 20–30 pilot venues.
5. Re-measure coverage and verification status using comparable methods after enrichment.

This documents the pre-improvement baseline; it does not claim that the database or implementation has been modified.

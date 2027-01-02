# Tea-Express — Recommendation Requirements

- Status: requirements design draft (prior to implementation and data validation)
- Scope: database quality improvement and V5 natural-language recommendation
- Purpose: derive recommendation data requirements from user queries and establish a reference for the database audit and future schema improvements.

## 1. System purpose and scope

Tea-Express is an AI system designed to recommend tea houses and tea-related experiences in South Korea based on a user's location, preferences, visit purpose, and constraints. It retains its focus on tea culture and experiences while extending its planned capabilities to information retrieval, constraint-based search, price comparisons, and complex natural-language queries.

V5 aims to interpret free-form requests beyond predefined scenarios and retrieve additional information when the database is insufficient. This document defines the intended scope, not a claim that all capabilities have already been implemented.

## 2. Existing recommendation criteria

The eight existing evaluation criteria remain central to Tea-Express.

| Criterion | Evaluation objective | Examples of supporting data |
|---|---|---|
| `tea_walk` | Can visitors combine tea with a walk? | Nearby walking routes, attractions, pedestrian connections |
| `tea_exhibition_craft` | Can visitors combine tea with exhibitions or crafts? | Exhibitions, craft spaces, programmes |
| `rest` | Is the venue suitable for relaxation? | Atmosphere, noise, seating |
| `conversation_company` | Is the venue suitable for conversation with others? | Seating layout, spatial characteristics, reviews |
| `korean_tea_learning` | Can visitors learn about Korean traditional tea? | Education, tea explanations, programmes |
| `korean_tea_experience` | Can visitors experience Korean traditional tea culture? | Tea ceremonies, traditional tea experiences |
| `tea_expertise` | Does the venue demonstrate tea expertise? | Specialist menus, tea varieties, expert information |
| `guided_tasting` | Can visitors participate in guided tea tasting? | Guided tasting programmes, operating conditions |

Detailed evaluation rules remain governed by the existing rulebook. These data items are examples of potentially relevant evidence, not sufficient conditions on their own.

## 3. User query types

The following 26 queries are examples for database requirements analysis, not a performance benchmark or ground-truth dataset.

### A. Information Retrieval

| ID | Example query | Required information |
|---|---|---|
| A01 | What tea houses are there in Insa-dong? | Venue name, address, category |
| A02 | What are Tteulgwadawon’s opening hours? | Opening hours, closing days |
| A03 | What teas does Namu Sae Tea House serve? | Menu, tea varieties |
| A04 | Can I make a reservation at Osulloc? | Branch, reservation availability |
| A05 | Is parking available at this tea house? | Parking information |

### B. Constraint-based Search

| ID | Example query | Required information |
|---|---|---|
| B01 | Find places serving traditional tea in Insa-dong. | Location, tea types |
| B02 | Where can I drink tea for KRW 10,000 or less? | Item-level menu prices |
| B03 | Which tea houses are open now? | Opening hours, closing days, business status |
| B04 | Where can I take part in a tea ceremony in English? | Experience programmes, programme-specific English support |
| B05 | Find places specialising in pu-erh tea. | Tea types, evidence of expertise |

### C. Preference-based Recommendation

| ID | Example query | Required information |
|---|---|---|
| C01 | Recommend a quiet tea house where I can relax alone. | Atmosphere, suitability for relaxation |
| C02 | Where can I chat with a friend over tea? | Conversation suitability, seating |
| C03 | Recommend a tea house with a traditional Korean atmosphere. | Interior, traditional characteristics |
| C04 | I want to enjoy tea and cultural activities together. | Exhibitions, crafts, relevant spaces |
| C05 | I want to learn about tea in depth. | Expertise, education, tasting |
| C06 | I want to introduce Korean tea culture to a foreign friend. | Traditional tea, experiences, language support |

### D. Comparative & Ranking Query

| ID | Example query | Required information |
|---|---|---|
| D01 | What is the cheapest tea house in Insa-dong? | Comparable tea menu prices |
| D02 | Which tea house is closest to Gyeongbokgung Palace? | Reference location, venue coordinates or route distance |
| D03 | Which venue offers the widest variety of teas? | Menu scope, tea types and counts |
| D04 | Compare Tteulgwadawon and Namu Sae Tea House. | Shared comparison attributes |
| D05 | Recommend three good places for a tea ceremony. | Experience information, evaluation evidence |

### E. Complex Query

| ID | Example query | Required information |
|---|---|---|
| E01 | Find an affordable, quiet tea house in Ikseon-dong where I can chat with a friend. | Location, atmosphere, price, conversation suitability |
| E02 | Where in Insa-dong can I enjoy an exhibition and traditional tea? | Location, exhibitions, traditional tea |
| E03 | I want to take part in a tea ceremony in English with a foreign friend. | Programme-specific English support, experience details |
| E04 | Recommend a place to relax alone after walking around Bukchon. | Location, walking environment, relaxation suitability |
| E05 | Find a quiet tea house serving green tea for KRW 15,000 or less. | Green tea menu prices, atmosphere |

## 4. Roles of user conditions

| Condition type | Meaning | Example |
|---|---|---|
| Hard Constraint | A compulsory condition | Located in Insa-dong; green tea costs no more than KRW 15,000 |
| Soft Preference | A desirable but non-compulsory condition | Quiet atmosphere |
| Ranking Objective | A criterion used to rank candidates | Lowest price |
| Additional Information | Supporting information to provide | Phone number, website |

The role of an attribute depends on the user's wording. A candidate with an unverified hard constraint must not be treated as satisfying that constraint. Uncertainty about a preference must be preserved when evidence is insufficient.

## 5. Data domains

| Domain | Information needed | Intended use |
|---|---|---|
| Identification | Venue ID, name, branch, category | Entity identification and eligibility |
| Location | Address, administrative area, coordinates | Geographic filtering and distance comparison |
| Business Operation | Opening hours, closing days, business status | Visit feasibility |
| Tea & Menu | Tea varieties, item names, prices (KRW), and serving units | Constraint-based search and price comparison |
| Atmosphere | Quietness, traditional atmosphere, cosiness | Preference-based recommendation |
| Visit Purpose | Suitability for rest, conversation, solo visits | Purpose-based recommendation |
| Culture | Exhibitions, crafts, related cultural spaces | Cultural recommendations |
| Tea Experience | Tea ceremonies, tastings, educational programmes | Experience recommendations |
| Tea Expertise | Specialist menus, experts, tea explanations | Expertise evaluation |
| Facilities | Seating, parking, reservations | Convenience constraints |
| Language Support | Venue- and programme-specific foreign-language support | International visitors and experiences |
| Evidence | Source URLs, relevant evidence, verification status | Verification of facts and evaluations |
| Temporal Metadata | Collection date, source update date, verification date | Freshness and reproducibility |

These are logical data requirements, not a list of physical SQL columns. Existing fields, separate tables, and attribute records should be considered after auditing the current database.

## 6. Interpretation and comparison safeguards

| Requirement | Handling principle |
|---|---|
| Cheapest tea house | Specify a comparable metric (e.g. lowest confirmed tea menu price), price unit (KRW), serving unit, menu scope, and verification date. Missing prices are not zero. Avoid claiming a market-wide minimum without sufficient coverage. |
| Quiet venue | Treat quietness as an evidence-backed observation, not a permanent guarantee. |
| Tea expertise | Apply the existing evaluation rules and examine supporting evidence rather than relying solely on a specialist label. |
| Closest venue | Specify the reference location and distinguish straight-line distance from route distance. |
| Open now | Check Korean local time, opening hours, closing days, and recent operating information. Communicate uncertainty when needed. |
| English support | Distinguish general venue-level support from English support for a particular experience. |
| Missing or conflicting data | Preserve unknown status and distinguish it from confirmed negative information. |
| Insufficient results | Consider additional retrieval and, if unresolved, provide only supported results or explain limitations. |

## 7. Design principles

- **Requirement-driven design:** derive data needs from user queries.
- **Evidence grounding:** retain support for factual and recommendation claims.
- **Data provenance:** record sources and collection or verification dates.
- **Missing value awareness:** distinguish unknown information from confirmed negative facts.
- **Extensibility:** accommodate new query types and recommendation attributes.
- **Reusability:** consider shared data access across architectures.
- **Reproducibility:** record dataset versions and experimental conditions.
- **Cost efficiency:** minimise unnecessary searches and repeated calls.

## 8. Next steps

1. Audit the current SQLite database, schema.sql, data_dictionary.md, and README.
2. For each requirement, assess existing field support, intended use, missingness, provenance, and verification status.
3. Classify fields as required, conditionally required, optional, processing-related, or metadata; map them to the eight existing criteria.
4. Finalise missing-value and conflict policies, and design schema changes and migration.
5. Select 20–30 relatively data-rich venues and enrich them to support actual recommendation tests.

Physical schemas, actual field names, field-level requiredness, and collection results remain provisional until the current database and implementation have been inspected.

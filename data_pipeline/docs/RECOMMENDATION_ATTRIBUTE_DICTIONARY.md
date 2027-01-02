# Tea-Express — Recommendation Attribute Dictionary

- Status: logical data design draft (before SQL or database changes)
- Purpose: define the factual attributes and evidence needed for recommendations without changing the existing V4 evaluation criteria.
- Related documents: [Recommendation Requirements](RECOMMENDATION_REQUIREMENTS.md), [Database Audit](DATABASE_AUDIT.md)
- Reference: `../../04-multi-agent/tea_search_Multi_agenticAI/principles/evaluation_criteria.txt`, `evaluation.txt`, and `reviewer.txt` in the same principles directory.

## 1. Design principles

- Separate establishment facts, source evidence, agent evaluations, and semantic review outcomes.
- Factual attributes support the eight criteria but must not automatically determine an evaluation based on a single attribute.
- Preserve the existing criterion identifiers, required conditions, statuses and evidence strengths.
- Logical attributes do not necessarily correspond to individual SQL columns.
- Review the 19 classified venues within the 219 candidates and validate additional unclassified venues as needed to select 20–30 pilot venues.
- Examine the existing 264 evidence records and 296 unverified candidates before gathering missing information. Do not promote candidates to confirmed facts without verification.

## 2. Common field roles and priorities

Database-required fields differ from recommendation-required information. For example, a NOT NULL parking status containing unknown cannot fulfil a parking requirement.

| Type | Existing or required fields | Handling |
|---|---|---|
| Identification | tea_house_id, name_ko or name_en, address or coordinate pair | Preserve existing constraints |
| Eligibility | category, business_status | Prioritise venue relevance for the pilot; require timely operating evidence for current-operation requests |
| Core recommendation data | menu, tea types, item-level prices, facts and evidence supporting the eight criteria | Prioritise according to pilot objectives |
| Query-dependent requirements | location, hours, closing days, price, distance, reservations, parking, language support | Required when dictated by the user query |
| Supplementary information | English name, phone, website, alternative address | Provide confirmed information without excluding candidates solely due to missing values |
| Processing | coordinates, normalised address, provider IDs | Geographic and distance filtering, entity resolution |
| Management and verification | source_url, quote, checked_at, collected_at, other provenance and verification status | Trace evidence and changes |

Specify the comparison metric, tea menu price (KRW), serving unit, and menu scope when comparing prices. Distinguish straight-line distance from actual pedestrian connections. District or road-name information alone does not establish a neighbourhood boundary or walkable connection.

## 3. Required conditions and data by existing criterion

| Scenario | Criterion | Existing required conditions | Facts to collect (logical keys) |
|---|---|---|---|
| S2 | tea_walk | Tea-centred venue + actual walkable connection | tea_centric_venue; nearby_destination and walking_connection |
| S2 | tea_exhibition_craft | Tea-centred venue + accessible related cultural venue | tea_centric_venue; cultural_venue, onsite_cultural_activity; walking_connection |
| S3 | rest | Seated tea drinking with the ability to remain + at least one of comfort, quietness or leisurely stay | dine_in_seating; quiet_environment; seating_comfort; relaxed_stay; stay_restriction, crowding |
| S3 | conversation_company | Space for at least two people + conversation suitability | group_seating; conversation_friendly; seating_layout; conversation_restriction |
| S4 | korean_tea_learning | Korean tea explanations + information that helps visitors understand tea | korean_tea_context; korean_tea_explanation; explanation_topics; guidance_format |
| S4 | korean_tea_experience | More than ordering tea, in a Korean tea culture context + visitor participation | korean_tea_context; hands_on_tea_activity; experience_program; participation_method |
| S5 | tea_expertise | Specialist tea information + explanation or guidance accessible to visitors | tea_specialist_information; visitor_tea_guidance; guidance_topics; guidance_format |
| S5 | guided_tasting | Comparison of at least two teas OR a structured guided experience exploring taste, aroma or characteristics | comparative_tasting; guided_sensory_tasting; tasting_format; tasting_program |

Preserve the strong and moderate boundaries in the existing rulebook. The logical keys represent relevant facts, not an assertion that every example key must be fulfilled simultaneously.

### 3.1. Evidence boundaries

| Criterion | Examples of direct evidence | Insufficient on its own | Examples of explicit negative evidence |
|---|---|---|---|
| tea_walk | Specific walking destination, actual walkable route/distance, tea-centred venue | Neighbourhood name or traditional alleys | Vehicle travel required or poor pedestrian access |
| tea_exhibition_craft | On-site exhibition/crafts or concretely walkable cultural venue | Artistic neighbourhood or craft atmosphere | Explicitly inaccessible or difficult connection |
| rest | Seated use and explicit quietness, comfort or leisurely stay | Cosy or pleasant atmosphere | Takeaway focus, excessive crowding, time limits |
| conversation_company | Seating for two or more and explicit conversation suitability | Generic date or friend recommendation | Single-person seating focus, conversation restriction |
| korean_tea_learning | Explanation of Korean tea types, origin, history, processing, brewing or culture | Traditional tea sales, decor, self-brewing alone | Explicit absence of explanations or information |
| korean_tea_experience | Korean tea cultural context and hands-on ceremony or class | Traditional decor, tea menu, generic self-brewing | Explicitly ordinary ordering only, no experience |
| tea_expertise | Visitor-facing specialist guidance on origin, cultivar, processing, brewing, or curation | Many teas, premium branding, growing or producing tea | Explicit absence of specialist guidance |
| guided_tasting | Comparative sets, sequential tastings, or guided sensory exploration | Staff recommendations or ordinary menu descriptions | Explicit absence of comparative or guided tasting |

Omission from a webpage is not direct negative evidence. Nearby-venue evidence is applicable only to tea_walk and tea_exhibition_craft, and the actual relationship, accessibility and facility identity must be established.

## 4. Logical attribute dictionary

These are proposed keys and value shapes, not physical SQL definitions. Confirmed true/false represents positive/negative facts; use unknown where information is unconfirmed. Structured observations can be partial and should retain supporting evidence.

| Attribute key | Value shape | Meaning/use |
|---|---|---|
| tea_centric_venue | status | Whether tea is central to the venue |
| nearby_destination | place information: name, type, location | Individual walking or cultural destinations |
| cultural_venue | place information | Identity and location of exhibition, craft or cultural space |
| onsite_cultural_activity | status and activity description | Cultural activity in the same space |
| walking_connection | relationship: origin, destination, distance/time, route type, connectivity | Actual walking connection, distinct from straight-line distance |
| dine_in_seating | status | Visitors can sit and drink tea |
| quiet_environment | status and observation context | Quietness; consider time and crowding |
| seating_comfort | status and description | Comfortable seating or staying environment |
| relaxed_stay | status and description | Opportunity for leisurely stay |
| stay_restriction, crowding | status and conditions | Time limits, cramped spaces, crowding |
| group_seating | status and group size | Seating for two or more |
| conversation_friendly | status and description | Direct evidence of conversation suitability |
| seating_layout | structured description | Seating and table arrangements |
| conversation_restriction | status and description | Explicit conversation limitations |
| korean_tea_context | status and description | Actual relationship to Korean tea and tea culture |
| korean_tea_explanation | status and description | Explanation helping visitors understand Korean tea |
| explanation_topics | list | Tea types, origin, processing, brewing, history, culture |
| guidance_format | type and description | Menu, materials, staff or tea master guidance |
| hands_on_tea_activity | status and description | Direct visitor participation |
| experience_program | programme reference | Experience and its operating conditions |
| participation_method | description | Actions visitors actually perform |
| tea_specialist_information | status and detailed description | Specialist tea information |
| visitor_tea_guidance | status and description | Specialist guidance provided to visitors |
| guidance_topics | list | Content of actual guidance |
| comparative_tasting | status and description | Comparison of two or more teas |
| guided_sensory_tasting | status and description | Guided exploration of taste, aroma or characteristics |
| tasting_format | type and description | Comparative set, course, small tastings |
| tasting_program | programme reference | Tasting programme and operating conditions |
| english_learning_support | status and conditions | English explanations for the Korean tea learning activity |
| english_experience_support | status and conditions | English delivery of the Korean tea experience |

English accessibility is required only for the original S4 scenario and is separate from the eight criterion statuses. A general English menu, website or English-speaking staff does not establish programme-specific English guidance. For V5 free-form requests, apply language constraints to the activity the user requests.

## 5. Proposed storage domains

| Storage domain | Role |
|---|---|
| tea_houses, place_sources, tea_house_details | Preserve canonical venue, provider, operating and facility information |
| tea_menu_items | Item name, item category, tea type, price (KRW), serving unit, update timestamp |
| tea_house_attributes (proposed) | Venue characteristics and atomic factual observations/current status; distinguish repeated values |
| tea_experience_programs (proposed) | Programme name, experience/learning/tasting type, participation, Korean tea context, language, reservation conditions, price, operating period/status |
| Nearby destinations and connections (design review) | Retain venue-to-destination relationships without confusing venue and nearby facility information |
| detail_evidence (extension under review) | Evidence for facts, programmes, and menu items; design keys and constraints supporting multiple evidence links |
| enrichment_candidates | Preserve unverified observations and link to approved facts only after review |
| evaluations / evaluation_evidence (future) | Run-level evaluations of eight criteria, evidence, rule version, review outcomes; not permanent venue facts |

Preserve the existing menu JSON until migration and compatibility are confirmed. Do not fabricate prices or tea types absent from a menu name. Do not collapse programmes with different accessibility or reservation conditions into one venue-wide status. Physical table names, keys, types and constraints remain subject to the next design stage.

## 6. Evidence and verification requirements

| Area | Requirement |
|---|---|
| Observation | Preserve the entity, menu item, programme or nearby place, attribute, observed value and scope |
| Source | Original source_url and source type; retain traceable records of direct confirmation or public data |
| Quotation | Use text actually observed; do not present search summaries as verified quotations |
| Branch attribution | Confirm the specific branch; do not confirm facts when addresses conflict |
| Time | Distinguish retrieved_at/collected_at, published_on (may be unknown), checked_at, programme validity and current availability |
| Verification | Keep original-text verification, branch attribution, freshness and semantic review distinct |
| Conflicts | Retain original observations; avoid unsupported conclusions before resolving conflicts |

Keep factual availability (yes/no/unknown), source verification and evaluation status (supported/contradicted/unknown) separate. Reviewer pass/fail/uncertain reflects semantic consistency, not independent webpage verification. English accessibility is outside the existing V4 Reviewer input; do not claim independent review beyond what was actually performed.

## 7. Existing agent contract compatibility

- Retain the eight V4 criteria. The existing contract evaluates each exactly once per candidate.
- Supported and contradicted require directly relevant strong or moderate evidence. Weak clues mean unknown/weak; no relevant evidence means unknown/none.
- For unknown/none, use the existing output contract's null quote and source_url.
- When observations conflict, avoid supported/contradicted until sufficient evidence establishes a conclusion.
- If multiple evidence records are stored, preserve compatibility with the current single quote/source_url interface or explicitly document and test contract changes.
- V5 may consider selecting criteria according to user intent, while preserving V4's existing eight-criterion behaviour.

## 8. Next steps

1. Finalise the logical attributes and field classifications.
2. Elaborate the missingness and verification model while retaining NULL/unknown/no/0 distinctions; distinguish not collected, not found, conflicting and source-unverified observations.
3. Inspect the final database DDL, migrations, loaders, lookup code and tests before designing the physical schema.
4. Synchronise documentation and SQL, and test changes in a new snapshot while preserving the original DB.
5. Review evidence and enrich the selected pilot venues.

This document is a proposed data design based on the existing rulebook, not evidence that the underlying code, database or evaluation results have been modified.

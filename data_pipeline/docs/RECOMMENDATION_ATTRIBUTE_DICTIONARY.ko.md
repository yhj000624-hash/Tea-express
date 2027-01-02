# Tea-Express — 추천 속성 정의서

- 상태: 논리적 데이터 설계 초안 (SQL 및 DB 변경 전)
- 목적: 기존 V4 평가 기준을 변경하지 않고, 추천에 필요한 사실과 근거의 수집·저장 기준을 정의한다.
- 관련 문서: [추천 요구사항](RECOMMENDATION_REQUIREMENTS.ko.md), [DB 품질 점검](DATABASE_AUDIT.ko.md)
- 기준 파일: `../../04-multi-agent/tea_search_Multi_agenticAI/principles/evaluation_criteria.txt`, `evaluation.txt`, `reviewer.txt` (동일 principles 폴더)

## 1. 설계 원칙

- 매장에 관한 사실, 원문 근거, Agent의 평가, Reviewer의 의미 검토 결과를 분리한다.
- 사실 속성은 기존 8개 criterion과 연결되지만 단일 속성으로 평가 결과를 자동 확정하지 않는다.
- 기존의 criterion 명칭, required_conditions, 판단 상태 및 근거 강도는 그대로 유지한다.
- 추천 속성은 논리적 정의이며, 모든 속성을 반드시 독립 SQL 컬럼으로 만들 필요는 없다.
- 기존 219개 후보 중 분류가 완료된 19개를 검토하고, 필요하면 미분류 후보를 추가 검증해 20~30개 실험용 매장을 선정한다.
- 기존 근거 264건과 미검증 후보 296건을 먼저 살펴보고, 관련 근거가 없는 항목을 추가 수집한다. 후보를 확인 없이 확정 데이터로 승격하지 않는다.

## 2. 공통 필드의 역할과 우선순위

DB 저장 필수와 추천 조건 필수는 별개이다. 예를 들어 주차 상태가 NOT NULL이더라도 unknown이면 주차 가능 조건을 충족한 것이 아니다.

| 유형 | 기존/필요 필드 | 처리 기준 |
|---|---|---|
| 식별 필수 | tea_house_id, name_ko 또는 name_en, 주소 또는 좌표 쌍 | 기존 제약 유지 |
| 추천 대상 검증 | category, business_status | 실험용 추천 후보의 실제 찻집 여부 확인 우선; 현재 운영 관련 질문에는 최신 운영 근거 필요 |
| 핵심 추천 데이터 | menu, 차 종류, 항목별 가격, 8개 기준의 사실 및 근거 | 초기 실험 목표에 맞춰 우선 보강 |
| 요청별 필수 | 지역, 영업시간, 휴무일, 가격, 거리, 예약, 주차, 언어 지원 | 사용자 조건에 따라 필수 여부 결정 |
| 부가 정보 | 영문명, 전화번호, 홈페이지, 보조 주소 | 확인된 정보 제공; 결측만으로 추천 후보 제외하지 않음 |
| 데이터 처리 | 좌표, 정규화 주소, 출처별 ID | 지역·거리 조건 또는 개체 식별에 활용 |
| 관리 및 검증 | source_url, quote, checked_at, collected_at, 기타 출처·검증 상태 | 근거 및 변경 이력 추적 |

가격을 비교할 때는 항목별 차 메뉴 가격(KRW), 제공 단위 및 비교 범위를 명시한다. 거리의 경우 직선거리와 실제 도보 연결성을 구분한다. 구/도로명만으로 특정 동네의 경계나 도보 연결성을 입증하지 않는다.

## 3. 기존 기준별 필수 조건과 필요 데이터

| 시나리오 | Criterion | 기존 필수 조건 | 확인할 사실 및 속성 (논리적 키) |
|---|---|---|---|
| S2 | tea_walk | 차 중심 공간 + 실제 도보 연결 가능 | tea_centric_venue; nearby_destination 및 walking_connection |
| S2 | tea_exhibition_craft | 차 중심 공간 + 실제 연결 가능한 문화 공간 | tea_centric_venue; cultural_venue, onsite_cultural_activity; walking_connection |
| S3 | rest | 앉아 차를 마시며 머무를 수 있음 + 편안함·조용함·여유로운 체류 중 하나 이상 | dine_in_seating; quiet_environment; seating_comfort; relaxed_stay; stay_restriction, crowding |
| S3 | conversation_company | 2인 이상 이용 가능 + 대화 적합성 | group_seating; conversation_friendly; seating_layout; conversation_restriction |
| S4 | korean_tea_learning | 한국차 관련 설명 + 이해를 돕는 정보 제공 | korean_tea_context; korean_tea_explanation; explanation_topics; guidance_format |
| S4 | korean_tea_experience | 단순 주문 이상의 한국차 문화 경험 + 방문객 직접 참여 | korean_tea_context; hands_on_tea_activity; experience_program; participation_method |
| S5 | tea_expertise | 전문 차 정보 + 방문객에게 제공되는 설명·안내 | tea_specialist_information; visitor_tea_guidance; guidance_topics; guidance_format |
| S5 | guided_tasting | 둘 이상의 차 비교 또는 맛·향·특징 탐색을 위한 구성된 안내형 시음 | comparative_tasting; guided_sensory_tasting; tasting_format; tasting_program |

기존 Rulebook의 strong/moderate 충족 범위를 보존한다. 표의 키는 수집에 필요한 사실을 나타내며 모든 예시 키가 동시에 필요한 것은 아니다.

### 3.1. 판정 근거의 범위와 주의 사항

| Criterion | 직접 확인할 근거 예시 | 단독으로 충분하지 않은 근거 | 명시적 반대 근거 예시 |
|---|---|---|---|
| tea_walk | 구체적 산책 목적지, 실제 도보 거리·동선과 차 중심 공간 | 인사동·한옥 골목 등의 지역적 단서 | 차량 이동 필요 또는 불량한 보행 환경 |
| tea_exhibition_craft | 동일 공간 전시·공예 또는 구체적 도보 연결, 문화 공간 | 예술적인 동네, 공예 분위기 | 접근 불가능 또는 연결 곤란 |
| rest | 좌석 이용과 조용함·편안함·여유로운 체류에 대한 설명 | 아늑함, 좋은 분위기 | 테이크아웃 위주, 과도한 혼잡, 체류 제한 |
| conversation_company | 2인 이상 이용 및 담소에 적합하다는 명시적 설명 | 데이트 추천, 친구 방문 추천 | 1인 좌석 위주, 대화 제한 |
| korean_tea_learning | 한국차 종류·산지·역사·제다·우림법 등에 대한 설명 또는 자료 | 한국차 판매, 전통 인테리어, 직접 우림만 확인 | 설명·정보 제공이 없음을 명시 |
| korean_tea_experience | 한국차 문화 맥락과 직접 참여 가능한 다도·다례·차문화 클래스 | 한옥, 전통차 메뉴, 일반 셀프 우림 | 별도 체험 없이 일반 주문만 운영함을 명시 |
| tea_expertise | 방문자 대상 산지·품종·제다·우림 안내 또는 전문 큐레이션 | 차 종류가 많음, 프리미엄, 직접 재배·제조 | 전문 설명이나 안내가 없음을 명시 |
| guided_tasting | 비교 시음 세트, 순차 시음, 안내형 맛·향 탐색 프로그램 | 추천 메뉴, 일반 메뉴 설명 | 비교·안내형 시음이 없음을 명시 |

서비스가 웹페이지에 언급되지 않는다는 사실은 직접적인 반대 근거가 아니다. 주변 장소 근거는 tea_walk와 tea_exhibition_craft에만 사용하며, 실제 연결성과 시설의 소속·위치를 확인한다.

## 4. 논리적 추천 속성 사전

아래는 저장 후보 키와 값 형태의 제안이다. 독립 컬럼 수를 불필요하게 늘리지 않도록 실제 SQL 구조는 별도로 결정한다. true/false는 확인된 긍정/부정을 뜻하며 확인되지 않은 경우에는 unknown으로 표현한다. 구조화된 관측은 부분 정보를 허용하고, 원문 근거와 함께 관리한다.

| 속성 키 | 값 형태 | 의미/사용 |
|---|---|---|
| tea_centric_venue | 상태 | 차가 중심인 공간 여부 |
| nearby_destination | 장소 정보(이름, 유형, 위치) | 산책·문화 목적지별 관측 |
| cultural_venue | 장소 정보 | 전시·공예·문화시설의 정체성과 위치 |
| onsite_cultural_activity | 상태 및 활동 설명 | 같은 공간의 문화 활동 여부 |
| walking_connection | 관계 정보(출발지, 목적지, 거리/시간, 경로 유형, 연결성) | 실제 도보 연결 평가; 직선거리와 도보 거리 구분 |
| dine_in_seating | 상태 | 앉아서 차를 마실 수 있는지 |
| quiet_environment | 상태 및 관측 맥락 | 조용함; 방문 시점 및 혼잡 상황 고려 |
| seating_comfort | 상태 및 설명 | 편안한 좌석 또는 체류 환경 |
| relaxed_stay | 상태 및 설명 | 여유롭게 체류할 수 있는지 |
| stay_restriction, crowding | 상태 및 조건 | 체류 제한, 협소함, 혼잡 등 |
| group_seating | 상태 및 인원 | 2인 이상 이용 가능 여부 |
| conversation_friendly | 상태 및 설명 | 대화 적합성에 관한 직접 근거 |
| seating_layout | 구조화된 설명 | 좌석·테이블 구성 |
| conversation_restriction | 상태 및 설명 | 명시적인 대화 제약 |
| korean_tea_context | 상태 및 설명 | 한국차·한국 차문화와 관련된 실제 내용 |
| korean_tea_explanation | 상태 및 설명 | 한국차에 관한 이해를 돕는 설명 |
| explanation_topics | 항목 목록 | 종류, 산지, 제다, 우림, 역사, 문화 등 |
| guidance_format | 유형 및 설명 | 메뉴·자료·직원·티마스터 등 제공 방식 |
| hands_on_tea_activity | 상태 및 설명 | 방문객의 직접 참여 활동 |
| experience_program | 프로그램 참조 | 체험 프로그램 및 운영 조건 |
| participation_method | 설명 | 실제로 방문자가 수행하는 행동 |
| tea_specialist_information | 상태 및 세부 설명 | 산지·품종·제다·우림 등 전문 정보 |
| visitor_tea_guidance | 상태 및 설명 | 방문객 대상 전문 설명·안내 |
| guidance_topics | 항목 목록 | 실제 안내 내용 |
| comparative_tasting | 상태 및 설명 | 둘 이상의 차 비교 시음 |
| guided_sensory_tasting | 상태 및 설명 | 맛·향·특징 탐색을 위한 안내형 시음 |
| tasting_format | 유형 및 설명 | 비교 세트, 코스, 소량 시음 등 |
| tasting_program | 프로그램 참조 | 시음 프로그램 및 운영 조건 |
| english_learning_support | 상태 및 조건 | 해당 한국차 학습 활동의 영어 설명 |
| english_experience_support | 상태 및 조건 | 해당 한국차 체험의 영어 진행 |

영어 지원은 기존 S4에서만 필수이며 8개 criterion의 판단 상태와 독립적으로 관리한다. 일반 영어 메뉴·영문 웹사이트·영어 가능 직원은 특정 프로그램의 영어 안내를 입증하지 않는다. V5 자유 질의에서는 사용자가 영어 지원을 요구한 활동에 조건을 적용한다.

## 5. 저장 구조 제안

| 저장 영역 | 역할 |
|---|---|
| tea_houses, place_sources, tea_house_details | 기존 대표 매장 및 출처·운영·편의시설 정보 유지 |
| tea_menu_items | 메뉴명, 메뉴 유형, 차 종류, 가격(KRW), 제공 단위, 업데이트 시점 |
| tea_house_attributes (제안) | 매장 특성 및 원자적 사실의 관측/현재 상태; 반복되는 다중 값은 구분 |
| tea_experience_programs (제안) | 프로그램별 명칭, 체험/학습/시음 유형, 참여 방식, 한국차 맥락, 언어, 예약 조건, 가격, 운영 기간/상태 |
| 주변 장소와 연결 정보 (설계 검토) | 찻집과 산책·문화 목적지 사이의 관계를 보존; 매장 자체와 주변 시설을 혼동하지 않음 |
| detail_evidence (확장 검토) | 사실/프로그램/메뉴 항목별 근거; 여러 근거와 연결 가능하도록 키·제약 설계 |
| enrichment_candidates | 미검증 관측 후보를 유지하고 검토 후 승인된 사실에 연결 |
| evaluations / evaluation_evidence (향후) | 실행별 8개 평가와 평가 근거, 규칙 버전 및 검토 결과; 영구적인 장소 사실로 취급하지 않음 |

기존 menu JSON은 마이그레이션 및 호환성이 확인될 때까지 보존한다. 예를 들어 기존 문자열 메뉴명에서 알 수 없는 가격, 차 종류를 임의로 채우지 않는다. 프로그램 여러 개를 하나의 매장 단위 영어 지원이나 예약 불가 값으로 합치지 않는다. 실제 테이블명·키·자료형·제약은 다음 물리적 설계에서 확정한다.

## 6. 근거 및 검증 요구사항

| 구분 | 필요한 정보/원칙 |
|---|---|
| 사실 관측 | 어떤 매장 또는 메뉴/프로그램/주변 장소에 대한 어떤 속성인지, 관측값과 범위를 보존 |
| 출처 | 원본 source_url, 출처 유형; 직접 확인/공공자료는 기존 추적 가능한 기록을 유지 |
| 원문 | 실제 확인한 quote를 사용하며 검색 요약을 원문으로 허위 인용하지 않음 |
| 지점 확인 | 동일 브랜드라도 지점 일치 여부를 확인; 주소 충돌 시 확정 금지 |
| 시점 | retrieved_at/collected_at, published_on(미확인 허용), checked_at, 프로그램 유효 기간과 현재 상태를 구분 |
| 근거 신뢰성 | 원문 확인 여부, 지점 일치 여부, 현재성 및 의미 검토를 별도로 관리 |
| 정보 충돌 | 원본 관측을 보존하고 추가 확인 전 단정하지 않음 |

기존 근거 상태의 세 축을 혼동하지 않는다: 사실의 availability(yes/no/unknown 등), 원문/출처 검증 상태, 평가의 supported/contradicted/unknown. Reviewer pass/fail/uncertain는 의미적 일관성 검토 결과이며 독립적인 웹페이지 확인을 뜻하지 않는다. 영어 지원은 기존 V4 Reviewer 입력 범위 밖이므로 실제 수행한 검증을 넘어선 독립 리뷰를 주장하지 않는다.

## 7. 기존 Agent Contract 호환성

- V4의 8개 기준은 변경하지 않는다. 기존 평가 Contract는 후보당 각 기준을 한 번씩 평가한다.
- supported/contradicted에는 strong 또는 moderate의 직접 관련 근거가 필요하다. 약한 관련성만 있으면 unknown/weak, 관련 근거가 없으면 unknown/none이다.
- unknown/none의 quote와 source_url은 기존 Output Contract의 null 표현을 따른다.
- 서로 다른 관측이 충돌하면 충분한 판단 근거가 확인되기 전까지 supported/contradicted를 확정하지 않는다.
- 추후 다중 근거 저장이 가능해지면 기존 단일 quote/source_url 인터페이스와 호환되거나 필요한 Contract 변경을 명시하고 테스트한다.
- V5는 사용자 요청에 필요한 기준을 선택할 수 있는 방향을 검토하되 기존 V4의 전체 8개 평가 동작을 몰래 변경하지 않는다.

## 8. 다음 단계

1. 이 논리적 속성 정의 및 필드 분류를 확정한다.
2. 기존 NULL/unknown/no/0 처리 정책을 유지하면서 미수집, 미발견, 충돌, 원문 미검증 등 상태 모델을 구체화한다.
3. 실제 최종 DB의 DDL과 마이그레이션, 로더, 조회 코드, 테스트를 확인한 후 물리적 스키마를 설계한다.
4. 문서와 SQL을 동기화하고 기존 DB를 보존한 새 스냅샷에서 검증한다.
5. 초기 실험용 매장에 근거 검토 및 상세 정보 보강을 적용한다.

현재 문서는 기존 Rulebook을 기반으로 새롭게 제안한 데이터 설계이며 실제 코드, DB 구조, 평가 결과가 변경되었다는 의미는 아니다.

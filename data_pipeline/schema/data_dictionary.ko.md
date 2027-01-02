# Tea-Express 데이터 사전

[English](./data_dictionary.md) | **한국어**

- 버전: 0.3.0
- 최초 작성일: 2026-12-25
- 최종 수정일: 2027-01-02
- 상태: 구현 및 개선 진행 중
- 데이터베이스: SQLite

## 1. 개요

본 문서는 Tea-Express 데이터베이스의 필드, 데이터 타입, 제약조건, 데이터 출처 및 결측값 처리 기준을 정의한다.

대표 매장 정보, 출처별 데이터, 상세 속성, 수집 메타데이터 및 근거 정보를 분리하여 관리한다.

데이터베이스는 공공데이터, 관광 데이터 및 추가 웹 기반 정보를 활용한 다중 출처 데이터 통합과 데이터 보강을 지원하도록 설계하였다.

향후 LangGraph 기반 Tea-Express V5 Agent에서 구조화된 매장 정보를 조회하는 데 활용할 예정이다.

## 2. 공통 필드 정의 기준

### 2.1 필수 여부

| 값 | 설명 |
|---|---|
| Yes | 반드시 값을 저장해야 함 |
| No | NULL 허용 |
| Conditional | 특정 조건에 따라 필수 |

### 2.2 데이터 출처 유형

| 유형 | 설명 |
|---|---|
| Provider | 공공데이터, 관광 데이터, 지도 API 등 외부 데이터 제공자로부터 수집한 정보 |
| System | 데이터베이스 또는 파이프라인 내부에서 생성한 정보 |
| Derived | 정규화, 분류, 중복 제거 또는 데이터 통합 과정에서 생성한 정보 |
| Enrichment | 추가 데이터 출처 및 근거를 통해 확보한 정보 |

### 2.3 주요 데이터 제공자

| 데이터 제공자 | 활용 정보 |
|---|---|
| 소상공인시장진흥공단 상가정보 | 기본 매장 정보, 주소, 좌표, 업종 |
| 서울시 음식점 인허가 데이터 | 매장 정보, 주소, 인허가 및 영업 관련 정보 |
| Visit Seoul | 관광 및 찻집 관련 정보 |
| 한국관광공사 TourAPI | 관광, 체험 및 매장 상세 정보 |
| OpenStreetMap | 위치 및 매장 관련 정보 |
| 착한가격업소 공공데이터 | 가격 및 매장 관련 정보 |
| 공식 홈페이지 및 공개 웹페이지 | 영업시간, 메뉴, 이용 편의 및 외국인 지원 정보 |
| Google Places API | 초기 수집 실험 및 허용 범위 내 조회 |
| Kakao Local API | 초기 수집 실험 및 허용 범위 내 조회 |

Tavily는 웹 검색 도구이며, Gemini는 정보 추출 및 구조화에 활용하는 LLM이다. 두 도구 자체를 실제 매장 정보의 원출처로 간주하지 않는다.

### 2.4 데이터 타입

| 타입 | 설명 |
|---|---|
| INTEGER | 정수형 데이터 |
| REAL | 실수형 데이터 |
| TEXT | 문자열 및 시간 정보 |
| JSON (TEXT) | TEXT로 저장되는 유효한 JSON 구조 |

모든 시간 정보는 UTC 기준 ISO 8601 형식을 사용하는 것을 원칙으로 한다.

예시: `2026-12-25T10:00:00Z`

### 2.5 결측값 표현

| 표현 | 의미 |
|---|---|
| NULL | 데이터가 존재하지 않거나 확보되지 않음 |
| unknown | 해당 상태를 판단할 충분한 근거가 없음 |
| no | 해당 기능이나 서비스가 제공되지 않는다는 근거가 존재함 |
| 0 | 실제로 확인된 수치가 0임 |

NULL, unknown, no 및 0은 서로 다른 의미로 관리한다.

## 3. 테이블: tea_houses

동일 매장 식별 및 중복 제거를 거친 대표 찻집 정보를 저장한다.

하나의 레코드는 하나의 실제 매장을 나타내는 것을 목표로 한다.

### 3.1 필드 정의

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| tea_house_id | INTEGER | Yes | System | 내부 고유 식별자 및 기본키 |
| name_ko | TEXT | Conditional | Provider / Enrichment | 한국어 매장명 |
| name_en | TEXT | Conditional | Provider / Enrichment | 영어 매장명 |
| road_address | TEXT | Conditional | Provider / Derived | 도로명 주소 |
| jibun_address | TEXT | Conditional | Provider / Derived | 지번 주소 |
| latitude | REAL | Conditional | Provider / Enrichment | 대표 위도 |
| longitude | REAL | Conditional | Provider / Enrichment | 대표 경도 |
| phone | TEXT | No | Provider / Enrichment | 대표 전화번호 |
| category | TEXT | No | Derived | 표준화된 매장 분류 |
| business_status | TEXT | Yes | Provider / Derived / Enrichment | 통합된 영업 상태 |
| district | TEXT | No | Provider / Derived | 서울시 자치구 |
| website_url | TEXT | No | Provider / Enrichment | 확인된 공식 홈페이지 URL |
| created_at | TEXT | Yes | System | 최초 등록 시점 |
| updated_at | TEXT | Yes | System | 최종 업데이트 시점 |

### 3.2 제약조건

- `tea_house_id`: Primary Key
- 한국어 또는 영어 매장명 중 하나 이상 존재
- 주소 또는 유효한 위도·경도 쌍 존재
- 위도 범위: -90 ~ 90
- 경도 범위: -180 ~ 180
- 위도와 경도는 함께 존재하거나 함께 NULL이어야 함
- 전화번호는 숫자형이 아닌 문자열로 저장

### 3.3 매장 카테고리

| 값 | 설명 |
|---|---|
| traditional_tea_house | 한국 전통찻집 |
| tea_house | 일반 찻집 및 티룸 |
| specialty_tea_shop | 차 전문점 |
| tea_experience_venue | 다도 및 차 문화 체험 공간 |
| other | 기타 매장 |
| unknown | 분류를 확인하지 못한 매장 |

매장 카테고리는 원본 데이터의 업종 정보를 그대로 복사하지 않고, 필요한 경우 정규화 및 검토 과정을 거쳐 결정한다.

### 3.4 영업 상태

| 값 | 설명 |
|---|---|
| operational | 운영 중 |
| temporarily_closed | 임시 휴업 |
| permanently_closed | 영구 폐업 |
| unknown | 확인 불가 |

기본값: `unknown`

행정상 인허가 상태와 실제 매장의 운영 상태가 항상 일치하는 것은 아니므로 출처의 의미와 최신성을 고려한다.

### 3.5 결측값 처리

- 선택 필드의 결측값: NULL
- 영업 상태 확인 불가: unknown
- 매장명이 모두 없음: 통합 테이블 저장 제외
- 주소와 좌표가 모두 없음: 검토 대상으로 분리
- 공식 홈페이지를 확인하지 못한 경우: NULL

## 4. 테이블: place_sources

데이터 제공자별 매장 정보 및 원본 식별자를 저장한다.

서로 다른 출처의 여러 레코드가 하나의 대표 찻집을 참조할 수 있다.

### 4.1 필드 정의

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| source_record_id | INTEGER | Yes | System | 출처 레코드 기본키 |
| tea_house_id | INTEGER | Yes | System | 대표 매장 외래키 |
| provider | TEXT | Yes | System | 데이터 제공자 식별자 |
| source_place_id | TEXT | Yes | Provider / Derived | 출처별 고유 레코드 식별자 |
| source_name | TEXT | Yes | Provider | 출처에서 제공한 매장명 |
| source_address | TEXT | No | Provider | 출처에서 제공한 주소 |
| source_latitude | REAL | No | Provider | 출처에서 제공한 위도 |
| source_longitude | REAL | No | Provider | 출처에서 제공한 경도 |
| source_phone | TEXT | No | Provider | 출처에서 제공한 전화번호 |
| source_category | TEXT | No | Provider | 출처의 원래 매장 분류 |
| source_business_status | TEXT | No | Provider / Derived | 출처별 영업 또는 행정 상태 |
| rating | REAL | No | Provider | 출처별 평점 |
| review_count | INTEGER | No | Provider | 출처별 리뷰 수 |
| source_url | TEXT | No | Provider / Enrichment | 원본 데이터 또는 매장 정보 URL |
| source_website_url | TEXT | No | Provider | 출처에서 제공한 홈페이지 URL |
| first_collected_at | TEXT | Yes | System | 최초 수집 시점 |
| last_collected_at | TEXT | Yes | System | 최근 수집 시점 |

### 4.2 출처 식별자 관리

출처별 식별자는 데이터 제공자가 제공하는 고유 ID를 우선 사용한다.

예시:

- 상가업소번호
- 인허가 관리번호
- TourAPI 콘텐츠 ID
- OpenStreetMap 객체 식별자
- 지도 서비스의 Place ID

원본 고유 식별자가 없는 데이터는 재현 가능하고 충돌을 방지할 수 있는 식별자 생성 규칙이 정의된 경우에만 저장한다.

실제 허용되는 `provider` 코드 및 식별자 형식은 SQL 스키마와 각 데이터 적재 모듈의 정의를 따른다.

### 4.3 제약조건

- `source_record_id`: Primary Key
- `tea_house_id`: Foreign Key
- UNIQUE(provider, source_place_id)
- 출처별 매장명 및 고유 식별자는 비어 있지 않아야 함
- 5점 척도 평점의 범위: 0 ~ 5
- 리뷰 수: 0 이상의 정수
- 위도 및 경도의 유효 범위 준수
- 위도와 경도 쌍의 일관성 유지
- 최근 수집 시점은 최초 수집 시점보다 이전일 수 없음

### 4.4 결측값 처리

- 선택 필드의 결측값: NULL
- 출처별 고유 식별자 확인 불가: 검토 또는 식별자 생성 규칙 적용
- 평점 확인 불가: NULL
- 리뷰 수 확인 불가: NULL
- 실제 리뷰 수가 0개인 경우: 0

한 데이터 제공자의 정보를 다른 제공자의 정보로 덮어쓰지 않는다.

## 5. 테이블: tea_house_details

매장의 상세 속성, 이용 편의 정보 및 외국인 지원 정보를 저장한다.

### 5.1 필드 정의

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| tea_house_id | INTEGER | Yes | System | 기본키 및 매장 외래키 |
| opening_hours | JSON (TEXT) | No | Provider / Enrichment | 요일별 영업시간 |
| closed_days | JSON (TEXT) | No | Provider / Enrichment | 정기 휴무일 |
| menu | JSON (TEXT) | No | Provider / Enrichment | 확인된 메뉴 정보 |
| price_min | INTEGER | No | Provider / Enrichment | 확인된 최저 가격 (추천용 DB는 KRW 기준) |
| price_max | INTEGER | No | Provider / Enrichment | 확인된 최고 가격 (추천용 DB는 KRW 기준) |
| currency | TEXT | Conditional | Provider / Enrichment | 통화 단위 (기존 DB에만 적용) |
| reservation_available | TEXT | Yes | Provider / Enrichment | 예약 가능 여부 |
| parking_available | TEXT | Yes | Provider / Enrichment | 주차 가능 여부 |
| english_menu | TEXT | Yes | Provider / Enrichment | 영어 메뉴판 제공 여부 |
| english_speaking_staff | TEXT | Yes | Provider / Enrichment | 영어 응대 가능 직원 여부 |
| english_tea_experience | TEXT | Yes | Provider / Enrichment | 영어 다도 및 차 체험 가능 여부 |
| english_website | TEXT | Yes | Provider / Enrichment | 영어 홈페이지 제공 여부 |
| updated_at | TEXT | Yes | System | 최종 업데이트 시점 |

### 5.2 이용 가능 상태

| 값 | 의미 |
|---|---|
| yes | 제공된다는 근거가 존재 |
| no | 제공되지 않는다는 근거가 존재 |
| unknown | 충분한 근거가 없음 |

기본값: `unknown`

### 5.3 제약조건

- `tea_house_id`: Primary Key 및 Foreign Key
- 가격은 0 이상의 정수
- 최소 가격과 최대 가격이 모두 존재하면 최소 가격은 최대 가격 이하
- 기존 DB에서는 가격 정보가 존재하는 경우 통화 단위 필수
- 기존 DB의 통화는 ISO 4217 코드 사용 (예: KRW)
- 추천용 DB에서는 가격 단위를 KRW로 통일하며 별도의 currency 컬럼을 사용하지 않음
- JSON 필드는 유효한 JSON 형식 사용

### 5.4 결측값 처리

- 영업시간, 메뉴 및 가격 확인 불가: NULL
- 이용 가능 여부 확인 불가: unknown
- 정보가 없다는 이유로 no를 부여하지 않음
- 가격 정보가 없다는 이유로 0을 부여하지 않음

### 5.5 데이터 보강 원칙

- 출처가 확인된 정보만 추가한다.
- LLM이 추출한 값은 원문 근거 및 매장 식별 결과와 함께 검토한다.
- 가격 정보는 실제 확인된 메뉴 또는 이용 가격을 기준으로 관리한다.
- 영어 지원 여부는 영문 매장명이 존재한다는 이유만으로 yes로 판단하지 않는다.
- 근거가 부족하거나 정보가 서로 충돌하는 경우 추가 검토를 수행한다.

### 5.6 추천용 데이터베이스 가격 정규화 정책

2027-01-02부터 추천용 데이터베이스(`tea_express_recommendation_v1.db`)의 가격 저장 단위를 원화(KRW)로 통일한다. 이에 따라 메뉴, 매장 상세 정보 및 체험 프로그램 테이블에서 독립적인 `currency` 컬럼을 제거하였다.

#### 가격 저장 구조

| 테이블 | 가격 필드 | 자료형 | 단위 |
|---|---|---|---|
| `tea_house_details` | `price_min`, `price_max` | INTEGER | KRW |
| `tea_menu_items` | `price` | INTEGER | KRW |
| `tea_experience_programs` | `price` | INTEGER | KRW |

#### 데이터 관리 원칙

- 확인되지 않은 가격은 NULL로 유지한다.
- 무료라는 명시적인 근거가 있는 경우에만 0을 저장한다.
- 외화 가격은 원화 가격으로 임의 변환하거나 적재하지 않는다.
- 수집 원본 및 근거 JSON에 포함된 통화 정보는 보존한다.
- 기존 Currency Field State와 연결된 근거는 이력 보존을 위해 유지하되, 독립적인 Currency Field State를 새로 생성하지 않는다.
- 과거에 수집된 가격은 검증 없이 확정 가격으로 등록하지 않는다.
- 입장료, 차 메뉴 가격 및 체험 프로그램 가격은 서로 다른 가격 범위로 관리한다.

#### 기존 데이터베이스와의 호환성

- 기존 `schema.sql` 및 Legacy DB의 통화 필드와 관련 제약조건은 유지한다.
- 신규 추천용 Snapshot 생성 시 KRW 전용 가격 스키마를 적용한다.
- 데이터 품질 평가 도구는 기존 DB와 추천용 DB의 스키마 차이를 구분하여 처리한다.
- 기존 Tavily 데이터 보강 파이프라인에서는 추천용 DB에 대한 실행을 제한한다.
- 추천용 데이터 보강은 `tavily_recommendation_pilot.py`를 활용한다.

## 6. 테이블: collection_logs

매장 발견 및 데이터 수집 과정의 이력을 저장한다.

### 6.1 필드 정의

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| collection_id | INTEGER | Yes | System | 수집 이력 기본키 |
| source_record_id | INTEGER | Yes | System | 출처 레코드 외래키 |
| search_keyword | TEXT | Yes | System | 수집에 사용한 검색어 또는 선별 기준 |
| search_region | TEXT | Yes | System | 수집 대상 지역 |
| collected_at | TEXT | Yes | System | 수집 시점 |
| collection_method | TEXT | Yes | System | 수집 방식 |
| run_id | TEXT | Yes | System | 수집 실행 식별자 |

### 6.2 수집 방식

현재 파이프라인에서 사용하는 데이터 수집 방식에는 다음이 포함된다.

| 방식 | 설명 |
|---|---|
| Official API | 공식 REST API를 통한 데이터 조회 |
| Public Dataset Import | 공개 CSV 또는 구조화된 데이터 파일 적재 |
| Browser Automation | 브라우저 자동화를 활용한 데이터 수집 실험 |
| Web Search | 웹 검색을 통한 추가 정보 탐색 |
| LLM-assisted Extraction | 웹 정보의 구조화 및 속성 추출 |
| Manual | 수동 수집 및 검토 |

위 표는 개념적인 수집 방식의 분류이다. 데이터베이스에 실제 저장하는 `collection_method`의 허용 코드는 SQL 스키마 및 적재 모듈의 정의를 따른다.

### 6.3 제약조건

- `collection_id`: Primary Key
- `source_record_id`: Foreign Key
- 모든 수집 메타데이터 필수
- 검색어, 수집 지역 및 실행 식별자는 비어 있지 않아야 함

### 6.4 관리 원칙

- 반복 수집은 수집 이력으로 관리한다.
- 동일 매장의 반복 수집이 대표 매장의 중복 생성을 의미하지 않도록 한다.
- 수집 실패 및 검색 결과가 없는 경우 별도의 실행 로그를 활용한다.
- 파일 기반 수집에서는 데이터셋과 후보 선별 기준을 추적할 수 있도록 관리한다.

## 7. 테이블: detail_evidence

매장 기본 정보 및 상세 속성의 판단 근거를 저장한다.

### 7.1 필드 정의

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| evidence_id | INTEGER | Yes | System | 근거 레코드 기본키 |
| tea_house_id | INTEGER | Yes | System | 대표 매장 외래키 |
| source_record_id | INTEGER | No | System | 관련 출처 레코드 외래키 |
| field_name | TEXT | Yes | System | 근거가 뒷받침하는 데이터 속성 |
| observed_value | TEXT | Yes | Provider / Enrichment | 근거에서 확인된 값 |
| source_type | TEXT | Yes | System | 근거 출처 유형 |
| source_url | TEXT | Conditional | Provider / Enrichment | 근거 URL |
| quote | TEXT | No | Provider / Enrichment | 저장이 허용된 근거 문구 |
| reference_note | TEXT | Conditional | System / Enrichment | 추가 출처 설명 및 추적 가능한 확인 기록 |
| checked_at | TEXT | Yes | System | 근거 확인 시점 |

### 7.2 근거 출처 분류

| 출처 유형 | 설명 |
|---|---|
| Public Dataset | 공공기관 및 공개 데이터셋 |
| Tourism Dataset | 관광 관련 데이터셋 및 관광 API |
| Official Website | 매장 공식 홈페이지 |
| Official Social Media | 매장 공식 SNS |
| Third-party Website | 외부 정보 제공 웹사이트 |
| Map Provider | 이용이 허용된 지도 서비스 정보 |
| Direct Confirmation | 직접 확인한 정보 |

실제 `source_type`에 저장하는 코드의 허용 범위는 SQL 스키마 및 데이터 적재 모듈의 정의를 따른다.

### 7.3 제약조건

- `evidence_id`: Primary Key
- `tea_house_id`: Foreign Key
- `source_record_id`: 선택적 Foreign Key
- `field_name`은 지원하는 데이터베이스 속성을 참조
- `observed_value`는 비어 있지 않아야 함
- 온라인 근거에는 출처 URL 필수
- 직접 확인 등 URL이 없는 근거는 추적 가능한 확인 기록 필요

### 7.4 결측값 처리

- 연결 가능한 출처 레코드 없음: NULL
- 저장이 허용된 근거 문구 없음: NULL
- 출처 추적이 불가능한 정보는 검증된 근거로 사용하지 않음

### 7.5 근거와 LLM 추출 결과의 구분

Tavily 검색 결과에서 발견한 웹페이지를 실제 정보 출처로 기록한다.

Gemini를 통해 추출한 값은 원문에서 관측된 정보와 연결하여 관리한다.

LLM의 추론 결과와 실제로 확인된 사실을 구분하며, 정보 추출에 사용된 모델을 사실 정보의 원출처로 취급하지 않는다.

## 8. 공통 데이터 품질 관리 원칙

- 사실 정보의 결측값을 임의로 대체하지 않는다.
- unknown을 no로 변환하지 않는다.
- 제공자별 식별자, 평점 및 리뷰 수를 보존한다.
- 데이터 출처 추적성을 유지하면서 정규화한다.
- 이용 정책상 허용되는 데이터만 저장한다.
- 동일 매장 여부가 불명확하면 자동 병합하지 않는다.
- 일반 카페 및 관련성이 낮은 매장은 별도로 검토한다.
- 상세 속성 보강 시 근거 및 데이터 최신성을 고려한다.
- 실제 수집 정보와 LLM 추출 결과를 구분한다.
- 서로 다른 출처의 정보가 충돌하면 근거를 검토한다.

## 9. 향후 확장

다음 테이블은 향후 구현 대상으로 정의한다.

- `evaluations`
- `evaluation_evidence`

AI Agent의 평가 결과는 사실 기반 매장 정보와 분리하여 관리한다.

향후에는 사용자 요구 조건, 평가 기준별 결과, 근거 검증 상태 및 개인화 추천 기능을 지원하도록 확장할 예정이다.

## 10. 현재 한계

- 데이터 제공자별 확보 가능한 필드와 정보의 정확성에 차이가 있다.
- 모든 매장의 상세 속성 및 영어 지원 정보가 확보된 것은 아니다.
- 데이터 보강 과정에서 상충하거나 불명확한 정보가 발견될 수 있다.
- 일부 매장의 영문명 및 상세 카테고리는 추가 확인이 필요하다.
- 동일 매장 식별 기준에 대한 실제 데이터 기반의 추가 검증이 필요하다.
- 데이터 최신성 관리 및 정기 업데이트 기능은 지속적인 개선이 필요하다.
- 데이터 출처 및 수집 방식의 확장에 따라 SQL 스키마와 데이터 사전의 일관성을 유지해야 한다.

## 11. 관련 문서

- [Data Pipeline README](../README.ko.md)
- [스키마 설계](./schema.ko.md)
- [데이터 관리 정책](./data_policy.ko.md)
- [SQL 스키마](./schema.sql)

# Tea-Express 데이터 사전

[English](./data_dictionary.md) | **한국어**

- 버전: 0.1.0
- 작성일: 2026-12-25
- 상태: 초안
- 데이터베이스: SQLite

## 1. 개요

본 문서는 Tea-Express 데이터베이스의 필드,
데이터 타입, 제약조건, 데이터 출처 및
결측값 처리 기준을 정의한다.

통합 매장 정보, 지도 서비스별 데이터,
수집 메타데이터 및 근거 기반 추가 정보를
분리하여 관리한다.

## 2. 필드 정의 기준

### 필수 여부

| 값 | 설명 |
|---|---|
| Yes | 반드시 값을 저장해야 함 |
| No | NULL 허용 |
| Conditional | 특정 조건에 따라 필수 |

### 데이터 출처 유형

| 출처 | 설명 |
|---|---|
| Provider | Google Maps 또는 Kakao Map |
| System | DB 또는 파이프라인 내부에서 생성 |
| Derived | 정규화 또는 통합 과정에서 생성 |
| Enrichment | 추가 출처를 통해 확인한 정보 |

### 데이터 타입

| 타입 | 설명 |
|---|---|
| INTEGER | 정수형 데이터 |
| REAL | 실수형 데이터 |
| TEXT | 문자열 및 ISO 8601 시간 정보 |
| JSON (TEXT) | 문자열로 저장된 JSON 구조 |

모든 시간 정보는 UTC 기준의 ISO 8601
형식으로 저장한다.

예시: 2026-12-25T10:00:00Z

## 3. 테이블: tea_houses

중복 제거된 실제 찻집의 통합 정보를 저장한다.

하나의 레코드는 하나의 실제 매장을 나타낸다.

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| tea_house_id | INTEGER | Yes | System | 내부 기본키 |
| name_ko | TEXT | Conditional | Provider / Enrichment | 한국어 매장명 |
| name_en | TEXT | Conditional | Provider / Enrichment | 영어 매장명 |
| road_address | TEXT | Conditional | Provider / Derived | 도로명 주소 |
| jibun_address | TEXT | Conditional | Provider / Derived | 지번 주소 |
| latitude | REAL | Conditional | Provider | 위도 |
| longitude | REAL | Conditional | Provider | 경도 |
| phone | TEXT | No | Provider / Enrichment | 전화번호 |
| category | TEXT | No | Derived | 표준화된 매장 분류 |
| business_status | TEXT | Yes | Provider / Enrichment | 영업 상태 |
| district | TEXT | No | Derived | 행정구역 |
| website_url | TEXT | No | Provider / Enrichment | 공식 홈페이지 |
| created_at | TEXT | Yes | System | 최초 등록 시점 |
| updated_at | TEXT | Yes | System | 최종 업데이트 시점 |

### 제약조건

- tea_house_id: 기본키
- 한국어 또는 영어 매장명 중 하나 이상 존재
- 주소 또는 유효한 위도·경도 쌍 존재
- 위도 범위: -90 ~ 90
- 경도 범위: -180 ~ 180
- 위도와 경도는 함께 존재해야 함
- 전화번호는 문자열로 저장

### 영업 상태

허용 값:

- operational: 운영 중
- temporarily_closed: 임시 휴업
- permanently_closed: 영구 폐업
- unknown: 확인 불가

기본값: unknown

### 결측값 처리

- 선택 필드의 결측값: NULL
- 영업 상태 확인 불가: unknown
- 매장명 모두 없음: 통합 테이블 저장 제외
- 위치 정보 모두 없음: 수동 검토

## 4. 테이블: place_sources

지도 서비스별 원본 매장 정보를 저장한다.

여러 출처의 레코드가 하나의 실제 찻집을
참조할 수 있다.

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| source_record_id | INTEGER | Yes | System | 기본키 |
| tea_house_id | INTEGER | Yes | System | 매장 외래키 |
| provider | TEXT | Yes | System | 지도 서비스 |
| source_place_id | TEXT | Yes | Provider | 지도 서비스 내 매장 ID |
| source_name | TEXT | Yes | Provider | 원본 매장명 |
| source_address | TEXT | No | Provider | 원본 주소 |
| source_latitude | REAL | No | Provider | 원본 위도 |
| source_longitude | REAL | No | Provider | 원본 경도 |
| source_phone | TEXT | No | Provider | 원본 전화번호 |
| source_category | TEXT | No | Provider | 원본 카테고리 |
| source_business_status | TEXT | No | Provider | 원본 영업 상태 |
| rating | REAL | No | Provider | 출처별 평점 |
| review_count | INTEGER | No | Provider | 리뷰 수 |
| source_url | TEXT | No | Provider | 지도 상세 링크 |
| source_website_url | TEXT | No | Provider | 출처에서 제공한 홈페이지 |
| first_collected_at | TEXT | Yes | System | 최초 수집 시점 |
| last_collected_at | TEXT | Yes | System | 최근 수집 시점 |

### 제약조건

- source_record_id: 기본키
- tea_house_id: 외래키
- UNIQUE(provider, source_place_id)
- provider: google_maps 또는 kakao_map
- 확인된 5점 척도 평점의 범위: 0 ~ 5
- 리뷰 수는 0 이상의 정수

### 결측값 처리

- 선택 필드의 결측값: NULL
- 지도 서비스 ID 없음: 수동 검토
- 평점 확인 불가: NULL
- 리뷰 수 확인 불가: NULL
- 실제 리뷰 수가 0개인 경우: 0

한 지도 서비스의 정보를 다른 지도 서비스의
정보로 덮어쓰지 않는다.

## 5. 테이블: tea_house_details

매장 이용 편의 및 외국인 지원 정보를 저장한다.

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| tea_house_id | INTEGER | Yes | System | 기본키 및 외래키 |
| opening_hours | JSON (TEXT) | No | Provider / Enrichment | 요일별 영업시간 |
| closed_days | JSON (TEXT) | No | Provider / Enrichment | 정기 휴무일 |
| menu | JSON (TEXT) | No | Provider / Enrichment | 메뉴 정보 |
| price_min | INTEGER | No | Provider / Enrichment | 확인된 최저 가격 |
| price_max | INTEGER | No | Provider / Enrichment | 확인된 최고 가격 |
| currency | TEXT | Conditional | Provider / Enrichment | 통화 단위 |
| reservation_available | TEXT | Yes | Provider / Enrichment | 예약 가능 여부 |
| parking_available | TEXT | Yes | Provider / Enrichment | 주차 가능 여부 |
| english_menu | TEXT | Yes | Enrichment | 영어 메뉴판 |
| english_speaking_staff | TEXT | Yes | Enrichment | 영어 응대 가능 직원 |
| english_tea_experience | TEXT | Yes | Enrichment | 영어 다도 및 차 체험 |
| english_website | TEXT | Yes | Enrichment | 영어 홈페이지 |
| updated_at | TEXT | Yes | System | 최종 업데이트 시점 |

### 이용 가능 상태

허용 값:

- yes: 가능하다는 근거가 존재
- no: 불가능하다는 근거가 존재
- unknown: 충분한 근거가 없음

기본값: unknown

### 제약조건

- tea_house_id: 기본키 및 외래키
- 가격은 0 이상의 정수
- 최저 가격은 최고 가격 이하
- 가격 정보가 존재하면 통화 단위 필수
- 통화는 ISO 4217 코드 사용 (예: KRW)
- JSON 필드는 유효한 JSON 형식 사용

### 결측값 처리

- 영업시간, 메뉴, 가격 확인 불가: NULL
- 이용 가능 여부 확인 불가: unknown
- 정보가 없다는 이유로 no를 부여하지 않음

## 6. 테이블: collection_logs

매장 발견 및 수집 과정의 이력을 저장한다.

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| collection_id | INTEGER | Yes | System | 기본키 |
| source_record_id | INTEGER | Yes | System | 출처 레코드 외래키 |
| search_keyword | TEXT | Yes | System | 수집 검색어 |
| search_region | TEXT | Yes | System | 수집 대상 지역 |
| collected_at | TEXT | Yes | System | 수집 시점 |
| collection_method | TEXT | Yes | System | 수집 방식 |
| run_id | TEXT | Yes | System | 수집 실행 식별자 |

### 제약조건

- collection_id: 기본키
- source_record_id: 외래키
- 모든 수집 메타데이터 필수

### 수집 방식

허용 값:

- api: 공식 API
- browser_automation: 브라우저 자동화
- manual: 수동 수집

수집 실패 및 검색 결과가 없는 경우는
별도의 실행 로그에 기록한다.

## 7. 테이블: detail_evidence

추가 매장 정보의 판단 근거를 저장한다.

| 필드명 | 타입 | 필수 | 출처 | 설명 |
|---|---|---|---|---|
| evidence_id | INTEGER | Yes | System | 기본키 |
| tea_house_id | INTEGER | Yes | System | 매장 외래키 |
| field_name | TEXT | Yes | System | 근거가 뒷받침하는 필드 |
| observed_value | TEXT | Yes | Provider / Enrichment | 확인한 값 |
| source_type | TEXT | Yes | System | 근거 출처 유형 |
| source_url | TEXT | Conditional | Provider / Enrichment | 근거 URL |
| quote | TEXT | No | Provider / Enrichment | 저장이 허용된 근거 문구 |
| checked_at | TEXT | Yes | System | 근거 확인 시점 |

### 근거 출처 유형

- google_maps: 구글 지도
- kakao_map: 카카오 지도
- official_website: 공식 홈페이지
- official_social_media: 공식 SNS
- third_party_website: 외부 웹사이트
- direct_confirmation: 직접 확인

### 제약조건

- evidence_id: 기본키
- tea_house_id: 외래키
- field_name은 지원하는 DB 필드를 참조
- 온라인 근거에는 출처 URL 필수
- URL이 없는 근거는 별도의 추적 가능한 기록 필요

### 결측값 처리

- 저장 가능한 근거 문구 없음: NULL
- 출처 추적이 불가능한 정보는 검증된 근거로 사용하지 않음

## 8. 공통 데이터 품질 관리 원칙

- 사실 정보의 결측값을 임의로 대체하지 않는다.
- unknown을 no로 변환하지 않는다.
- 지도 서비스별 평점과 식별자를 보존한다.
- 출처 추적성을 유지하면서 데이터를 정규화한다.
- 서비스 정책상 허용되는 데이터만 저장한다.
- 동일 매장 여부가 불명확하면 수동 검토한다.

## 9. 향후 확장

다음 테이블은 향후 구현 대상으로 정의한다.

- evaluations
- evaluation_evidence

AI Agent의 평가 결과는 사실 기반 매장 정보와
분리하여 관리한다.

## 10. 현재 한계

지도 서비스별 실제 제공 필드 및 데이터 저장
허용 범위는 아직 검증되지 않았다.

실제 데이터 수집 테스트 이후 스키마를
수정할 수 있다.

## 11. 관련 문서

- [스키마 설계](./schema.ko.md)
- [데이터 관리 정책](./data_policy.ko.md)
- [SQL 스키마](./schema.sql)

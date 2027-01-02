# Tea-Express Data Pipeline

영문 문서: [README.md](README.md)

서울의 찻집을 추천하는 AI 기반 추천 시스템 Tea-Express를 위한 모듈형 데이터 수집 및 처리 파이프라인이다.

다양한 데이터 출처에서 찻집 정보를 수집하고, 정규화, 검증, 중복 제거, 데이터 통합 및 저장을 수행하도록 설계하였다. 향후 Tea-Express V5의 LangGraph 기반 Agent 아키텍처에서 활용할 데이터 기반을 구축하는 것을 목표로 한다.

**현재 진행 상태 (2026-12-28):** Data Pipeline MVP의 후속 정보 보강 및 오프라인 조회 Tool 구현 완료. 219개 후보 중 대표 카테고리 분류 19개, 상세 행 26개, 적재 근거 264건, 웹 검색 후보 296건을 확보하였다. 127개 테스트 완료가 보고되었고 최종 DB 무결성 검사 통과 및 외래키 위반 0건을 확인하였다. 모든 매장의 현재 영업·정보 정확성 및 V5 구현은 별도 과제이다.

## 1. 프로젝트 목표

- 다양한 데이터 제공자로부터 찻집 정보 수집
- 서로 다른 API 응답 구조의 표준화
- 데이터 품질 검증 및 결측값 처리
- 서로 다른 출처 간 동일 매장 식별
- 상호 보완적인 정보를 대표 찻집 레코드로 통합
- 데이터 출처 및 수집 이력 보존
- 제약 조건 및 Transaction을 통한 데이터 무결성 확보
- AI Agent 기반 추천 시스템에서 재사용할 수 있는 데이터 기반 구축

## 2. 기술 스택

| 구성 요소 | 기술 |
|---|---|
| 프로그래밍 언어 | Python 3.14.7 |
| 데이터베이스 | SQLite 3.50.4 |
| HTTP 요청 | requests |
| HTML 파싱 | BeautifulSoup4 |
| 브라우저 자동화 | Playwright |
| 환경 변수 관리 | python-dotenv |
| 테스트 | pytest |
| 검색 및 구조화 추출 | Tavily + Gemini (설정 모델: `gemini-3.6-flash`) |
| 데이터 제공자 | Kakao Local API, Google Places API (New), SBIZ, Seoul license, Visit Seoul public CSV, TourAPI, OpenStreetMap, 착한가격업소 공공데이터, Tavily 검색 |
| 개발 환경 | VS Code, PowerShell |
| 버전 관리 | Git, GitHub |

지도 Collector는 공식 API를 사용한다. 실제 데이터의 저장 기반은 공공 CSV이며, 관광 상세 페이지에서 BeautifulSoup 크롤링 실험을 수행하였다. Playwright도 학습하였으나 범용 웹 크롤러는 아직 구현하지 않았다.

## 3. 시스템 아키텍처

전체 파이프라인은 모듈형 ETL(Extract, Transform, Load) 아키텍처를 기반으로 구성된다.

```mermaid
flowchart TD
    A[Pipeline Orchestrator] --> B{실행 모드}
    B -->|demo| C[가상 데이터]
    B -->|live| D[Kakao / Google API]
    B -->|public_data| P[SBIZ CSV]
    C --> F[정규화 및 검증]
    D --> G[메모리 내 정규화 / 검증 / 통계]
    P --> F
    F --> Y[중복 제거 및 통합]
    Y -->|demo| M[(Demo SQLite)]
    Y -->|public_data| Q[(SBIZ 후보 DB)]
    Q --> R[서울 인허가 CSV 매칭]
    R --> I[(통합 후보 DB)]
    I --> S[수동 배제 및 매칭 검토]
    S --> T[기존 검증 근거 재사용]
    T --> U[Visit Seoul CSV 매칭 / 보강 / 신규 탐색]
    U --> W[(MVP 기준 DB 213개)]
    W --> E1[TourAPI 매칭 및 정보 보강]
    E1 --> E2[공공 가격·OSM 보강]
    E2 --> T1[Tavily 검색 및 Gemini 후보 추출]
    T1 --> T2[검토 및 출처 보존 적재]
    T2 --> N[(오프라인 DB 219개)]
    N --> V[오프라인 근거 View 및 읽기 전용 Tool]
    V -. 향후 연동 .-> Z[V5 Agent]
```

Live 지도 API 데이터는 공공데이터 저장 경로에 사용하지 않는다. 공공데이터 통합·검토·보강은 별도의 로더 및 수동 검토 CSV를 사용한다.

### Pipeline 구성 요소

| 구성 요소 | 역할 |
|---|---|
| Collector | 외부 데이터 제공자로부터 정보 수집 |
| Normalizer | 서로 다른 응답 구조를 공통 구조로 변환 |
| Validator | 필수 필드 및 데이터 무결성 검증 |
| Deduplicator | 동일한 찻집을 나타내는 레코드 식별 |
| Data Fusion | 출처 간 상호 보완적인 정보 통합 |
| Database Manager | 데이터베이스 연산 및 Transaction 관리 |
| Pipeline Orchestrator | 전체 실행 흐름 제어 |

## 4. 프로젝트 구조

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

데이터베이스 파일은 초기화 및 실행 과정에서 로컬 환경에 생성된다.

## 5. 데이터베이스 설계

대표 찻집 정보, 출처별 데이터, 상세 속성, 수집 이력 및 근거 정보를 분리하여 관리하는 SQLite 관계형 데이터베이스를 설계하였다.

### 5.1 데이터베이스 테이블

| 테이블 | 설명 |
|---|---|
| `tea_houses` | 통합된 대표 찻집 레코드 |
| `place_sources` | 출처별 레코드 및 제공자 식별자 |
| `tea_house_details` | 찻집 상세 속성 |
| `collection_logs` | 데이터 수집 이력 |
| `detail_evidence` | 개별 속성에 대한 근거 정보 |

### 5.2 Entity Relationship Diagram

```mermaid
erDiagram
    TEA_HOUSES ||--o{ PLACE_SOURCES : has
    TEA_HOUSES ||--o| TEA_HOUSE_DETAILS : contains
    PLACE_SOURCES ||--o{ COLLECTION_LOGS : generates
    TEA_HOUSES ||--o{ DETAIL_EVIDENCE : supported_by
    PLACE_SOURCES o|--o{ DETAIL_EVIDENCE : provides
```

### 5.3 데이터 속성

| 정보 분류 | 주요 속성 |
|---|---|
| 기본 정보 | 한글 매장명, 영문 매장명, 주소, 좌표, 전화번호, 카테고리 |
| 영업 정보 | 영업 상태, 영업시간, 휴무일 |
| 메뉴 및 가격 | 메뉴, 최소 가격, 최대 가격 (추천용 DB는 KRW 기준) |
| 편의 정보 | 예약 가능 여부, 주차 가능 여부 |
| 외국인 접근성 | 영어 메뉴, 영어 응대, 영어 차 체험, 영문 웹사이트 |
| 제공자 정보 | 제공자 식별자, 평점, 리뷰 수, 출처 URL |
| 데이터 관리 | 수집 시각, Run ID, 출처 관계, 근거 정보 |

현재 모든 속성을 수집하는 것은 아니며, 확인되지 않은 정보는 필드 정의에 따라 `NULL` 또는 `unknown`으로 관리한다.

### 5.4 데이터 무결성

데이터베이스에는 다음 제약 조건 및 관리 기능을 적용하였다.

- Primary Key 및 Foreign Key
- 출처별 식별자에 대한 UNIQUE 제약 조건
- 필수 속성에 대한 NOT NULL 제약 조건
- 허용 값에 대한 CHECK 제약 조건
- SQLite STRICT Table
- 좌표 범위 및 좌표 쌍 검증
- 구조화된 속성에 대한 JSON 유효성 검증
- 주요 조회 필드에 대한 Index

### 5.5 관련 설계 문서

- [데이터베이스 스키마](schema/schema.ko.md)
- [데이터 사전](schema/data_dictionary.ko.md)
- [데이터 관리 정책](schema/data_policy.ko.md)
- [SQL 스키마](schema/schema.sql)

### 5.6 공공데이터 스키마 확장

스키마는 `sbiz_public_data`, `seoul_license`, `visitseoul` 등 공공데이터 제공자와 수집 방식 `csv_import`를 수용하도록 확장하였다. `detail_evidence`에 행정 상태·분류·상세 속성 근거를 기록한다. `CREATE TABLE IF NOT EXISTS`는 기존 DB의 CHECK 제약을 자동 변경하지 않으므로 신규 스냅샷을 생성하는 로더를 사용한다. 별도 스키마·데이터 사전·정책 문서는 실제 `schema.sql` 및 로더와 동기화해야 한다.

### 5.7 상세정보 보강 및 오프라인 조회 스키마 확장

기존 스키마를 유지하며 별도 스냅샷에서 `place_sources`와 `detail_evidence`의 출처 제약에 `tourapi`를 추가하였다. 신규 후보와 기존 근거를 분리하고 읽기 전용 View로 통합해 조회한다.

| 추가 객체 | 역할 |
|---|---|
| `enrichment_candidates` | LLM이 추출한 구조화된 웹 검색 후보, 출처 URL·시각 및 사용자 검토 상태 |
| `offline_field_observations` | 적재된 근거와 미검증 후보를 함께 조회하는 View |
| 메뉴별 가격 정보 | 메뉴 한 항목의 가격과 매장 전체 가격 범위를 구별 |

`integrated_evidence`, `unreviewed_candidate`, `already_in_evidence` 상태를 구분한다. 기존 근거와 일치 여부는 매장·필드·값·URL의 정확한 일치 검사이며 의미적으로 동일한 문장이나 독립적인 출처의 수를 판정하지 않는다.

## 6. 데이터 수집

### 6.1 수집 전략

- **SBIZ 상가 CSV:** 상호명·업종·지역 기반 후보 탐색, 주소·좌표 확보.
- **서울 휴게음식점 인허가 CSV:** 독립적인 등록 정보, 전화번호 및 행정 상태 근거.
- **Visit Seoul 음식점·관광명소 CSV:** 상세 정보 보강 및 신규 후보 탐색.
- **Kakao / Google 공식 API:** 메모리상 수집 및 검증 실험만 수행. 실제 데이터 영구 저장·통합 금지.
- **관광·브랜드 웹페이지:** 출처 기반 수동 분류 및 제한적 HTML 추출 타당성 실험.

공공 CSV 처리와 실제 지도 API 처리를 분리한다.

후속 보강에서는 TourAPI, OSM, 착한가격업소 공공데이터 및 Tavily + Gemini를 활용하였다. Visit Seoul API 신청은 보류했으며 기존 공개 CSV 및 공개 페이지와 별도로 구분한다.

### 6.2 공통 Collector 인터페이스

두 Collector는 `base_collector.py`에 정의된 공통 추상 인터페이스를 구현한다.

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

이를 통해 Pipeline Orchestrator는 서로 다른 API 제공자를 동일한 인터페이스로 호출할 수 있다.

### 6.3 Kakao Local API

API Endpoint:

```text
GET https://dapi.kakao.com/v2/local/search/keyword.json
```

주요 수집 속성:

- 제공자별 장소 식별자
- 매장명
- 도로명 또는 지번 주소
- 위도 및 경도
- 전화번호
- 카테고리
- 장소 URL

`서울 종로구 찻집`을 검색어로 사용한 개별 API 수집 실험 결과는 다음과 같다.

| 평가 항목 | 실제 측정 결과 |
|---|---:|
| API가 보고한 전체 검색 결과 | 105 |
| 접근 가능한 검색 결과 | 45 |
| 수집 레코드 | 45 |
| API 요청 횟수 | 3 |

수집 결과는 검색 후보이며, 모든 레코드가 실제 찻집으로 검증된 것은 아니다.

### 6.4 Google Places API (New)

API Endpoint:

```text
POST https://places.googleapis.com/v1/places:searchText
```

현재 Collector는 다음 Field Mask를 사용한다.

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

Field Mask를 사용하여 필요한 정보만 요청하고 불필요한 상위 비용 필드의 호출을 제한한다.

현재 Google Collector에서는 평점, 리뷰, 전화번호, 영업시간 및 공식 웹사이트 URL을 요청하지 않는다.

개별 API 호출 및 통합 Live Mode 실행에 성공하였다(11절 참고).

### 6.5 수집 설정

| 설정 항목 | Kakao | Google |
|---|---:|---:|
| Page Size | 15 | 20 |
| Maximum Pages | 3 | 3 |
| 검색당 최대 레코드 수 | 45 | 60 |
| Request Timeout | 10초 | 10초 |
| Maximum Retries | 2 | 2 |
| 검색당 최대 요청 횟수 | 9 | 9 |
| Request Interval | 0.5초 | 2.1초 |

최대 요청 횟수에는 재시도 요청도 포함된다.

### 6.6 Harness Engineering 및 안정성 관리

Collector에는 다음 안정성 관리 기능을 구현하였다.

- Pagination 및 종료 조건
- Request Budget
- Request Timeout
- 제한된 재시도 횟수
- Exponential Backoff
- 일시적인 서버 오류에 대한 재시도
- 재시도 대상이 아닌 HTTP 오류의 즉시 처리
- API 응답 구조 검증
- Google Collector의 반복 Pagination Token 탐지

이를 통해 불필요한 API 호출을 제한하고 실행 안정성을 개선한다.

### 6.7 공공 CSV 수집

| 출처 | 수집 방식 / 역할 |
|---|---|
| [소상공인시장진흥공단 상가(상권)정보](https://www.data.go.kr/data/15083033/fileData.do) | 서울 2026년 9월 스냅샷(2026-09-30, 포털 수정일 2026-10-30), UTF-8 CSV |
| [서울 휴게음식점 인허가 정보](https://data.seoul.go.kr/dataList/OA-23059/S/1/datasetView.do) | 전통찻집 관련 인허가 후보, 행정 영업 상태 및 주소 |
| [Visit Seoul 음식점](https://data.seoul.go.kr/dataList/OA-21054/S/1/datasetView.do) | 상호·도로명주소·전화·웹사이트·운영시간·대표메뉴 등 |
| [Visit Seoul 관광명소](https://data.seoul.go.kr/dataList/OA-21050/S/1/datasetView.do) | 운영시간·휴무일·태그 등 |

SBIZ는 초기 16개 법정동에서 후보 28개를 확보한 뒤 서울 25개 자치구를 순차 검색하였다. 상호 키워드, 업종, 출처 ID 배제 목록을 결합한다. 동일 상호 전체를 삭제하지 않고 특정 업소 ID를 제외하여 동명 찻집의 손실을 줄인다. 업종 코드만으로 찻집 여부를 판단하지 않는다.

Visit Seoul 파일은 CP949로 읽고 한국어(`ko`) 행만 활용하였다. 원본 파일에서 제공되는 사실적 필드를 출처와 함께 보존하고, 마스킹된 전화번호(`***`)는 결측값으로 처리한다. 공개 파일과 웹 상세 페이지의 이용 조건은 별개이며 배포본별 조건을 확인한다. CSV 적재에는 지도 API Key나 호출이 필요하지 않다.

### 6.8 웹 크롤링 타당성 실험

requests 및 BeautifulSoup으로 Visit Seoul 상세 페이지의 제목·정의 목록(`dt/dd`)을 추출하였다. 지대방, 차마시는뜰, 아름다운차박물관의 배치 Dry Run에서 3/3 상호/도로명주소 확인을 통과하였다. robots 포함 HTTP 요청 4회, DB 쓰기 0회. 웹 원본/추출값을 저장하지 않았으며 실제 보강은 공개 CSV를 사용하였다. robots 허용은 저장·재배포 허락이 아니고 범용 크롤러는 미구현이다.

### 6.9 후속 정보 보강

TourAPI의 분류체계 코드 및 지역 기반 조회를 이용하여 서울 카페·찻집을 찾고 `detailCommon2`, `detailIntro2`, `detailInfo2`로 필드를 추출하였다. OSM 및 착한가격업소 데이터로 추가 후보를 탐색하였다. Tavily는 기존 매장 결측 필드에 대한 검색 결과를 수집하고 Gemini는 구조화된 값과 출처 URL을 추출한다. 웹 원문 전체나 이미지를 공개 산출물로 복사하지 않으며, 수집 사실만으로 공개 재배포를 허용한다고 가정하지 않는다.

## 7. 데이터 전처리

### 7.1 Normalization

Normalization 모듈은 서로 다른 API 응답을 공통 데이터 구조로 변환한다.

| 정규화 필드 | Kakao 필드 | Google 필드 |
|---|---|---|
| `source_place_id` | `id` | `id` |
| `source_name` | `place_name` | `displayName.text` |
| `source_address` | `road_address_name` 또는 `address_name` | `formattedAddress` |
| `source_latitude` | `y` | `location.latitude` |
| `source_longitude` | `x` | `location.longitude` |
| `source_phone` | `phone` | 요청하지 않음 |
| `source_category` | `category_name` | `primaryType` |
| `source_business_status` | unknown | `businessStatus` |
| `source_url` | `place_url` | `googleMapsUri` |

추가적인 정규화 작업은 다음과 같다.

- 불필요한 공백 제거
- 빈 문자열을 `None`으로 변환
- 숫자 데이터 타입 변환
- 좌표 범위 검증
- 영업 상태 표준화
- UTC 수집 시각 부여

`sbiz_public_data`의 `normalize_sbiz`는 상가업소번호를 출처 ID, 상호명을 이름, 도로명주소·지번주소를 각각의 주소 필드, 시군구명을 지역, 위도·경도를 좌표로 매핑한다. 상권업종소분류명은 출처 카테고리로 보존한다. 영업 상태는 `unknown`, 전화번호·평점·웹사이트 등 미제공 값은 `None`이다. UTC `collected_at`은 적재/처리 시각이며 원본 스냅샷 날짜나 실제 영업 확인 시각과 다르다.

서울 인허가의 행정 상태 `영업/정상`은 출처 근거로 보존하되 대표 영업 상태는 `unknown`으로 유지한다. 인허가 좌표는 좌표계 변환이 검증되지 않아 적재하지 않았다. Visit Seoul은 고유번호를 중심으로 음식점·관광명소 간 중복 출처 ID를 통합한다.

### 7.2 Validation

Validator는 다음 항목을 검증한다.

- 지원하는 데이터 제공자 여부
- 필수 출처 식별자 존재 여부
- 필수 매장명 존재 여부
- 주소 또는 유효한 좌표 존재 여부
- 좌표 일관성
- 허용된 영업 상태
- 유효한 UTC Timestamp

검증 결과에 따라 정상 레코드와 비정상 레코드를 분리한다.

현재 Validation은 데이터 구조의 무결성을 검증하며, 해당 매장이 실제 찻집인지 판단하는 의미적 검증은 포함하지 않는다.

### 7.3 Entity Resolution 및 Deduplication

Deduplication 모듈은 가중 유사도를 사용하여 서로 다른 레코드가 동일한 물리적 찻집을 나타내는지 판단한다.

| 평가 기준 | 가중치 |
|---|---:|
| 매장명 | 0.35 |
| 주소 | 0.30 |
| 전화번호 | 0.20 |
| 지리적 좌표 | 0.15 |
| **합계** | **1.00** |

텍스트 유사도는 정규화된 문자열과 Python의 `SequenceMatcher`를 사용하여 계산한다.

지리적 거리는 Haversine 공식을 사용하여 계산한다. 좌표 유사도는 거리에 따라 선형적으로 감소하며, 거리가 100m 이상이면 0으로 처리한다.

가중 유사도는 비교 가능한 속성을 기준으로 계산한다.

```text
Coverage = 비교 가능한 속성의 가중치 합

Similarity Score =
    sum(가중치 × 속성별 유사도) / Coverage
```

다음 조건을 모두 충족할 경우 동일 매장으로 판단한다.

- Similarity Score가 0.90 이상
- Evidence Coverage가 0.70 이상
- Name Similarity가 0.80 이상
- 추가적인 매칭 근거 존재
- 전화번호 또는 지리적 좌표 충돌 없음

결측값은 자동으로 불일치로 판단하지 않는다.

현재 가중치 및 임계값은 초기 휴리스틱 기준이며, 실제 라벨링 데이터 기반의 보정은 아직 수행하지 않았다.

공공데이터의 이름/도로명주소 비교는 자동 후보 제안에 사용하고, 주소만 같거나 상호만 같은 경우 자동 통합하지 않는다. 별도 검토 CSV에서 승인한 연결만 적용한다. 같은 건물의 다른 매장·층·별칭·이전 가능성을 고려하고 출처 ID를 보존한다.

### 7.4 Data Fusion

Data Fusion 모듈은 동일 매장으로 판단된 레코드를 그룹화하고 대표 찻집 레코드를 생성한다.

현재 데이터 통합 규칙은 다음과 같다.

- 동일 제공자 식별자의 중복 레코드 제거
- 동일 제공자 내 서로 다른 식별자의 레코드는 별도로 유지
- 매칭 조건을 충족하는 서로 다른 출처의 레코드만 통합
- 여러 후보 그룹과 매칭되는 경우 자동 통합 방지
- 사용 가능한 Kakao 매장명 및 주소 우선 선택
- 동일한 출처의 위도와 경도를 좌표 쌍으로 유지
- 사용 가능한 전화번호 선택
- 일관된 영업 상태가 존재하면 해당 값 사용
- 확인된 영업 상태가 서로 충돌하면 `unknown`으로 처리
- 연결된 모든 출처 레코드 보존

Kakao 우선 선택은 국내 지역 정보를 고려한 초기 설계 결정이며, 실제 정확도 비교를 통해 검증된 우선순위는 아니다.

공공데이터 경로에서는 도로명·지번 주소 및 지역 필드를 통합·적재까지 유지한다. 동일 SBIZ 출처의 서로 다른 ID는 자동 통합하지 않으며 실제 지도 데이터는 공공 레코드에 통합하지 않는다.

## 8. 데이터베이스 적재

Database Manager는 통합된 찻집 레코드를 SQLite 관계형 데이터베이스에 저장한다.

후속 공개 데이터 적재는 원본 스냅샷을 유지하는 단계별 DB 로더로 수행한다. 상세 JSON에는 관측 텍스트와 출처 ID를 유지하고 메뉴는 배열로 저장한다. 확인되지 않은 영업시간 규칙을 생성하지 않는다. 웹사이트 언어와 영어 메뉴/직원 응대 가능 여부는 서로 다른 속성이다.

### 8.1 구현 기능

- 대표 찻집 레코드 삽입
- 기존 대표 레코드 업데이트
- 출처별 UPSERT
- 제공자 식별자 기반 기존 레코드 조회
- 데이터 출처 관계 보존
- 수집 이력 기록
- 기존 매장 식별자 충돌 탐지
- Transaction 관리
- 오류 발생 시 자동 Rollback

### 8.2 중복 저장 방지

출처별 레코드는 다음 복합 식별자를 사용하여 구분한다.

```text
(provider, source_place_id)
```

기존 출처 식별자가 발견되면 새로운 대표 매장을 생성하지 않고 연결된 대표 매장을 재사용한다.

수집 이력은 실행할 때마다 추가된다.

### 8.3 Transaction 관리

데이터베이스 적재 작업은 하나의 Transaction 내에서 수행된다.

```mermaid
flowchart TD
    A[Begin Transaction] --> B[대표 찻집 삽입 또는 업데이트]
    B --> C[출처 레코드 UPSERT]
    C --> D[수집 이력 기록]
    D --> E{성공 여부}
    E -->|성공| F[Commit]
    E -->|실패| G[Rollback]
```

적재 과정에서 오류가 발생하면 Transaction을 Rollback하여 일부 데이터만 저장되는 상황을 방지한다.

현재 적재 모듈은 `tea_houses`, `place_sources`, `collection_logs` 테이블을 사용한다.

초기 검증 DB 적재 모듈은 `detail_evidence`에 카테고리 분류 근거를 저장한다. 후속 Visit Seoul 로더는 `tea_house_details`와 필드별 근거도 적재한다.

## 9. 설치 및 환경 설정

### 9.1 가상환경 생성

Repository Root에서 실행한다.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 9.2 라이브러리 설치

```powershell
python -m pip install requests beautifulsoup4 playwright python-dotenv pytest
```

브라우저 자동화 실험을 수행하는 경우:

```powershell
python -m playwright install chromium
```

### 9.3 환경 변수 설정

Repository Root에 `.env` 파일을 생성한다.

```env
KAKAO_REST_API_KEY=your_kakao_rest_api_key
GOOGLE_MAPS_API_KEY=your_google_maps_api_key
```

각 개발자 콘솔에서 Kakao Maps API 및 Google Places API (New)를 활성화해야 한다.

API Key는 GitHub에 업로드하지 않는다.

### 9.4 데이터베이스 초기화

```powershell
python -m data_pipeline.database.db_manager
```

## 10. Pipeline 실행

### 10.1 Demo Mode

```powershell
python -m data_pipeline.run_pipeline --mode demo
```

Demo Mode는 가상 데이터를 사용하여 전체 Pipeline을 실행한다.

1. 가상 데이터 추출
2. 데이터 정규화
3. 데이터 검증
4. 동일 매장 식별 및 중복 제거
5. 데이터 통합
6. SQLite 적재
7. 실행 결과 요약

Demo 데이터베이스는 별도로 생성된다.

```text
data_pipeline/database/tea_express_demo.db
```

### 10.2 Live Mode

```powershell
python -m data_pipeline.run_pipeline --mode live --region "서울 종로구" --keyword "찻집"
```

Live Mode는 실제 API 응답을 수집하고 제공자별 정규화 및 검증을 수행한다.

실제 API 데이터의 이용 허용 범위가 확인될 때까지 출처 간 데이터 통합 및 영구 저장은 비활성화한다.

| 기능 | Demo Mode | Live Mode |
|---|---|---|
| 가상 데이터 | 활성화 | 비활성화 |
| 실제 API 호출 | 비활성화 | 활성화 |
| Normalization | 활성화 | 활성화 |
| Validation | 활성화 | 활성화 |
| Deduplication | 활성화 | 비활성화 |
| Data Fusion | 활성화 | 비활성화 |
| Database Loading | 활성화 | 비활성화 |
| 실행 통계 | 활성화 | 활성화 |

**현재 상태:** Demo 및 Live Mode 실행 검증 완료.

### 10.3 공공데이터 모드 및 검증 DB 구축

Repository Root에서 실행한다. 원본 CSV를 내려받아 로컬 `data_pipeline/data/raw/`에 저장하고, 검토용 파일은 `data_pipeline/data/processed/`에 둔다.

```powershell
python -m data_pipeline.experiments.sbiz_csv_demo --district "종로구"
python -m data_pipeline.experiments.sbiz_csv_demo --district "성북구"
python -m data_pipeline.experiments.merge_sbiz_candidates
python -m data_pipeline.run_pipeline --mode public_data --region "서울특별시" --keyword "찻집" --csv-path "data_pipeline/data/processed/sbiz_tea_candidates_seoul.csv" --db-path "data_pipeline/database/tea_express_seoul_candidates.db"
```

서울 전체 실행 전 각 25개 자치구 결과를 생성·검토하고 `sbiz_exclusions.csv`에 배제 ID를 관리한다. `--region` 및 `--keyword`는 이미 필터링된 CSV 적재의 실행 메타데이터이다. UPSERT는 기존 불필요한 후보를 자동 삭제하지 않으므로 최종 선별 결과를 새 후보 DB에 적재하는 것이 안전하다.

아래는 실제 실행한 단계별 명령이다. 필요한 원본/검토 CSV 및 이전 DB가 준비된 상태에서 실행해야 한다.

```powershell
python -m data_pipeline.database.load_integrated_candidates --approve-proposed-links
python -m data_pipeline.database.merge_reviewed_candidates --apply-reviewed-links
python -m data_pipeline.database.reuse_verified_reviews
python -m data_pipeline.database.load_visitseoul_enrichment
python -m data_pipeline.database.load_visitseoul_discovery
```

초기 검토 DB는 `create_sbiz_review` 및 `load_verified_db` 경로에서 구축하였다. 인허가 정규화·매칭, Visit Seoul 프로파일링·매칭·탐색에는 실험 모듈과 일회성 PowerShell/Python 검토가 함께 사용되었다. 이 단계의 MVP 기준 DB는 `data_pipeline/database/tea_express_visitseoul_completed.db`이다. 후속 보강의 입력으로 사용하였다.

**재현성 주의:** 원본 CSV, 수동 검토/승인 CSV, DB는 Git에서 제외한다. 현재 코드는 해당 로컬 입력과 단계별 검토 결과가 필요하므로 clean clone에서 한 번에 전부 재구축되는 자동화는 아니다. 공개 파일 및 검토 결정을 허용 범위 안에서 재현하는 절차/테스트 보완은 향후 과제이다. 승인 옵션은 검토 완료 후에만 사용한다.

선택 실험(저장하지 않는 지도/웹 검증):

```powershell
python -m data_pipeline.experiments.web_crawling_demo
python -m data_pipeline.experiments.api_verification_demo
python -m data_pipeline.experiments.visitseoul_batch_demo
```

### 10.4 후속 보강 및 오프라인 조회

후속 보강은 로컬 입력·검토 결정이 준비된 상태에서 수행되었다. 아래 명령은 실제 수행한 주요 단계이며 청정 환경에서 모든 스냅샷을 복원하는 단일 실행 스크립트는 아니다. 수집 명령은 외부 API를 호출하므로 기존 스냅샷을 사용하는 경우 다시 실행하지 않는다.

```powershell
python -m data_pipeline.database.migrate_tourapi_snapshot
python -m data_pipeline.quality.build_tourapi_enrichment_stage
python -m data_pipeline.database.load_tourapi_enrichment
python -m data_pipeline.database.load_tourapi_new_candidates
python -m data_pipeline.database.load_tourapi_mixed_enrichment
python -m data_pipeline.database.load_good_price_enrichment
python -m data_pipeline.database.load_osm_enrichment
```

TourAPI 수집에는 `TOUR_API_KEY`, Tavily 검색 및 Gemini 추출에는 `TAVILY_API_KEY`, `GOOGLE_API_KEY` 설정이 사용되었다. 비공개 스테이징 CSV 및 매장 ID 목록을 관리하여 완료 매장 재검색을 방지하였다. 검토 및 적재 후 읽기 전용 View를 추가하여 최종 로컬 DB를 생성하였다.

#### 오프라인 조회 (API 호출 없음)

위에서 설명한 로컬 최종 스냅샷이 필요하다. 초기 Demo DB를 생성하는 것만으로 최종 스냅샷이 복원되지는 않는다.

```powershell
python -m data_pipeline.quality.offline_lookup 74 opening_hours
python -m data_pipeline.quality.offline_lookup 240 opening_hours
python -m data_pipeline.quality.offline_lookup 62 closed_days
python -m data_pipeline.quality.offline_lookup 91 opening_hours
python -m data_pipeline.quality.offline_lookup 138 opening_hours
```

Python 함수:

```python
from data_pipeline.quality.offline_lookup import get_store_evidence

result = get_store_evidence(74, "opening_hours")
```

매장 정보, 대표 상세 정보, 관측 목록, 출처 메타데이터 및 관측 건수를 반환한다. SQLite를 읽기 전용으로 열며 관측 근거가 없으면 `no_evidence`, 유효하지 않은 매장 ID이면 `store_not_found`를 반환한다. 추천에 활용하기 전에 검토 상태 및 출처의 시설 범위를 해석해야 한다.

## 11. 실험 결과

### 11.1 End-to-End Demo 실행

동일한 가상 데이터셋을 사용하여 두 차례 연속으로 Pipeline을 실행하였다.

| 평가 항목 | 첫 번째 실행 | 두 번째 실행 |
|---|---:|---:|
| 수집 레코드 | 3 | 3 |
| 정규화 레코드 | 3 | 3 |
| 유효 레코드 | 3 | 3 |
| 비정상 레코드 | 0 | 0 |
| 검증 통과율 | 100% | 100% |
| 통합 이전 레코드 | 3 | 3 |
| 통합 이후 레코드 | 2 | 2 |
| 적재 처리된 대표 레코드 | 2 | 2 |
| 실행 시간 | 0.020초 | 0.023초 |
| 실행 상태 | Completed | Completed |

가상 데이터를 기반으로 전체 ETL 실행 흐름이 정상적으로 연결됨을 확인하였다.

실행 시간에는 실제 API 요청 시간이 포함되지 않으며, 대규모 데이터 처리 성능을 의미하지 않는다.

### 11.2 출처 간 데이터 통합

| 속성 | 가상 Kakao 데이터 | 가상 Google 데이터 | 통합 결과 |
|---|---|---|---|
| 매장명 | 가상찻집 | 가상 찻집 | 가상찻집 |
| 전화번호 | 02-0000-0000 | NULL | 02-0000-0000 |
| 영업 상태 | unknown | operational | operational |

서로 다른 출처의 상호 보완적인 정보를 하나의 대표 레코드로 통합하였으며, 기존 출처 관계도 유지하였다.

### 11.3 반복 실행 검증

| 데이터베이스 테이블 | 첫 번째 실행 | 두 번째 실행 |
|---|---:|---:|
| `tea_houses` | 2 | 2 |
| `place_sources` | 3 | 3 |
| `collection_logs` | 3 | 6 |
| `tea_house_details` | 0 | 0 |
| `detail_evidence` | 0 | 0 |

반복 실행 이후에도 대표 찻집 및 출처별 레코드 수가 증가하지 않았다.

수집 이력은 의도한 대로 누적되었다.

이를 통해 테스트한 데이터셋에 대해 대표 매장 및 출처 레코드 수의 논리적 멱등성(Logical Idempotency)을 확인하였다. 데이터베이스 전체가 완전히 멱등적인 것은 아니다.

### 11.4 통합 Live API 실행 테스트

검색어: `서울 종로구 찻집`

| 지표 | Kakao | Google | 합계 |
|---|---:|---:|---:|
| Raw Records | 45 | 60 | 105 |
| Normalized | 45 | 60 | 105 |
| 구조적 검증 통과 | 45 | 60 | 105 |
| Invalid | 0 | 0 | 0 |
| API 요청 횟수 | 3 | 3 | 6 |

실행 시간 **9.411초**, 상태 completed. 두 Collector 모두 개별 Request Budget(최대 9회)을 준수하였다. 기존 Main 및 Demo DB 파일은 실행 전후 SHA-256 해시가 동일했고, 실행 후 디렉터리 검사에서 SQLite 보조 파일이 발견되지 않았다. 이는 측정 시점 파일이 동일함을 확인한 것이며 모든 쓰기 동작을 실시간 추적한 것은 아니다. 105개는 검색 레코드 수로, 고유 찻집 수나 의미적 검증 결과가 아니다.

### 11.5 공공데이터 Pipeline 실행

| 지표 | 1차 | 2차 (주소 매핑 수정 후) |
|---|---:|---:|
| CSV 후보 | 28 | 28 |
| Normalized / Valid | 28 | 28 |
| Invalid | 0 | 0 |
| Fusion 이후 | 28 | 28 |
| 대표 레코드 | 28 | 28 |
| 출처 레코드 | 28 | 28 |
| 수집 로그 | 28 | 56 |
| 실행 시간 | 0.107초 | 0.008초 |

1차 실행에서 좌표는 존재했으나 대표 레코드의 주소와 지역이 누락되는 문제가 발견되었다. SBIZ 정규화·통합·적재 흐름을 점검하고 필드 매핑을 수정하였다. 재실행 결과 28개 모두 도로명주소·지번주소·지역이 존재하였다. SQLite 무결성 검사 `ok`, 외래 키 위반 없음이 확인되었다. 실행 시간은 사전 필터링 CSV의 적재 과정만 포함하며 다운로드·후보 추출은 제외한다. 동일 ID의 재적재는 대표 매장 및 출처를 중복 저장하지 않으며 수집 이력은 의도대로 누적된다.

### 11.6 지도 API 검증 실험

공공데이터 기준 매장 1개(지대방)에 대해 각 Provider는 1회 요청으로 유효 레코드 1개를 반환하였다.

| 지표 | Kakao | Google |
|---|---:|---:|
| 매칭 수 | 0 | 1 |
| 가중 유사도 | 0.7734 | 0.9930 |
| Evidence Coverage | 0.80 | 0.80 |

Kakao 결과는 공간적으로 가까웠지만 상호명 유사도가 0.60으로 최소 기준 0.80에 미달했고, 종합 점수도 0.90 미만으로 매칭이 거부되었다. 강한 충돌은 발견되지 않았다. 상호명 표기 차이에 따른 매칭 누락 가능성을 보여주는 사례이며 동일 매장임을 독립 확인하거나 일반적인 오류율을 측정한 결과는 아니다. 임계값을 무조건 낮추기보다 별칭 처리·수동 검토 경로를 향후 고려한다. 실제 지도 API 응답 및 Provider별 ID는 저장하지 않았다.

### 11.7 검토된 실제 찻집 DB

수동 출처 검토 결과 confirmed 7개, provisional 3개, pending 18개로 분리하였다. confirmed는 출처를 통한 찻집 적합성 확인을 의미하며 현재 영업 여부 또는 모든 속성의 독립 검증을 의미하지 않는다.

| 테이블 | 레코드 수 |
|---|---:|
| tea_houses | 7 |
| place_sources | 7 |
| collection_logs | 7 |
| tea_house_details | 0 |
| detail_evidence | 7 |

카테고리: 전통찻집 4개, 찻집 2개, 차 체험 공간 1개. SQLite 무결성 검사 `ok`, 외래 키 위반 0개. 7개 모두 분류 근거를 기록하였다. 영업 상태 등 확인하지 않은 속성은 unknown 또는 NULL로 유지한다. 당시에는 초기 7개만 분류되었고 상세 속성은 없었다. 이후 통합 DB에 해당 검토 결과를 재사용하였다(11.8절).

### 11.8 서울 전체 공공데이터 통합

| 단계 | 결과 |
|---|---:|
| SBIZ 자치구별 CSV 통합 | 25개 구, 132개 고유 출처 ID |
| 수동 배제 및 수정 후 SBIZ | 106개, 23개 구에 분포 |
| 인허가 CSV 정규화 | 143/143 유효, 고유 ID 143 |
| 최초 통합 | 249개 출처, 승인 연결 10건, 대표 후보 239개 |
| 추가 선별 및 통합 | 배제 19개, 8개 검토 그룹에서 대표 레코드 9개 감소 |
| 선별 완료 | 후보 211개, 출처 230개, 수집 이력 230개, 근거 124개 |
| 이전 분류 재사용 | 7개, 미분류 204개, 근거 131개 |

SBIZ 106개는 주소/지역 누락 0개이며 의미적 분류가 완료된 106개를 뜻하지 않는다. 인허가 단독 임시 DB 반복 검증에서는 대표/출처 143개 유지, 이력 143→286개로 의도대로 누적되었다. 행정 상태 143건은 영업/정상이지만 현재 영업 여부는 unknown으로 유지하였다. 모든 보고된 무결성 검사에서 integrity=ok 및 FK 위반 0건을 확인했다.

### 11.9 Visit Seoul 공공 CSV 분석 및 보강

| 구분 | 전체 행 | 한국어 행 |
|---|---:|---:|
| 음식점 | 7,204 | 1,513 |
| 관광명소 | 2,623 | 532 |
| 합계 | 9,827 | 2,045 |

211개 후보와 비교한 결과 매칭 후보 쌍 65개(대표 후보 35개), 강한 일치 6쌍, 주소 검토 58쌍, 이름 검토 1쌍이었다. 동일 주소에 존재하는 다른 매장을 자동 통합하지 않았다. 지대방처럼 양쪽 CSV에 같은 고유번호가 등장하는 경우 출처를 중복 저장하지 않는다.

승인 관측값 8개(고유 출처 7개)를 활용하여 6개 매장을 보강하였다. 대표 후보 211개 유지, 출처/수집 이력 237개, 상세 6개, 근거 150개(신규 19개), 보고된 기존값 충돌 0건. 이 단계에서 신규 의미적 분류는 없었다.

### 11.10 신규 발견 및 초기 MVP 기준 스냅샷

추가 후보 6개 중 2개를 배제하고 1개(신옛찻집/그옛찻집)는 보류하였다. 반짝반짝빛나는는 주소·전화가 일치하는 다인茶人의 기존 레코드에 검토 연결하고 편강 율 플래그십&티하우스, 을지다방 2개를 새 대표 후보로 추가하였다. 신규 분류 5개를 적용하였다.

| 테이블 / 지표 | 최종 결과 |
|---|---:|
| tea_houses | 213 |
| place_sources | 240 |
| collection_logs | 240 |
| tea_house_details | 9 |
| detail_evidence | 165 |
| 출처 기반 분류 완료 | 12 |
| 미분류 | 201 |
| SQLite integrity / FK 위반 | ok / 0 |
| 보강·탐색 중 지도 API 요청 | 0 |

| 분류 완료 매장 | 분류 | 상세 정보 |
|---|---|---|
| 동양찻집 수락산점 | traditional_tea_house | O |
| 다인茶人 | traditional_tea_house | O |
| 아름다운차박물관 | tea_experience_venue | O |
| 옛찻집 | traditional_tea_house | – |
| 오설록티하우스북촌점 | tea_house | O |
| 오설록현대미술관점 | tea_house | – |
| 월하보이 | tea_experience_venue | – |
| 전통다원 | traditional_tea_house | O |
| 지대방 | traditional_tea_house | O |
| 차마시는뜰 | traditional_tea_house | O |
| 편강 율 플래그십&티하우스 | tea_experience_venue | O |
| 을지다방 | tea_house | O |

12개 중 9개(75%)에 상세 행이 존재한다. 분류 완료는 출처 검토를 통한 찻집 적합성 확인이며 현재 영업, 모든 메뉴나 영업시간의 최신성, 상세 필드 전체의 완전성을 뜻하지 않는다. DB 전체 213개는 추천 가능한 확정 매장 수가 아니다.

### 11.11 TourAPI 및 외부 공공 출처 정보 보강

- 첫 서울 음식점 Smoke Test: HTTP 200, 결과 코드 0000, 전체 1,826건 중 5건 조회.
- 카페·찻집 분류 수집: 총 302건(카페 287건, 찻집 13건, 기타음료점 2건).
- Batch 01: 대상 15곳, 상세 API 호출 45회, 유효 응답 30건 및 빈 응답 15건. 영업시간·대표 메뉴·소개 정보는 15곳 모두 확보.
- 이름과 건물 주소가 일치한 매장 6곳의 정보를 보강하고, 후보 검토 후 신규 차 중심 공간 4곳 추가.
- 확장 수집: 콘텐츠 타입 12, 14, 38, 39에서 관광 레코드 7,577건 수집, API 요청 77회.
- Batch 02: 대상 8곳, 보고된 요청 22회. 5건의 추가·보강(신규 매장 2곳 포함)과 3건의 제외. 복합 공간의 판매 시설 근거는 카페 정보와 구분하여 보존.
- 대표 매장 수는 검토된 신규 매장 6곳의 추가로 213개에서 219개로 증가. 동일 건물 또는 유사 이름만 일치한 매장은 자동 병합하지 않음.

**추가 실험:** OSM 조회에서 49,894개 레코드, 매칭 후보 11개가 보고되었으며 검토된 나무새찻집의 전화번호·영업시간과 카페진정성의 전화번호 근거가 적재되었다. 착한가격업소 데이터에서는 찻집순수의 아메리카노 2,000원 메뉴별 가격을 확보하였다. 출처별 관측 정보 확보이며 현장 영업 확인이 아니다.

### 11.12 Tavily / Gemini 정보 보강

결측 필드를 파악한 후 매장 식별 정보를 사용하여 검색하고, 출처 URL이 있는 구조화된 후보 값을 추출·스테이징한다. 검토된 일부 후보는 별도 DB 스냅샷에 반영하였다.

| Batch | 검색 대상 | 후보 관측 정보 |
|---|---:|---:|
| 01 | 10 | 23 |
| 02 | 50 | 85 |
| 03 | 50 | 89 |
| 04 | 50 | 54 |
| 05 | 50 | 35 |
| 06 | 8 | 10 |
| **합계** | **218** | **296** |

전체 219개 매장 중 218개(99.5%)에 대해 검색 시도를 완료했고, 82개 매장에서 후보 정보가 발견되었다. 나머지 ID 138은 검색 흐름에서 도로명 주소가 없어 제외되었다. 검색 완료는 정보 확보 또는 매장 검증 성공을 의미하지 않는다.

6개 Batch의 로그에서 매장당 Tavily 1회와 Gemini 1회의 시도(각각 총 218회)가 보고됐으며, 이전 실험은 제외한 집계이다. 토큰 사용량 또는 요금 지표는 아니다. 공식 사이트, 관광 정보 페이지, 개인 블로그, 후기 등 다양한 출처가 포함됐고 출처 도메인만으로 정확성을 확정할 수 없다.

마지막 공식 출처 검토에서 14건을 선정하였다. 실제 적재 결과는 결측값 채우기 10건, 관측 정보 추가 1건, 근거만 적재 3건으로 보고되었다. 근거 테이블은 253건에서 264건으로 증가했고 초기 스테이징 DB는 보존되었다.

### 11.13 최종 오프라인 DB 스냅샷 및 품질 평가

로컬 최종 스냅샷: `data_pipeline/database/tea_express_offline_ready.db`.

| DB 객체 | 수량 |
|---|---:|
| `tea_houses` | 219 |
| `place_sources` | 256 |
| `collection_logs` | 300 |
| `tea_house_details` | 26 |
| `detail_evidence` | 264 |
| `enrichment_candidates` | 296 |
| `offline_field_observations` | 560 |

View는 적재된 근거 264건, 미검증 후보 287건, 기존 근거와 매장·필드·값·URL이 정확히 일치하는 후보 9건을 포함한다. 560건 모두가 검증된 독립적인 사실은 아니다. 대표 카테고리가 `unknown`이 아닌 매장은 전체 219개 중 19개이다.

#### 필드별 정보 확보율 (전체 219개 기준)

| 필드 | 대표 필드 반영 | 출처 정보 확보 |
|---|---:|---:|
| 전화번호 | 48 (21.9%) | 46 (21.0%) |
| 홈페이지 | 8 (3.7%) | 10 (4.6%) |
| 카테고리 | 19 (8.7%) | 19 (8.7%) |
| 영업 상태 | 0 (0.0%) | 0 (0.0%) |
| 영업시간 | 24 (11.0%) | 77 (35.2%) |
| 휴무일 | 14 (6.4%) | 38 (17.4%) |
| 메뉴 | 16 (7.3%) | 57 (26.0%) |
| 최소 가격 | 0 | 0 |
| 최대 가격 | 0 | 0 |
| 예약 여부 | 1 (0.5%) | 20 (9.1%) |
| 주차 여부 | 5 (2.3%) | 31 (14.2%) |
| 영어 메뉴 | 0 | 1 (0.5%) |
| 영어 가능 직원 | 0 | 1 (0.5%) |
| 영어 차 체험 | 0 | 1 (0.5%) |
| 영어 홈페이지 | 3 (1.4%) | 3 (1.4%) |

대표 필드 반영률은 대표 테이블의 값이 채워진 매장 수를 계산한다. 출처 정보 확보율은 미검증 후보를 포함한 View의 필드별 고유 매장 수이며 기존 근거와 정확히 일치하는 후보는 제외한다. 정확도 또는 대표 필드와 출처 관측값의 합집합을 뜻하지 않기 때문에 전화번호는 대표 필드보다 출처 정보 확보율이 낮을 수 있다. `price_range` 후보 4건은 `price_min`/`price_max`의 별도 관측으로 계산하지 않으며, 착한가격업소 메뉴별 가격 1건도 별개이다. 인허가 상태 근거가 있는 매장은 123개이며 실제 영업 상태와는 다르다.

### 11.14 정보 충돌 보존 및 조회 검증

다음은 고정된 DB 스냅샷의 사례이며 현재 실시간 영업시간을 안내하는 것이 아니다.

| 매장 | 관측 정보 | 향후 Agent의 기대 동작 |
|---|---|---|
| 전통다원 (74) | Visit Seoul 11:00~21:20, TourAPI 10:30~21:20 | 10:45 영업 여부가 불확실하다고 설명 |
| 편강 율 (240) | 10:00~18:00과 11:00~19:00의 차이 및 별도 판매 시설 근거 | 시설 범위를 구분하고 정보 불일치 설명 |
| 월하보이 (62) | 서로 다른 휴무일 정보, 미검증 웹 후보만 존재 | 하나로 단정하지 않고 불확실성 전달 |
| 오설록 현대미술관점 (91) | 공식 홈페이지 정보와 블로그 후보 | 적절한 공식 근거를 우선 고려하고 표기 중복 구분 |
| 가화당 (138) | 영업시간 근거 없음 | 답변 유보 및 정보 부재 설명 |

현재 조회 Tool은 근거를 반환하는 역할이며 영업시간 의미 정규화, 자동 충돌 판정 및 신뢰성 있는 현재 영업 여부 계산은 아직 구현하지 않았다.

## 12. 자동화 테스트

pytest를 사용하여 단위 테스트(Unit Test) 및 통합 테스트(Integration Test)를 구현하였다.

| 테스트 모듈 | 테스트 수 |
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
| **이전 MVP 기준 합계** | **121** |

### 주요 테스트 범위

- 데이터베이스 제약 조건 및 참조 무결성
- API Pagination 및 Request Budget
- Retry 및 Timeout 처리
- 비정상 API 응답 처리
- 결측값 정규화
- 좌표 및 Timestamp 검증
- 동일 매장 식별 및 충돌 탐지
- 출처 간 데이터 통합
- 데이터베이스 삽입 및 업데이트
- 중복 저장 방지
- Transaction Rollback
- 가상 데이터 기반 End-to-End 실행
- 반복 실행 검증
- 잘못된 실행 모드 처리

데이터베이스 테스트에서는 pytest의 `tmp_path` Fixture를 사용하여 독립적인 임시 데이터베이스를 생성한다.

Collector 단위 테스트에서는 외부 API 요청을 Mocking하여 실제 API 호출 없이 검증한다.

### 전체 테스트 실행

```powershell
python -m pytest data_pipeline/tests -v
```

### Pipeline 통합 테스트 실행

```powershell
python -m pytest data_pipeline/tests/test_pipeline.py -v
```

**자동화 테스트 결과: 121 passed in 1.76s.** Visit Seoul 보강 후 실제 pytest 출력이며, Discovery 이후도 전체 통과했다고 사용자가 보고하였다. 기존 테스트 통과가 신규 모든 CSV 로더의 자동화 커버리지를 보장하지는 않는다. 인허가 반복 적재, 상세 정보 조회, 최종 DB 무결성은 별도 실행으로 확인하였다. pytest-asyncio 기본 fixture scope 경고는 실패가 아니며 향후 설정을 명시할 수 있다.

**후속 테스트(2026-12-28):** 전체 테스트 127개 완료가 보고되었다. 전체 pytest 종료 요약이 제공되지 않았으므로 127개 전부 통과 또는 통과율을 별도로 확정하지 않는다. 기존 121개 통과는 이전 실험의 기록이다. 오프라인 조회 5개 사례(74, 240, 62, 91, 138)는 수동 실행 결과를 확인하였다. 최종 DB의 무결성 검사는 `ok`, 외래키 위반은 0건이었다. 검색 및 추출 모델의 정확도 검증과 자동 충돌 판정 테스트는 향후 과제이다.

## 13. 데이터 관리 정책 및 보안

다음 데이터 관리 원칙을 적용한다.

- 데이터 출처 관계 보존
- UTC 기반 수집 시각 기록
- 확인되지 않은 정보 생성 금지
- 명시적인 결측값 처리
- 제공자별 식별자 보존
- API 인증 정보의 버전 관리 제외
- 영구 저장 테스트에 가상 데이터 사용
- 이용 허용 범위가 확인되지 않은 실제 지도 API 응답의 영구 저장 금지

관련 공식 문서:

- [Kakao Local API 공식 문서](https://developers.kakao.com/docs/latest/ko/local/common)
- [Kakao Developers 운영 정책](https://developers.kakao.com/terms/latest/ko/site-policies)
- [Google Places API 공식 문서](https://developers.google.com/maps/documentation/places/web-service/overview)
- [Google Places API 이용 정책](https://developers.google.com/maps/documentation/places/web-service/policies)

API 접근 권한이 해당 데이터의 무제한 저장, 재배포 및 결합 권한을 의미한다고 가정하지 않는다.

공공데이터는 출처와 함께 로컬에 저장하며 Kakao/Google 지도 API 및 초기 직접 웹 크롤링 실험은 메모리상에서 처리하였다. 후속 Tavily 보강은 구조화된 후보 정보와 출처 URL을 비공개 로컬 실험 DB에 보존하였으며, 이용 및 재배포 권리가 확정되지 않았다. OSM 수집에는 OpenStreetMap contributors 및 ODbL 1.0이 기록되었고 배포 전 해당 의무를 확인해야 한다. 공공데이터의 `checked_at`은 로컬 검토/적재 시각이며 원본 관측 시각이나 실시간 영업 확인 시각이 아니다. 이전 MVP Git 사전 점검에서 Visit Seoul raw CSV 2개, 매칭·신규 후보 CSV 2개, 최종 DB 및 .env가 제외된 것을 확인하였다. Git 사전 점검에서 `.env`, raw/processed CSV, 후보·검증 SQLite DB가 ignore 대상이며 관련 추적 파일이 없음을 확인하였다. `git add --dry-run .gitignore data_pipeline/` 결과 코드·문서·테스트만 포함되었다. 이는 경로 수준 검사로 파일 내부에 하드코딩된 키나 Git 이력까지 검사한 것이 아니다. 새 스냅샷과 스테이징 파일은 커밋 전 제외 여부를 재확인해야 한다. 원본 데이터·DB·인증 정보·복사된 지도 및 웹 응답은 커밋하지 않는다.

## 14. 현재 한계점

- 후보 219개 중 대표 카테고리 분류 19개, 미분류 200개. 현재 영업 및 상세 정보 최신성은 미검증.
- 공개 데이터의 키워드/업종 기반 검색은 전체 서울 찻집을 포괄하지 않으며 재현율/정밀도 미측정.
- 지도 API 영구 저장 및 통합 허용 범위 미확정.
- 휴리스틱 매칭은 라벨 데이터로 보정하지 않았다. 수동 승인 경로는 마련했으나 입력 순서 및 별칭/이전/동일 주소의 서로 다른 매장 문제는 남아 있다.
- 오래된 관측값·출처 충돌에 대한 자동 갱신 정책 및 좌표계 변환 보완 필요.
- 상세 필드 전체, 가격·예약·주차·영어 메뉴 등은 불완전. 범용 웹 크롤러 및 실시간 상태 확인 미구현.
- 검토 CSV와 원본 데이터가 Git에서 제외되어 clean clone 재구축은 추가 수동 절차 필요.
- 신규 공공데이터 전용 회귀 테스트, 스키마 문서 동기화, 하드코딩 비밀정보 점검, V5에 DB Tool 등록 및 추천 조건 기반 검색 구현 필요.

## 15. 개발 로드맵

### Phase 1 — 데이터베이스 설계

- [x] Database Schema 설계
- [x] Data Dictionary 작성
- [x] Data Policy 작성
- [x] SQLite 초기화
- [x] Database Schema 테스트

### Phase 2 — 데이터 수집

- [x] 정적 및 동적 데이터 수집 실험
- [x] 공통 Collector 인터페이스
- [x] Kakao Local API 연동
- [x] Google Places API 연동
- [x] Pagination 및 Request Budget
- [x] Retry 및 Timeout 처리
- [x] Collector 단위 테스트

### Phase 3 — 데이터 전처리

- [x] Normalization
- [x] Validation
- [x] Weighted Similarity 계산
- [x] Entity Resolution
- [x] Deduplication
- [x] Data Fusion
- [x] 전처리 단위 테스트

### Phase 4 — 데이터베이스 적재

- [x] 대표 매장 삽입 및 업데이트
- [x] 출처별 UPSERT
- [x] 출처 관계 보존
- [x] 수집 이력 관리
- [x] Transaction Rollback
- [x] Database Loading 테스트

### Phase 5 — Pipeline 통합 및 MVP

- [x] Demo, Live API 및 DB 비저장 검증
- [x] SBIZ 서울 25개 구 추출, 배제 및 통합
- [x] 서울 인허가 연계, 수동 선별/매칭 검토
- [x] Visit Seoul CSV 보강 및 신규 발견
- [x] 출처 기반 분류 12개(목표 10~30개), 상세 9개
- [x] DB 무결성 및 기존 121개 테스트 통과
- [x] Git ignore / dry-run 경로 점검

### Phase 6 — 후속 정보 보강 및 오프라인 조회

- [x] TourAPI 분류·수집·매칭 및 후속 적재
- [x] OSM 및 공공 가격 보강 실험
- [x] Tavily + Gemini 결측 필드 검색 및 후보 스테이징
- [x] 공식 출처 검토 및 출처별 관측 보존
- [x] 219개 매장, 560건 관측 View 및 읽기 전용 Tool
- [x] 최종 DB 무결성 및 조회 Smoke Test

### Phase 7 — 향후 확장

- [ ] 파일 내용 및 Git 이력 비밀정보 점검, 문서 동기화와 GitHub 게시
- [ ] 공공데이터 전용 회귀 테스트 및 재현 가능한 입력 준비
- [ ] 영업 상태·상세 정보 보완 및 미분류 후보 검토
- [ ] LangChain/LangGraph 학습 및 읽기 전용 DB Tool의 V5 등록 및 조건 검색 설계

## 16. Tea-Express V5 연동 계획

Data Pipeline은 향후 LangGraph 기반 Tea-Express V5 아키텍처에서 구조화된 데이터 기반을 제공하도록 설계하였다.

```mermaid
flowchart LR
    A[이용 가능한 데이터 출처] --> B[Data Pipeline]
    B --> C[(찻집 데이터베이스)]
    C --> D[Database Search Tool]
    D --> E[LangGraph ReAct Agent]
    E --> F[Main Orchestrator]
    F --> G[개인화 추천]
```

향후 Database Tool을 통해 Agent가 구조화된 찻집 정보를 조회하고, 불필요한 외부 검색 호출을 줄이며, 근거 기반 추천을 수행할 수 있도록 확장할 예정이다.

해당 아키텍처는 향후 설계 목표이며 아직 구현하지 않았다.

V5 초기 실험에서는 `tea_express_offline_ready.db`를 읽기 전용으로 연결할 예정이다. `offline_lookup.py`의 `get_store_evidence` 함수는 구현 및 수동 테스트를 완료했으나 LangGraph Tool 등록 및 조건별 추천 기능은 아직 구현하지 않았다. 분류가 완료된 허용 카테고리(`traditional_tea_house`, `tea_house`, `specialty_tea_shop`, `tea_experience_venue`) 중심으로 후보를 필터링하고, 출처·검토 상태·시설 범위를 구분한다. 정보 충돌 시 불확실성을 전달하거나 답변을 유보한다. 오프라인 평가에서 외부 검색을 비활성화하고 온라인 조건과 별도로 비교한다. 정확성, 비용 및 응답 시간 개선은 향후 측정 대상이다.

## 17. 현재 개발 상태

| 산출물 | 상태 |
|---|---|
| Core Pipeline / Demo / Live API | 구현 및 검증 완료: 실제 API hits 105, 비저장 |
| 서울 공공데이터 초기 MVP DB | 213개 후보, 출처 240개, 분류 12개, 상세 9개, 근거 165개 |
| 최종 오프라인 DB | 219개 후보, 출처 256개, 분류 19개, 상세 26개, 근거 264개 |
| 웹 후보 및 조회 View | 웹 후보 296건, View 560건(중복 및 미검증 포함) |
| 초기 MVP 목표 10~30개 | 출처 기반 분류 기준 달성 |
| 테스트 및 DB 무결성 | 이전 121 passed; 최신 127개 완료 보고; integrity ok; FK 위반 0 |
| 오프라인 검색 Tool | 구현 및 5개 수동 조회 사례 확인 |
| GitHub | 이전 경로 사전 점검 완료, 신규 변경사항 보안 확인·커밋 필요 |
| V5 | 설계/구현 예정 |

**최종 로컬 DB:** `data_pipeline/database/tea_express_offline_ready.db`

다음 단계는 문서와 보안을 점검하고 LangChain/LangGraph 및 V5 설계로 넘어가는 것이다. 200개 미분류 후보는 이후 점진적으로 검토한다. 실제 운영·가격·영어 지원 정보가 부족하므로 초기 오프라인 실험용 DB로 사용하며 상용 서비스 완성으로 간주하지 않는다.

---

최종 업데이트: 2026-12-28

개발 체크포인트: Data Pipeline V1 — 초기 MVP 이후 다중 출처 정보 보강, 오프라인 DB 및 근거 조회 Tool.

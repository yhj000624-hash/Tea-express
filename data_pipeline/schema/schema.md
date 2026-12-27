
# Tea-Express Database Schema Design

**English** | [한국어](./schema.ko.md)

- Version: 0.1.0
- Created: 2026-12-25
- Status: Draft
- Database Management System: SQLite (proposed)

# Tea-Express 데이터베이스 스키마 설계

[English](./schema.md) | **한국어**

- 버전: 0.1.0
- 작성일: 2026-12-25
- 상태: 초안 (Draft)
- 데이터베이스 관리 시스템: SQLite (제안)

## 1. 프로젝트 개요

Tea-Express는 한국인과 외국인 사용자를 대상으로 하는
AI Agent 기반 찻집 추천 시스템이다.

본 데이터베이스는 추천 시스템에 구조화되고,
출처 추적이 가능하며, 신뢰할 수 있는 찻집 정보를
제공하는 것을 목적으로 한다.

## 2. 구축 목표

- 서울 25개 자치구를 대상으로 찻집 DB 구축
- 각 서비스의 데이터 수집 및 저장 정책을 준수하여
  Google Maps와 Kakao Map의 매장 정보 수집
- 서로 다른 출처에서 수집한 데이터의 표준화
- 동일 매장 식별 및 중복 제거
- 데이터 출처 및 수집 시점 관리
- 한국인 및 외국인 사용자 지원
- 향후 Multi-Agent Architecture와의 연동 지원

## 3. 데이터 수집 범위

### 지리적 범위

대한민국 서울특별시 전체 25개 자치구

### 수집 대상

- 한국 전통찻집
- 찻집 및 티룸
- 차 전문점
- 다도 및 차 문화 체험 공간

### 데이터 출처

- Google Maps
- Kakao Map

각 서비스의 이용 정책을 검토한 후 구체적인
수집 방식과 데이터 저장 허용 범위를 결정한다.

## 4. 데이터베이스 설계 원칙

### 4.1 관심사의 분리 (Separation of Concerns)

기본 매장 정보와 AI Agent의 평가 결과를
별도의 테이블에 저장한다.

이를 통해 매장 정보와 평가 결과를 독립적으로
관리하고 업데이트할 수 있도록 한다.

### 4.2 데이터 출처 추적 (Data Provenance)

수집한 데이터의 출처와 수집 시점을 기록한다.

이를 통해 데이터의 출처를 확인하고,
정보의 신뢰성과 최신성을 검토할 수 있도록 한다.

### 4.3 데이터 무결성 (Data Integrity)

다음과 같은 제약조건을 사용하여 데이터의
일관성과 유효성을 유지한다.

- Primary Key (기본키)
- Foreign Key (외래키)
- Unique Constraint (고유성 제약조건)
- Check Constraint (검사 제약조건)

### 4.4 결측값 관리 (Missing Value Management)

확인되지 않은 정보를 근거 없이 추정하거나
임의의 값으로 대체하지 않는다.

문자열 및 수치형 데이터의 결측값은
NULL로 표현한다.

영어 지원 여부와 같은 상태형 데이터는
yes, no, unknown으로 구분한다.

### 4.5 동일 개체 식별 (Entity Resolution)

서로 다른 지도 서비스에서 수집한 데이터가
동일한 실제 찻집을 나타내는 경우,
하나의 내부 매장 식별자와 연결한다.

동일 매장 여부가 불명확한 경우에는
자동으로 통합하지 않고 검토 대상으로 분리한다.

### 4.6 확장성 (Extensibility)

향후 다음 기능을 지원할 수 있도록 설계한다.

- 데이터 보강 (Data Enrichment)
- AI Agent 기반 평가
- 근거 검증 (Evidence Verification)
- 개인화 추천 (Personalized Recommendation)

## 5. 데이터베이스 구조

### 5.1 기본 테이블

| 테이블명 | 역할 |
|---|---|
| tea_houses | 중복 제거된 통합 찻집 정보 |
| place_sources | 지도 서비스별 매장 정보 |
| tea_house_details | 매장 이용 편의 및 영어 지원 정보 |
| collection_logs | 데이터 수집 이력 및 메타데이터 |
| detail_evidence | 추가 매장 정보를 뒷받침하는 근거 |

### 5.2 향후 확장 테이블

| 테이블명 | 역할 |
|---|---|
| evaluations | AI Agent의 평가 결과 |
| evaluation_evidence | Agent 평가를 뒷받침하는 근거 |

## 6. 개체 관계 다이어그램 (ERD)

```mermaid
erDiagram
    TEA_HOUSES ||--o{ PLACE_SOURCES : has
    TEA_HOUSES ||--o| TEA_HOUSE_DETAILS : has
    PLACE_SOURCES ||--o{ COLLECTION_LOGS : generates
    TEA_HOUSES ||--o{ DETAIL_EVIDENCE : supported_by
    TEA_HOUSES ||--o{ EVALUATIONS : receives
    EVALUATIONS ||--o{ EVALUATION_EVIDENCE : supported_by
```

## 7. 데이터 분류

### 7.1 기본 매장 정보

- 한국어 매장명
- 영어 매장명
- 도로명 주소
- 지번 주소
- 위도
- 경도
- 전화번호
- 매장 카테고리
- 영업 상태

### 7.2 이용 편의 정보

- 영업시간
- 정기 휴무일
- 메뉴
- 가격대
- 예약 가능 여부
- 주차 가능 여부

### 7.3 외국인 이용 편의 정보

- 영어 메뉴판 제공 여부
- 영어 응대 가능 직원 여부
- 영어 다도 및 차 체험 가능 여부
- 영어 홈페이지 제공 여부

### 7.4 지도 서비스별 정보

- 평점
- 리뷰 수
- 지도 서비스 내 매장 ID
- 지도 링크
- 공식 홈페이지 URL

### 7.5 데이터 수집 및 관리 정보

- 내부 고유 식별자
- 데이터 출처
- 데이터 수집 시점
- 최종 업데이트 시점
- 수집 검색어
- 수집 대상 지역

## 8. 구현 범위 및 개발 단계

### Phase 1. 데이터베이스 기반 구축

- 데이터베이스 스키마 정의
- 데이터 사전 작성
- 데이터 품질 관리 정책 정의
- SQLite 데이터베이스 구현

### Phase 2. 데이터 수집

- 데이터 수집 방식 및 정책 검토
- Google Maps 데이터 수집
- Kakao Map 데이터 수집
- 데이터 수집 이력 기록

### Phase 3. 데이터 통합

- 데이터 정규화
- 결측값 처리
- 동일 매장 식별 및 중복 제거
- 데이터베이스 검증

### Phase 4. 향후 Agent 연동

- 데이터 보강
- 근거 기반 평가
- Search Agent 연동
- 개인화 추천 및 순위 산정

## 9. 현재 한계 및 검토 사항

- 지도 서비스별 데이터 수집 및 저장 정책이
  아직 검증되지 않았다.
- 실제 수집 가능한 필드가 검증되지 않았다.
- 지도 검색 결과가 서울의 모든 찻집을
  포함한다고 보장할 수 없다.
- 영어 지원 정보는 별도의 근거 수집이
  필요할 수 있다.
- 동일 매장 중복 제거 기준 및 임계값은
  실제 데이터를 기반으로 검증해야 한다.

## 10. 관련 문서

- [데이터 사전](./data_dictionary.ko.md)
- [데이터 관리 정책](./data_policy.ko.md)
- [SQL 스키마](./schema.sql)
## 1. Project Overview

Tea-Express is an AI agent-based tea house recommendation
system designed for both Korean and international users.

The purpose of this database is to provide structured,
traceable, and reliable tea house information for the
recommendation system.

## 2. Objectives

- Build a tea house database covering all 25 districts of Seoul.
- Collect place information from Google Maps and Kakao Map,
  subject to their data collection and storage policies.
- Standardize data collected from different sources.
- Identify and deduplicate records referring to the same place.
- Maintain data provenance and collection timestamps.
- Support Korean and international users.
- Enable future integration with the multi-agent architecture.

## 3. Data Collection Scope

### Geographic Scope

All 25 administrative districts of Seoul, South Korea.

### Target Entities

- Traditional Korean tea houses
- Tea houses and tea rooms
- Specialty tea shops
- Tea ceremony and cultural experience venues

### Target Data Sources

- Google Maps
- Kakao Map

The collection method and permitted storage scope will
be determined after reviewing each provider's policies.

## 4. Design Principles

### 4.1 Separation of Concerns

Basic place information and AI agent evaluation results
are stored separately.

This allows place information and evaluation results to
be updated independently.

### 4.2 Data Provenance

Source information and collection timestamps must be
maintained for collected records.

### 4.3 Data Integrity

Primary keys, foreign keys, unique constraints, and check
constraints are used to maintain data consistency.

### 4.4 Missing Value Management

Missing information must not be replaced with
unsupported assumptions.

NULL represents unavailable descriptive or numerical data.

The status values yes, no, and unknown are used for
features such as English language support.

### 4.5 Entity Resolution

Records from different providers referring to the same
physical tea house should be linked to a single internal
tea house identifier.

Ambiguous matches must be reviewed before merging.

### 4.6 Extensibility

The database should support future data enrichment,
agent evaluations, evidence verification, and
personalized recommendations.

## 5. Database Architecture

### 5.1 Core Tables

| Table | Description |
|---|---|
| tea_houses | Canonical tea house information |
| place_sources | Provider-specific place information |
| tea_house_details | Facilities and language support |
| collection_logs | Collection history and metadata |
| detail_evidence | Evidence supporting additional information |

### 5.2 Future Extension Tables

| Table | Description |
|---|---|
| evaluations | AI agent evaluation results |
| evaluation_evidence | Supporting evidence for evaluations |

## 6. Entity Relationship Diagram

```mermaid
erDiagram
    TEA_HOUSES ||--o{ PLACE_SOURCES : has
    TEA_HOUSES ||--o| TEA_HOUSE_DETAILS : has
    PLACE_SOURCES ||--o{ COLLECTION_LOGS : generates
    TEA_HOUSES ||--o{ DETAIL_EVIDENCE : supported_by
    TEA_HOUSES ||--o{ EVALUATIONS : receives
    EVALUATIONS ||--o{ EVALUATION_EVIDENCE : supported_by
```

## 7. Data Categories

### Basic Place Information

- Korean and English names
- Road name and land lot addresses
- Latitude and longitude
- Phone number
- Business category
- Business status

### Facilities and Services

- Opening hours
- Regular closing days
- Menu
- Price range
- Reservation availability
- Parking availability

### International User Support

- English menu availability
- English-speaking staff
- English tea experience availability
- English website availability

### Provider-specific Information

- Rating
- Review count
- Provider place ID
- Map URL
- Official website URL

### Collection Metadata

- Internal identifier
- Data provider
- Collection timestamp
- Last updated timestamp
- Search keyword
- Search region

## 8. Implementation Scope

### Phase 1: Database Foundation

- Schema definition
- Data dictionary
- Data quality policies
- SQLite implementation

### Phase 2: Data Collection

- Collection method verification
- Google Maps data collection
- Kakao Map data collection
- Collection logging

### Phase 3: Data Integration

- Data normalization
- Missing value handling
- Entity resolution
- Database validation

### Phase 4: Future Agent Integration

- Data enrichment
- Evidence-based evaluation
- Search Agent integration
- Personalized ranking

## 9. Current Limitations

- Provider-specific collection and storage policies
  have not yet been verified.
- Field availability has not yet been tested.
- Map search results may not represent every tea house
  in Seoul.
- English language support may require additional
  evidence collection.
- Deduplication thresholds require empirical validation.

## 10. Related Documents

- data_dictionary.md
- data_policy.md
- schema.sql

# Tea-Express V2 — Workflow 기반 아키텍처

[English](README.md) | 한국어

## 1. 프로젝트 개요 (Overview)

Tea-Express는 사용자의 관심사와 선호도를 기반으로 한국의 찻집 및 차 관련 체험을 탐색하는 AI 추천 시스템입니다.

V2는 V1에서 구현한 Hybrid Architecture의 대안으로 Workflow 기반 아키텍처를 탐색하기 위해 개발되었습니다.

LLM의 해석 및 계획 수립 작업과 Python의 결정론적 처리 작업을 분리하여 실행 순서, 외부 도구 사용, 근거 검증 및 후보 평가를 보다 명시적으로 제어할 수 있도록 구성했습니다.

시스템은 웹 기반 근거를 수집하고, 8개의 평가 기준에 따라 후보를 평가한 뒤, 근거가 부족한 항목에 대해 추가 조사를 수행합니다. 이후 재평가 및 최종 랭킹을 생성하며 평가에 사용된 근거를 추적할 수 있도록 구성했습니다.

### 현재 구현 범위

현재 구현은 한국 전통 차 문화로 알려진 서울 인사동을 대상으로 하는 개념 증명(Proof of Concept, PoC) 단계의 시스템입니다.

Workflow는 대상 지역을 변경할 수 있도록 구성되어 있으나, 개발 실험 및 과거 실행 결과는 인사동에 한정되어 있습니다. 다른 지역에 대한 일반화 가능성은 아직 검증하지 않았습니다.

본 버전은 지리적 서비스 범위의 확대보다는 아키텍처 설계, 근거 검증, 불확실성 처리 및 외부 도구 실행 제어에 초점을 맞추고 있습니다.

## 2. 문제 정의 (Problem Statement)

V1 개발 과정에서 LLM 기반 추천 시스템의 신뢰성과 제어 가능성에 관한 다음과 같은 문제를 검토하게 되었습니다.

- LLM의 지시문에 주로 의존하지 않고 외부 도구 사용을 어떻게 제어할 수 있는가?
- 생성된 평가 결과를 원본 근거와 어떻게 정확하게 연결할 수 있는가?
- 부족하거나 오래되었거나 서로 충돌하는 정보를 어떻게 처리할 수 있는가?
- 추가 조사를 근거가 부족한 평가 항목에 집중하도록 어떻게 구성할 수 있는가?
- 중간 평가 결과와 이후 변경 사항을 어떻게 보존하고 검토할 수 있는가?

V2에서는 명시적인 Workflow 실행 구조, 구조화된 검증, 제한된 도구 호출 및 근거 기반 재평가를 통해 이러한 문제에 접근했습니다.

Workflow 기반 구조가 반드시 더 정확하거나 저렴하다고 가정하기보다는, 시스템의 제어 가능성과 근거 추적 가능성을 높이는 것을 주요 설계 목표로 설정했습니다.

## 3. 시스템 아키텍처 (System Architecture)

메인 Workflow는 7개의 LLM 기반 작업 단계를 포함한 총 26개의 순차 실행 노드로 구성됩니다.

LLM은 검색 질의 생성, 후보 추출, 근거 해석, 평가 및 추가 조사 계획 수립을 담당합니다.

Python은 실행 순서, 외부 API 요청, 검증, 후보 선정, 상태 관리 및 랭킹을 담당합니다.

```mermaid
flowchart TD
    A["사용자 설정"] --> B["검색 질의 생성"]
    B --> C["질의 검증 및 웹 검색"]
    C --> D["후보 추출"]
    D --> E["중복 제거 및 후보 ID 할당"]
    E --> F["초기 근거 품질 평가"]
    F --> G["인용문 검증 및 근거 ID 준비"]
    G --> H["초기 적합성 평가"]
    H --> I["근거 ID 복원 및 적합성 집계"]
    I --> J["상위 후보 선정"]
    J --> K["추가 조사 대상 선정"]
    K --> L["추가 조사 계획 수립"]
    L --> M["계획 검증 및 제한된 도구 실행"]
    M --> N["재평가 준비"]
    N --> O["추가 근거 품질 평가"]
    O --> P["인용문 검증 및 근거 ID 준비"]
    P --> Q["재평가"]
    Q --> R["근거 ID 복원"]
    R --> S["최종 적합성 집계 및 재정렬"]
    S --> T["방문 정보 구성"]
    T --> U["최종 결과"]

    classDef llm fill:#EDE9FE,stroke:#7C3AED,color:#312E81
    classDef python fill:#CCFBF1,stroke:#0D9488,color:#134E4A
    classDef io fill:#F1F5F9,stroke:#64748B,color:#334155

    class B,D,F,H,L,O,Q llm
    class C,E,G,I,J,K,M,N,P,R,S,T python
    class A,U io
```

보라색 노드는 LLM 기반 작업을, 초록색 노드는 Python 기반 처리 작업을 나타냅니다.

가독성을 위해 실제 구현 노드 중 관련된 작업을 하나의 단계로 묶어 표현했습니다.

### LLM과 Python의 역할 분리

| LLM | Python |
|---|---|
| 검색 질의 생성 | 질의 검증 및 검색 실행 |
| 후보 추출 | 중복 제거 및 후보 ID 할당 |
| 근거 해석 | 원문 인용문 및 출처 검증 |
| 초기 적합성 평가 | 근거 ID 복원 및 적합성 집계 |
| 추가 조사 계획 수립 | 계획 검증 및 요청 횟수 제한 |
| 근거 재평가 | 최종 랭킹 및 평가 변화 추적 |

메인 Workflow에서 LLM Agent는 외부 검색 도구를 직접 호출하지 않습니다. 외부 도구 요청은 Python이 제어하는 실행 단계를 통해 수행됩니다.

## 4. 평가 체계 (Assessment Framework)

후보는 4개의 선호도 세그먼트에 속하는 총 8개의 평가 기준을 기반으로 평가됩니다.

| 세그먼트 | 주요 관심사 | 평가 기준 |
|---|---|---|
| S2 | 차 관련 활동 | `tea_walk`, `tea_exhibition_craft` |
| S3 | 휴식 및 교류 | `rest`, `conversation_company` |
| S4 | 한국 차 문화 | `korean_tea_learning`, `korean_tea_experience` |
| S5 | 차 전문성 및 시음 | `tea_expertise`, `guided_tasting` |

각 평가에는 평가 상태, 근거 강도, 판단 이유 및 해당하는 경우 근거 참조 정보가 포함됩니다.

### 평가 상태 (Assessment Status)

| 상태 | 의미 |
|---|---|
| `supported` | 확보된 근거가 평가 기준을 뒷받침하는 경우 |
| `contradicted` | 확보된 근거가 평가 기준과 반대되는 경우 |
| `unknown` | 확보된 근거만으로 판단하기 어려운 경우 |

### 근거 강도 (Evidence Strength)

| 강도 | 의미 |
|---|---|
| `strong` | 평가 기준을 충족하는 강한 근거 |
| `moderate` | 충분하지만 상대적으로 직접성이 낮은 근거 |
| `weak` | 관련성은 있으나 판단하기에는 부족한 근거 |
| `none` | 관련 근거가 없는 경우 |

Python 검증 로직은 평가 상태와 근거 강도의 허용 가능한 조합을 검사합니다.

예를 들어 `supported / weak` 조합은 허용하지 않으며, `unknown / none`은 근거 ID를 참조할 수 없습니다.

## 5. 주요 기능 (Key Features)

### 5.1 결정론적 Workflow 실행 제어

Workflow는 LLM 기반 작업과 Python 기반 작업의 실행 순서를 명시적으로 정의합니다.

이를 통해 실행 순서와 검증 경계를 확인할 수 있으며, 외부 도구 호출을 LLM의 자율적 판단에 의존하는 정도를 줄였습니다.

다만 Workflow의 실행 구조가 결정론적이라는 것이 개별 LLM 출력까지 항상 동일하다는 의미는 아닙니다.

### 5.2 근거 품질 검증 (Evidence Quality Validation)

수집된 근거는 대상 후보 및 지역과의 관련성을 기반으로 평가됩니다.

장소 일치 여부는 다음과 같이 분류합니다.

- `matched`: 대상 장소와 직접적으로 일치
- `contextual`: 대상 장소와 관련된 맥락적 근거
- `mismatched`: 대상 장소와 불일치
- `unknown`: 일치 여부 확인 불가

Python은 LLM이 반환한 인용문이 실제 수집된 원문에 존재하는지 검사합니다.

잘못된 개별 인용문은 제외하고 유효한 인용문은 보존할 수 있도록 구성했습니다.

장소 및 지역을 식별하는 핵심 근거가 잘못된 경우에는 설정된 정책에 따라 출처 전체를 제외하거나 예외를 발생시킵니다.

맥락적 근거는 관련된 S2 평가 항목에만 사용하도록 제한합니다.

원본 출처 데이터는 평가에 사용되는 근거와 별도로 보존합니다.

### 5.3 근거 ID 및 출처 ID 연결

LLM이 원본 인용문과 URL을 직접 다시 생성하는 대신, 수집된 근거와 출처에 식별자를 할당합니다.

```text
Candidate ID: place_001
Evidence ID:  place_001:e001
Source ID:    place_001:s001
```

LLM은 식별자를 반환하고 Python은 해당 식별자를 기반으로 원본 인용문과 URL을 복원합니다.

존재하지 않는 식별자와 다른 후보에 속하는 근거 및 출처 참조는 검증 과정에서 차단합니다.

이러한 구조는 근거의 구조적 추적 가능성을 높이지만, 평가의 의미적 정확성까지 독립적으로 보장하지는 않습니다.

### 5.4 불확실성 및 근거 최신성 처리

평가 상태, 근거 강도, 자료의 최신성 및 현재 제공 여부를 별도로 표현합니다.

자료의 최신성은 다음과 같이 구분합니다.

- 설정된 최신성 기간 이내의 근거
- 설정된 기간보다 오래된 근거
- 작성일을 확인할 수 없는 근거
- 작성일 정보가 충돌하는 근거
- 근거 없음

최근에 작성된 자료라도 활동의 현재 제공 여부는 `unverified`로 유지합니다.

근거가 부족한 경우 이를 자동으로 부적합하다고 판단하지 않고 `unknown`으로 처리합니다.

### 5.5 추가 조사 및 도구 호출 제한

추가 조사는 초기 평가에서 충분한 근거를 확보하지 못한 항목을 대상으로 진행합니다.

| 평가 상태 | 근거 강도 | 조사 우선순위 |
|---|---|---|
| `unknown` | `none` | High |
| `unknown` | `weak` | Medium |

Workflow는 LLM이 생성한 추가 조사 계획을 외부 요청 실행 전에 검증합니다.

추가 도구 요청은 후보당 최대 3회로 제한하며, 실패한 요청도 사용 횟수에 포함합니다.

동일 후보의 추가 조사 계획 내에서 중복된 요청은 차단합니다.

### 5.6 재평가 및 재정렬 (Reassessment and Reranking)

초기 평가 결과를 기반으로 후보의 순위를 계산하고 추가 조사 대상 후보를 선정합니다.

추가 조사 이후에는 확보된 근거를 재평가하고 후보의 적합성을 다시 집계합니다.

최종 랭킹은 다음 기준을 적용합니다.

1. Supported 평가 항목 수가 많은 후보 우선
2. Contradicted 평가 항목 수가 적은 후보 우선
3. 점수가 동일한 경우 기존 상대적 입력 순서 유지

초기 평가 결과와 재평가 결과를 보존하며, 평가 상태 및 근거 강도의 변화도 기록합니다.

### 5.7 API 사용량 추적

다음과 같은 API 사용 정보를 기록합니다.

- Gemini 입력 토큰
- Gemini 출력 토큰
- Gemini 전체 토큰
- Tavily 검색 요청 횟수
- Tavily 페이지 추출 요청 횟수

사용자가 입력한 가격 정보를 기반으로 예상 비용을 계산하는 기능도 제공합니다.

기본 설정은 다음과 같습니다.

| 설정 항목 | 값 |
|---|---:|
| 대상 지역 | 1개 |
| 선호도 세그먼트 | 4개 |
| 지역 및 세그먼트별 검색 질의 | 1개 |
| 추가 조사 대상 후보 | 최대 5개 |
| 후보당 추가 조사 요청 | 최대 3회 |
| 초기 검색 요청 | 4회 |
| 최대 추가 조사 요청 | 15회 |
| 이론적 최대 Tavily 요청 시도 횟수 | 19회 |

해당 수치는 기본 설정에서 애플리케이션이 수행하는 검색 및 추출 요청 시도 횟수의 상한입니다.

실제 과금 크레딧, API 제공자 내부의 재시도 또는 전체 시스템 비용을 의미하지는 않습니다.

### 5.8 방문 정보 및 선택적 수동 검토

Workflow는 지도 검색 URL을 생성하고 확보된 영업시간 근거를 보존합니다.

다만 해당 정보가 현재까지 유효하다고 가정하지 않습니다.

선택적으로 Google Places API를 활용하여 사람이 확인한 장소 연결 정보와 정규 영업시간을 조회할 수 있습니다.

별도의 과거 개발 스크립트에서는 수동 검토, 평가 오류 수정 및 저장된 중간 결과를 활용한 실행 복구 과정도 확인할 수 있습니다.

해당 스크립트는 메인 Workflow에서 자동으로 실행되는 기능은 아닙니다.

## 6. 주요 설계 결정 (Design Decisions)

| 설계 결정 | 목적 | Trade-off |
|---|---|---|
| 명시적 Workflow 구성 | 실행 순서와 제어 경계를 확인 가능하게 구성 | 자율 Agent 대비 유연성 감소 |
| Python 기반 도구 실행 | 요청 검증 및 조사 횟수 제한 | 구현 복잡성 증가 |
| ID 기반 근거 연결 | 원본 인용문과 URL 보존 | 식별자 관리 및 복원 로직 필요 |
| 평가 상태와 근거 강도 분리 | 불확실성을 명시적으로 표현 | 평가 스키마 복잡성 증가 |
| 추가 조사 전 초기 랭킹 | 선정된 후보에 조사 집중 | 잠재적으로 적합한 후보가 초기에 제외될 가능성 |
| 최신성과 현재 제공 여부 분리 | 과거 자료를 현재 정보로 단정하지 않음 | 별도의 현재성 검증 필요 |
| 결정론적 적합성 집계 | 투명한 랭킹 기준 제공 | 근거 강도와 최신성을 직접 반영하지 않음 |
| 중간 상태 보존 | 디버깅 및 과거 결과 분석 지원 | 저장 공간 및 유지보수 부담 증가 |

## 7. V1과 V2 비교

| 비교 항목 | V1 — Hybrid Architecture | V2 — Workflow-based Architecture |
|---|---|---|
| 실행 제어 | Agentic 실행과 Python 제어 혼합 | 명시적인 순차 Workflow |
| LLM 자율성 | 상대적으로 높음 | 지정된 작업으로 제한 |
| 도구 실행 | Agent 주도 및 Python 예산 제어 | Python 직접 제어 |
| 근거 처리 | 기존 근거 검증 로직 | 명시적인 품질 평가 및 ID 복원 단계 |
| 추가 조사 | 제약 조건을 포함한 Agent 주도 조사 | 구조화된 우선순위 기반 계획 및 실행 |
| 랭킹 | Python 기반 | 초기 랭킹 이후 재평가 및 재정렬 |
| 주요 설계 목적 | Agent의 유연성과 프로그램 제어 결합 | 명시적 실행 제어 및 근거 추적 가능성 |

해당 비교는 아키텍처의 구조적 차이를 설명하기 위한 것입니다.

정확도, 실행 시간, 신뢰성 및 API 비용에 대한 통제된 비교 실험은 아직 수행하지 않았습니다.

## 8. 프로젝트 구조 (Project Structure)

```text
02-workflow-based/
├── README.md
├── README.ko.md
├── requirements.txt
├── .gitignore
│
├── tea_search_workflow/
│   ├── .env.example
│   ├── __init__.py
│   ├── agent.py
│   ├── run_collection.py
│   ├── ranking.py
│   ├── id_links.py
│   ├── usage_tracker.py
│   ├── visit_info.py
│   ├── check_map_hours.py
│   ├── test_currentness.py
│   ├── test_follow_up.py
│   ├── test_id_links.py
│   ├── test_initial_assessment.py
│   ├── test_map_hours.py
│   ├── test_quality_connection.py
│   ├── test_quality_quotes.py
│   ├── test_reassessment.py
│   ├── test_visit_info.py
│   └── experiments/
│
├── examples/
│   ├── README.md
│   ├── README.ko.md
│   ├── 01_evidence_id_validation.json
│   ├── 02_quote_extraction_comparison.json
│   └── 03_offline_finalization.json
│
└── docs/
    ├── workflow_status.md
    ├── workflow_status.en.md
    ├── development_notes.md
    └── development_notes.ko.md
```

### 주요 모듈

| 모듈 | 역할 |
|---|---|
| `agent.py` | Workflow 정의, LLM 지시문, 도구 실행 및 근거 검증 |
| `run_collection.py` | Workflow 실행, 세션 설정 및 결과 저장 |
| `ranking.py` | 평가 기준, 중복 제거, 적합성 집계, 최신성 처리 및 랭킹 |
| `id_links.py` | 근거 및 출처 ID 준비, 검증 및 복원 |
| `usage_tracker.py` | API 사용량 추적 및 예상 비용 계산 |
| `visit_info.py` | 근거 기반 방문 정보 및 지도 검색 URL 생성 |
| `check_map_hours.py` | 선택적 Google Places API 연동 |

과거 개발 및 실험용 스크립트는 [experiments](tea_search_workflow/experiments/README.ko.md)에서 확인할 수 있습니다.

## 9. 설치 및 실행 방법 (Installation and Usage)

### 9.1 V2 디렉터리 이동

```bash
cd 02-workflow-based
```

### 9.2 가상환경 생성

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
source .venv/bin/activate
```

### 9.3 의존성 설치

```bash
python -m pip install -r requirements.txt
```

라이브러리 간 의존성 충돌 확인:

```bash
python -m pip check
```

### 9.4 환경변수 설정

`tea_search_workflow/.env.example`을 복사하여 `tea_search_workflow/.env` 파일을 생성합니다.

Windows PowerShell:

```powershell
Copy-Item tea_search_workflow/.env.example tea_search_workflow/.env
```

macOS / Linux:

```bash
cp tea_search_workflow/.env.example tea_search_workflow/.env
```

필요한 API Key를 설정합니다.

```dotenv
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=your_google_api_key
TAVILY_API_KEY=your_tavily_api_key

# 선택적 Google Places API 연동
GOOGLE_MAPS_API_KEY=your_google_maps_api_key
```

실제 API Key 및 `.env` 파일은 GitHub에 업로드하지 않습니다.

### 9.5 메인 Workflow 실행

```bash
python -m tea_search_workflow.run_collection
```

기본 설정에서는 인사동을 대상으로 세그먼트별 검색 질의 1개를 실행하고, 최대 5개의 후보를 추가 조사 대상으로 선정합니다.

설정값은 `run_collection.py`에서 변경할 수 있습니다.

중간 결과와 최종 결과는 `tea_search_workflow/outputs/` 아래에 실행 시점별 디렉터리로 저장됩니다.

**메인 Workflow를 실행하면 외부 API가 호출되며 비용이 발생할 수 있습니다.**

## 10. 테스트 (Testing)

평가 검증, 근거 추적, 추가 조사 제한, 불확실성 처리, 랭킹 및 방문 정보 처리를 확인하기 위한 회귀 테스트 모듈 9개를 포함합니다.

| 테스트 모듈 | 검증 내용 |
|---|---|
| `test_currentness.py` | 근거 최신성 및 현재 제공 여부 처리 |
| `test_follow_up.py` | Mock 도구 실행, 조사 우선순위 및 요청 제한 |
| `test_id_links.py` | 근거 및 출처 ID 복원 |
| `test_initial_assessment.py` | 평가 검증, 적합성 집계 및 후보 선정 |
| `test_map_hours.py` | Mock 기반 Google Places API 연동 |
| `test_quality_connection.py` | 근거 품질 검증 및 Workflow 단계 연결 |
| `test_quality_quotes.py` | 개별 인용문 및 출처 단위 검증 |
| `test_reassessment.py` | 재평가, 평가 변화 추적 및 재정렬 |
| `test_visit_info.py` | 영업시간 근거 및 지도 검색 URL |

### 회귀 테스트 실행

`02-workflow-based` 디렉터리에서 다음 명령어를 실행합니다.

```bash
python -m tea_search_workflow.test_currentness
python -m tea_search_workflow.test_follow_up
python -m tea_search_workflow.test_id_links
python -m tea_search_workflow.test_initial_assessment
python -m tea_search_workflow.test_map_hours
python -m tea_search_workflow.test_quality_connection
python -m tea_search_workflow.test_quality_quotes
python -m tea_search_workflow.test_reassessment
python -m tea_search_workflow.test_visit_info
```

### 검증 결과

2026년 12월 검토한 실행 환경에서 기존 회귀 테스트 모듈 9개가 모두 통과했습니다.

설치된 라이브러리의 의존성 검사인 `pip check`도 정상적으로 통과했습니다.

해당 테스트는 로컬 테스트 데이터와 Mock 기반 외부 도구 실행을 사용하므로 실제 End-to-End 추천 실행을 필요로 하지 않습니다.

테스트 통과는 해당 테스트에서 검증한 구현 동작을 의미하며, 전체 추천 정확도나 LLM의 신뢰성을 보장하는 것은 아닙니다.

## 11. 과거 개발 실험 (Historical Experiments)

2026년 9월 개발 과정에서 수행한 실험 결과 중 일부는 [examples 디렉터리](examples/README.ko.md)에서 확인할 수 있습니다.

| 실험 | 관찰된 결과 |
|---|---|
| 근거 ID 연결 검증 | 후보 5곳, Mock 도구 요청 12회, 실제 Tavily 요청 0회 |
| 근거 인용문 추출 | 특정 후보의 추출 인용문 1개에서 6개로 증가 |
| 평가 결과 비교 | 동일 후보의 Supported 평가 항목 0개에서 3개로 증가 |
| 오프라인 최종 처리 | 최종 처리 단계에서 추가 API 호출 없이 후보 5곳 처리 |

해당 자료는 과거 개발 실험의 요약 결과이며 통제된 벤치마크 실험 결과는 아닙니다.

Supported 평가 항목의 증가가 추천 정확도의 향상을 의미하지는 않습니다.

또한 Tavily 요청이 0회였다는 사실이 전체 LLM 사용량 또는 실험 비용이 0이라는 의미는 아닙니다.

추가적인 설계 결정, 과거 실험 및 포트폴리오 공개 준비 과정의 변경 사항은 [개발 기록](docs/development_notes.ko.md)에서 확인할 수 있습니다.

## 12. 현재 한계 (Limitations)

- LLM 기반 평가 결과는 실행마다 달라질 수 있습니다.
- 원문 인용문 검증이 의미적 관련성이나 사실의 정확성을 보장하지는 않습니다.
- 고정된 Workflow는 일부 입력에 대해 불필요한 단계를 실행할 수 있습니다.
- 개별 추가 조사 결과에 따라 조사 계획을 실시간으로 변경하는 구조는 아닙니다.
- 후보 중복 제거는 주로 정규화된 이름과 주소를 기반으로 수행합니다.
- 랭킹에 근거 강도와 자료 최신성을 직접적인 가중치로 반영하지 않습니다.
- 후보 ID는 개별 실행에 종속되며 여러 실행 간에 유지되는 영구 식별자는 아닙니다.
- 활동의 현재 제공 여부 및 영업시간은 자동으로 검증되지 않습니다.
- 과거 실험 스크립트는 기존 저장 결과에 의존하며 실행을 위해 수정이 필요할 수 있습니다.
- 포트폴리오 공개 준비 과정에서는 최신 평가 지시문을 적용한 전체 End-to-End Workflow를 재실행하지 않았습니다.
- V1 대비 비교 성능은 아직 검증하지 않았습니다.

## 13. 향후 개선 방향 (Future Improvements)

향후 연구 및 개발 방향은 다음과 같습니다.

- Hybrid, Workflow, Single-Agent, Multi-Agent 아키텍처의 통제된 비교 실험
- 반복 실행을 통한 LLM 출력 일관성 평가
- 사람이 검증한 정답 데이터를 활용한 근거 관련성 및 평가 정확도 측정
- 실행 시간, 토큰 사용량, 도구 요청 횟수 및 전체 비용 측정
- 개선된 장소 식별 및 중복 제거 방식
- 근거 강도와 최신성을 고려한 랭킹
- 조건부 Workflow 실행 및 적응형 추가 조사 전략
- 개선된 체크포인트 관리 및 실행 복구
- 보다 정교한 의미적 근거 검증

위 항목은 현재 구현된 기능이 아니라 향후 검토할 연구 및 개발 방향입니다.

## 14. 기술 스택 (Technology Stack)

| 기술 | 사용 목적 | 검토 환경 버전 |
|---|---|---|
| Python | Workflow 제어, 검증 및 데이터 처리 | 3.14.6 |
| Google ADK | Agent 및 Workflow 오케스트레이션 | 2.8.0 |
| Google GenAI SDK | Gemini 연동 | 2.22.0 |
| Gemini | LLM 기반 해석 및 평가 | `gemini-3.6-flash`로 설정 |
| Tavily Python | 웹 검색 및 페이지 추출 | 0.8.1 |
| Python-dotenv | 환경변수 관리 | 1.2.3 |
| unittest / unittest.mock | 회귀 테스트 및 Mock 실행 | Python 표준 라이브러리 |
| Google Places API | 선택적 장소 연결 및 영업시간 조회 | 선택적 연동 |

라이브러리 버전은 최초 개발 환경을 복원한 것이 아니라 2026년 12월 회귀 테스트를 수행한 환경을 기준으로 기록했습니다.

새로운 가상환경에서의 독립 설치 검증 및 실제 API 호환성 검사는 아직 수행하지 않았습니다.

---

본 프로젝트는 AI 기반 추천 시스템의 다양한 아키텍처를 탐색하는 Tea-Express 프로젝트의 일부입니다.

# Tea-Express V3

## 근거 검증 및 Reviewer 기반 가드레일을 적용한 단일 에이전트 아키텍처

[English README](./README.md)|한국어

## 프로젝트 개요

Tea-Express는 사용자의 선호도를 기반으로 국내 찻집, 차 관련 활동 및 문화 체험 공간을 추천하는 AI 기반 추천 시스템입니다.

V2의 Workflow Architecture와 달리, V3에서는 하나의 중심 LLM Agent가 실행 과정에서 필요한 도구를 자율적으로 선택하고, 근거를 수집하여 후보 장소를 평가하고 추천하도록 설계하였습니다.

본 버전은 Agent의 자율적인 의사결정 능력을 유지하면서 추천 결과의 신뢰성을 개선하는 데 중점을 두었습니다.

## 개발 배경

개발 과정에서 다음과 같은 문제를 확인하였습니다.

- 충분한 근거 없이 평가 결과가 생성되는 문제
- 검색 요약과 실제 웹페이지 원문 사이의 불일치
- Reviewer가 검토한 평가와 Agent의 최종 평가 사이의 불일치
- 사용자의 필수 조건에 대한 근거가 부족함에도 추천이 이루어지는 문제
- 반복적인 도구 호출과 오류 수정에 따른 실행 비용 증가

이러한 문제를 완화하기 위해 근거 검증, Reviewer 기반 검증, 제한된 재시도 및 근거 기반 추천 보류 기능을 구현하였습니다.

## 시스템 아키텍처

```mermaid
flowchart TD
    A[사용자 요청] --> B[Main Agent]
    P[평가 원칙] --> B
    B --> C[검색 도구]
    B --> D[웹페이지 원문 추출]
    C --> E[Tavily API]
    D --> E
    C --> F[수집된 근거]
    D --> F
    F --> B
    B --> G[LLM 기반 Reviewer]
    G --> B
    B --> H[구조화된 출력]
    H --> I[Python 검증]
    F --> I
    I --> J{검증 오류 존재 여부}
    J -->|재시도 가능| B
    J -->|오류 없음 또는 재시도 한도 도달| K[검증 수준별 분류]
    K --> L[추천 결과]
    K --> M[실행 기록]
```

V3는 하나의 Main Agent와 이를 보조하는 LLM 기반 Reviewer, Python 기반 검증 모듈로 구성됩니다.

따라서 엄밀하게는 완전히 독립적인 단일 에이전트가 아닌 Reviewer 기반 가드레일을 갖춘 단일 중심 Agent 구조입니다.

## 핵심 기능

### 1. 자율적인 도구 선택

Main Agent가 실행 과정에서 필요한 도구를 직접 선택하도록 구현하였습니다.

- `search_places`: Tavily API를 활용한 후보 장소 검색
- `read_page`: 웹페이지 원문 추출 및 근거 수집
- `review_evidence`: 후보 장소 평가에 대한 추가 검토 요청

### 2. Principle 기반 평가

평가 원칙은 `Principle.txt`에서 별도로 관리합니다.

| 시나리오 | 평가 기준 |
|---|---|
| S2 — 차와 산책 및 문화 활동 | `tea_walk`, `tea_exhibition_craft` |
| S3 — 휴식 및 대화 | `rest`, `conversation_company` |
| S4 — 한국차 학습 및 체험 | `korean_tea_learning`, `korean_tea_experience` |
| S5 — 차 전문성 및 안내형 시음 | `tea_expertise`, `guided_tasting` |

각 평가에는 평가 상태, 근거 강도, 평가 이유, 근거 인용문 및 출처 URL이 포함됩니다.

영어 지원 여부는 별도로 평가하며, S4 또는 사용자가 명시적으로 요청한 경우 필수 조건으로 적용합니다.

### 3. 근거 검증

Agent가 제시한 인용문이 수집된 웹페이지 원문 또는 검색 요약에 실제로 존재하는지 확인합니다.

| 검증 상태 | 설명 |
|---|---|
| `verified` | 수집된 웹페이지 원문에서 인용문 확인 |
| `summary_only` | 검색 요약에서만 인용문 확인 |
| `summary_unmatched` | 검색 요약에서 인용문 확인 불가 |
| `mismatch` | 수집된 웹페이지 원문과 인용문 불일치 |
| `not_checked` | 독립적인 근거 검증 미완료 |

인용문 일치 여부만으로 정보의 사실성이나 현재 유효성을 보장할 수는 없습니다.

### 4. Reviewer 기반 검증

보조적인 LLM 기반 Reviewer가 후보 장소 평가의 논리적 일관성을 검토합니다.

Reviewer가 검토한 평가와 Agent의 최종 평가가 일치하는지 추적하며, 검토 이후 평가가 변경된 경우 추가 검토가 필요하도록 구현하였습니다.

### 5. 제한된 재시도 메커니즘

검증 과정에서 오류가 발견되면 Main Agent에게 오류 정보를 전달하여 출력을 수정하도록 합니다.

대표 실행 사례에서는 최초 실행을 포함하여 최대 3회의 시도가 허용되었습니다.

최대 시도 횟수 이후에도 해결되지 않은 오류는 최종 검증 상태에 반영합니다.

### 6. 검증 수준별 결과 분류

추천 결과를 다음 네 가지 그룹으로 구분합니다.

- `fully_verified`
- `structurally_valid_only`
- `unverified`
- `invalid`

완전 검증은 구현된 검증 조건을 충족했다는 의미이며, 실제 정보의 정확성이나 모든 사용자 선호도 충족을 보장하지는 않습니다.

### 7. 근거 기반 추천 보류

사용자의 필수 조건을 충족한다는 근거가 충분하지 않은 경우 무리하게 추천하지 않고 `no_match`를 반환할 수 있도록 설계하였습니다.

## 실험 결과

2026년 10월 11일에 수행한 기존 실행 기록 중 세 가지 대표 사례를 선정하였습니다.

모든 실험은 서울 인사동 지역을 대상으로 수행되었습니다.

| 평가 항목 | S2 | S3 | S4 |
|---|---:|---:|---:|
| 전체 시도 횟수 | 3회 | 2회 | 3회 |
| 최초 검증 오류 | 2개 | 5개 | 6개 |
| 최종 검증 오류 | 1개 | 0개 | 0개 |
| 완전 검증 추천 | 1개 | 0개 | 0개 |
| 구조적 검증만 통과한 추천 | 1개 | 0개 | 0개 |
| 추천 상태 | Recommended | No match | No match |

### S2 — 부분적 검증 성공

실행 ID: `20261011_095038_389342`

검증 오류 변화: **2 → 1 → 1**

Reviewer 검토 불일치 오류는 해결되었으나, 최종 시도 이후에도 출처 검증 오류가 남았습니다.

아름다운차박물관은 `fully_verified`, 경인미술관 전통다원은 `structurally_valid_only`로 분류되었습니다.

### S3 — Reviewer 일관성 검증 및 추천 보류

실행 ID: `20261011_093609_040391`

검증 오류 변화: **5 → 0**

두 번째 시도에서 기록된 Reviewer 일관성 오류를 모두 해결하였습니다.

그러나 편안한 휴식 및 동행과의 대화 적합성에 대한 충분한 근거를 확보하지 못하여 `no_match`를 반환하였습니다.

### S4 — 출처 검증 및 영어 지원 조건

실행 ID: `20261011_090931_618368`

검증 오류 변화: **6 → 1 → 0**

세 번째 시도에서 기록된 검증 오류를 모두 해결하였습니다.

그러나 외국인 방문객을 대상으로 영어로 한국차 설명이나 다도 체험을 진행한다는 충분한 근거를 확보하지 못하여 `no_match`를 반환하였습니다.

### 관찰된 검증 오류 감소율

- 최초 검증 오류: 13개
- 최종 검증 오류: 1개
- 관찰된 검증 오류 감소율: 92.3%
- 잔여 검증 오류가 없는 실행: 3개 중 2개

해당 수치는 선정된 세 가지 기존 실행에서 관찰된 검증 오류 감소율이며, 전체 시스템의 추천 정확도나 일반화된 신뢰성을 의미하지 않습니다.

충분한 근거를 추가로 확보하는 대신 기존 평가를 `unknown`으로 변경하여 오류가 해결되었을 가능성도 존재합니다.

대표 실행 기록은 [examples 폴더](./examples)에서 확인할 수 있습니다.

## 기술 스택

- Python
- Google Agent Development Kit (ADK)
- Google Gemini API
- Tavily API
- Python 기반 검증
- JSON
- python-dotenv

## 프로젝트 구조

```text
03-single-agent/
├── agent.py
├── tools.py
├── reviewer.py
├── validation.py
├── run.py
├── Principle.txt
├── followup.py
├── ranking.py
├── recheck_offline.py
├── test_*.py
├── examples/
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── README_KR.md
```

| 파일 | 역할 |
|---|---|
| `agent.py` | Main Agent 설정 |
| `tools.py` | 검색, 원문 추출 및 근거 검증 |
| `reviewer.py` | LLM 기반 평가 검토 |
| `validation.py` | 구조화된 출력 검증 |
| `run.py` | 실행, 재시도 및 결과 처리 |
| `Principle.txt` | 평가 원칙 |
| `followup.py` | 후속 요청 처리 관련 보조 기능 |
| `ranking.py` | 순위 산정 관련 보조 기능 |
| `recheck_offline.py` | 저장된 결과의 오프라인 재검증 |
| `test_*.py` | 테스트 및 검증 코드 |
| `examples/` | 선정된 기존 실행 기록 |

## 설치 및 실행 방법

필요한 라이브러리를 설치합니다.

```bash
pip install -r requirements.txt
```

`.env.example`을 참고하여 `.env` 파일을 생성합니다.

```env
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=your_google_api_key
TAVILY_API_KEY=your_tavily_api_key
```

`run.py`에서 실행할 사전 정의 시나리오를 선택한 후 실행합니다.

```bash
python run.py
```

실제 Agent 실행에는 유효한 API Key가 필요하며 API 사용 비용이 발생할 수 있습니다.

## 테스트 및 검증

2026년 12월 버전 복구 과정에서 다음 오프라인 검사를 수행하였으며 정상적으로 통과하였습니다.

```bash
python -m py_compile tools.py
python test_source_verification.py
python test_review_tracker.py
python test_integration.py
```

출처 검증, Reviewer 일관성 추적, 검토 실패 처리 및 검증 구성 요소 간 통합 동작을 확인하였습니다.

일부 추가 테스트는 기존 전체 실행 기록 또는 실제 API 접근을 필요로 합니다.

## 버전 복구 및 한계점

본 버전은 2026년 10월 Single-Agent 개발 단계에서 보존된 코드와 실행 기록을 기반으로 2026년 12월에 복구한 버전입니다.

Multi-Agent 개발 과정에서 추가된 도구 호출 예산 관리 관련 의존성을 복구된 `tools.py`에서 제거하였습니다.

현재 한계점은 다음과 같습니다.

- 10월 당시 원본 소스 코드와 완전히 동일한 버전인지는 확인되지 않았습니다.
- 복구 이후 전체 Agent의 실제 API 기반 End-to-End 실행은 수행하지 않았습니다.
- 기존 실험 범위가 서울 인사동 지역에 한정되어 있습니다.
- S5 시나리오에 대한 실제 실행 검증은 완료되지 않았습니다.
- 이후 수정된 일부 평가 원칙에 대한 실제 실행 재검증은 수행하지 않았습니다.
- 엄격한 근거 요구 조건으로 인해 적합할 가능성이 있는 장소도 추천에서 제외될 수 있습니다.
- Agent의 원본 추천 요약에는 전체 검증을 통과하지 못한 장소가 포함될 수 있습니다.
- 제한된 재시도는 전체 도구 호출 예산을 관리하는 구조는 아닙니다.
- 외부 웹페이지 원문 및 전체 실행 기록은 공개 저장소에 포함하지 않았습니다.

## V4 Multi-Agent Architecture로의 발전

V3에서는 Agent의 자율적인 의사결정과 근거 검증 및 제한된 오류 수정 메커니즘을 결합하였습니다.

그러나 검색, 평가 및 추천 결과 생성이 하나의 Main Agent에 집중되어 있어 실행 제어, 책임 분리 및 유지보수 측면에서 한계가 존재합니다.

이를 바탕으로 V4에서는 다음과 같은 방향으로 아키텍처를 발전시키고자 합니다.

- 역할별 전문 Agent 구성
- 중앙 Orchestrator를 통한 실행 관리
- Agent별 Principle 및 Contract 정의
- 검색 예산 관리
- 검증 및 종료 조건 관리
- 자연어 기반 사용자 의도 분석
- 사용자 선호도 기반 개인화된 순위 산정

## 프로젝트 발전 과정

| 버전 | 아키텍처 | 주요 개발 목적 |
|---|---|---|
| V1 | Hybrid Workflow and Agentic AI | 초기 추천 시스템 구현 |
| V2 | Workflow Architecture | 구조화된 실행 |
| V3 | Single-Agent Architecture with Guardrails | Agent의 자율성 및 신뢰성 개선 |
| V4 | Multi-Agent Architecture | 오케스트레이션 및 개인화 |

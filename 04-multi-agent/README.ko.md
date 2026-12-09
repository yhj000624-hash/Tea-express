# V4 — 멀티 에이전트 아키텍처

[English](./README.md) | **한국어** | [테스트 결과](TEST_RESULTS.ko.md) | [전체 프로젝트](../README.ko.md)

## 1. 프로젝트 개요

Tea-Express는 사용자의 취향과 선호 조건을 기반으로 한국의 찻집, 차 관련 활동 및 문화 체험을 추천하는 AI 기반 추천 시스템이다.

V4에서는 사용자 의도 분석, 정보 검색, 근거 기반 평가 및 독립적인 검토 역할을 전문화된 Agent로 분리하는 Multi-Agent Architecture를 구현하였다.

하나의 LLM Agent가 전체 추천 과정을 담당하는 대신, Python 기반 Main Orchestrator가 Agent 실행 순서, 중간 결과 검증, 실행 예산 및 최종 추천 판단을 제어하도록 설계하였다.

이번 버전의 주요 목적은 명시적인 Agent별 역할과 결정론적 실행 제어를 통해 LLM 기반 추천 시스템의 제어 가능성, 추적 가능성 및 신뢰성을 어떻게 개선할 수 있는지 탐구하는 것이다.

## 2. 개발 배경

이전 Single-Agent Architecture를 개발하는 과정에서 다음과 같은 문제를 관찰하였다.

- 수집된 근거가 충분하지 않은 상황에서도 긍정적인 평가가 생성되는 문제
- Reviewer의 판단과 최종 추천 결과 사이의 불일치
- 평가에 사용된 인용문에 대한 추가적인 출처 검증 필요성
- 반복적인 검색 및 검토에 따른 실행 복잡성과 잠재적인 API 비용 증가
- 하나의 Agent에 여러 역할이 집중되면서 발생하는 오류 원인 추적의 어려움

이러한 문제를 해결하기 위한 대안으로 역할 분리, 명시적인 Agent Contract 및 결정론적 Orchestration을 중심으로 V4를 개발하였다.

Multi-Agent Architecture로의 전환은 개발 과정에서 관찰된 신뢰성 문제를 바탕으로 이루어졌으며, Multi-Agent 방식의 성능 우위가 실험적으로 입증되었음을 의미하지는 않는다.

## 3. 프로젝트 범위

초기 PoC(Proof of Concept)는 서울 인사동 지역의 찻집과 차 관련 체험을 중심으로 진행하였다.

시스템은 다음과 같은 사용자 요구를 처리할 수 있도록 설계하였다.

- 자연어 기반 사용자 요청
- 지역 선호 조건
- 차 관련 활동
- 선호하는 분위기
- 동행자 정보
- 추가적인 사용자 선호 조건
- 근거 기반 평가
- 불확실성을 고려한 추천 판단

아키텍처 자체는 지역 정보를 입력받을 수 있도록 설계되어 있으나, 인사동 이외의 지역에 대한 체계적인 검증은 아직 수행하지 않았다.

## 4. 개발 단계

| Phase | 개발 목표 | 구현 상태 |
|---|---|---|
| Phase 1 | Multi-Agent Architecture | 구현 완료 |
| Phase 2 | Harness Engineering | 구현 및 오프라인 검증 |
| Phase 3 | Natural Language Search | 구현 및 오프라인 검증 |
| Phase 4 | Personalized Ranking | 부분 구현 |

Phase 4에서는 개인화 가중치와 점수를 계산하는 독립적인 모듈을 구현하였다. 다만 해당 모듈은 아직 Main Orchestrator의 최종 추천 파이프라인에 통합되지 않았다.

## 5. 시스템 아키텍처

```mermaid
flowchart TD
    U[사용자 요청] --> O[Main Orchestrator]

    O --> I[Intent Agent]
    I --> IV[Intent 검증]

    IV --> S[Search Agent]
    S --> T[검색 및 페이지 조회 도구]
    T --> S
    S --> SV[Search 결과 검증]

    SV --> E[Evaluation Agent]
    E --> EV[Evaluation 결과 검증]
    EV --> Q[출처 및 인용문 검증]

    Q --> R[Reviewer Agent]
    R --> CV[Agent 간 일관성 검증]

    CV --> D[결정론적 추천 판단]
    D --> F[구조화된 JSON 출력]

    H[실행 예산 및 재시도 제어] -.-> I
    H -.-> S
    H -.-> E
    H -.-> R
    H -.-> T

    IV -->|검증 실패| X[구조화된 오류]
    SV -->|검증 실패| X
    EV -->|검증 실패| X
    CV -->|검증 실패| X

    P[독립적인 개인화 점수 계산 모듈]
```

Main Orchestrator는 별도의 LLM Agent가 아닌 Python 기반 실행 제어 모듈이다.

네 개의 전문화된 LLM Agent는 순차적으로 실행되며, 중간 결과는 구조화된 JSON 객체를 통해 전달된다.

각 Agent 호출에는 별도의 ADK Session을 사용한다.

Personalized Scoring은 현재 Main Pipeline에 연결되지 않았으므로 아키텍처에서 독립적인 구성 요소로 표시하였다.

## 6. Agent별 역할 및 Contract

### Main Orchestrator

주요 역할:

- Agent 실행 순서 제어
- 구조화된 중간 결과 전달
- Agent 출력 검증
- 실행 예산 및 재시도 조건 관리
- 출처 및 인용문 검증 수행
- 검증 실패 시 파이프라인 중단
- 최종 추천 상태 결정

Main Orchestrator는 새로운 추천 근거를 직접 생성하지 않는다.

### Intent Agent

주요 역할:

- 자연어 요청을 구조화된 검색 의도로 변환
- 사용자가 명시한 선호 조건 추출
- 누락된 정보에 대한 불확실성 유지

출력 필드:

- `location`
- `activities`
- `atmosphere`
- `companions`
- `preferences`

Intent Agent는 외부 검색이나 최종 추천을 수행하지 않는다.

### Search Agent

주요 역할:

- 사용자 요청에 적합할 가능성이 있는 찻집 및 차 관련 체험 탐색
- 추적 가능한 근거 수집
- 필요한 경우 출처 페이지 조회
- 후보 이름, 주소, 인용문 및 출처 URL 기록
- 추가 확인이 필요한 질문 기록

사용 가능한 도구:

- `search_places`
- `read_page`

Search Agent는 정보 수집을 담당하며 최종 평가나 추천 판단을 수행하지 않는다.

### Evaluation Agent

주요 역할:

- 사전에 정의된 8개 평가 기준을 기반으로 후보 평가
- 평가 상태 및 근거 강도 결정
- 평가 결과와 근거 인용문 및 출처 URL 연결
- 충분한 근거가 없는 경우 불확실성 유지

Evaluation Agent는 Search Agent가 수집한 정보를 기반으로 평가하며, 외부 검색 도구를 직접 사용하지 않는다.

### Reviewer Agent

주요 역할:

- 평가 주장과 근거 사이의 관계 검토
- 근거가 부족하거나 부적절한 평가 탐지
- 불확실성 처리의 적절성 검토
- 구조화된 검토 결과 반환

검토 상태:

- `pass`
- `fail`
- `uncertain`

Reviewer Agent는 외부 정보를 직접 검색하지 않으며, 이전 단계에서 전달된 정보를 기반으로 검토한다.

역할 분리는 추가적인 검토 절차를 제공하지만, LLM 판단의 통계적 독립성을 보장하지는 않는다.

## 7. 자연어 기반 사용자 의도 분석

Intent Agent는 자연어 사용자 요청을 Search Agent에 전달할 수 있는 구조화된 데이터로 변환한다.

입력 예시:

> 서울에서 친구와 함께 한국 차에 대해 배울 수 있는 조용한 찻집을 찾고 싶어요. 영어로 소통할 수 있는 직원이 있으면 좋겠어요.

구조화된 출력 예시:

```json
{
  "location": "Seoul",
  "activities": ["korean_tea_learning"],
  "atmosphere": ["peaceful"],
  "companions": ["friend"],
  "preferences": ["English-speaking staff"]
}
```

Main Orchestrator는 Intent Agent의 출력 구조를 검증한 이후 Search Agent를 실행한다.

Search Agent에는 원본 사용자 요청과 검증된 Search Intent가 함께 전달된다.

이를 통해 원래 사용자 요청의 맥락을 유지하면서 구조화된 검색 조건을 활용할 수 있도록 하였다.

현재 검증은 데이터 구조와 필드의 유효성을 중심으로 수행하며, 자연어 해석의 의미적 정확성까지 보장하지는 않는다.

## 8. 평가 프레임워크

후보 장소는 네 가지 선호 유형으로 구성된 8개의 평가 기준을 기반으로 평가한다.

| 선호 유형 | 평가 기준 | Criterion ID |
|---|---|---|
| 문화 탐방 | 차와 산책 | `tea_walk` |
| 문화 탐방 | 차, 전시 및 공예 | `tea_exhibition_craft` |
| 휴식 및 교류 | 휴식 | `rest` |
| 휴식 및 교류 | 대화 및 동행 | `conversation_company` |
| 한국 차 문화 | 한국 차 학습 | `korean_tea_learning` |
| 한국 차 문화 | 한국 차 체험 | `korean_tea_experience` |
| 차 전문성 | 차 전문 지식 및 안내 | `tea_expertise` |
| 차 전문성 | 안내가 제공되는 시음 | `guided_tasting` |

### 평가 상태

| 상태 | 의미 |
|---|---|
| `supported` | 평가 기준을 뒷받침하는 충분한 근거가 존재함 |
| `unknown` | 적합성을 판단하기 위한 근거가 부족함 |
| `contradicted` | 평가 기준에 부합하지 않는다는 충분한 근거가 존재함 |

### 근거 강도

| 강도 | 의미 |
|---|---|
| `strong` | 직접적이고 충분한 근거 |
| `moderate` | 일부 제한이 있으나 의미 있는 근거 |
| `weak` | 제한적이거나 간접적인 근거 |
| `none` | 관련 근거가 존재하지 않음 |

평가 상태와 근거 강도를 분리하여 불확실한 정보가 확정적인 추천으로 처리되는 것을 방지하고자 하였다.

구조적 검증에서는 8개 평가 기준의 완전성, 허용된 상태 값, 평가 상태와 근거 강도의 일관성 및 필수 근거 필드를 확인한다.

## 9. 근거 검증 및 Reviewer 검토

V4에서는 검증 과정을 세 가지 유형으로 분리하였다.

### 구조적 검증

Python 검증 함수는 다음 항목을 확인한다.

- 후보 식별 정보
- 필수 데이터 필드
- 평가 기준
- 허용된 상태 값
- 근거 필드의 일관성
- Reviewer 출력의 완전성

### 출처 및 인용문 검증

검색 및 페이지 조회 과정에서 수집한 출처 내용을 저장한다.

출처 검증 함수는 평가에 사용된 인용문이 해당 출처의 수집된 내용에 실제로 포함되어 있는지 확인한다.

| 검증 상태 | 의미 |
|---|---|
| `verified` | 수집된 페이지 내용과 인용문이 일치함 |
| `mismatch` | 수집된 페이지에 해당 인용문이 존재하지 않음 |
| `summary_only` | 페이지 내용은 확인되지 않았으나 검색 요약과 일치함 |
| `summary_unmatched` | 수집된 검색 요약과 인용문이 일치하지 않음 |
| `not_checked` | 해당 출처 내용이 수집되지 않음 |
| `no_evidence` | 인용문과 출처 URL이 제공되지 않음 |

이외에도 출처 URL 또는 인용문이 누락된 경우를 처리하는 상태가 존재한다.

현재 검증은 수집된 텍스트에 대한 정확한 문자열 포함 여부를 확인하는 방식이다.

따라서 인용문의 의미적 적합성, 출처의 신뢰도 및 현재 서비스 제공 여부까지 독립적으로 검증하는 것은 아니다.

### Reviewer 기반 검토

Reviewer Agent는 전달된 근거가 평가 주장을 뒷받침하는지 검토한다.

예를 들어 전통차를 온라인으로 판매한다는 정보만으로 해당 장소가 편안한 휴식 공간을 제공한다고 판단할 수는 없다.

이러한 근거와 평가 주장 사이의 불일치를 검증하기 위한 Reviewer Challenge 데이터가 프로젝트에 포함되어 있다.

## 10. Harness Engineering

V4에서는 LLM 외부에 결정론적인 실행 제어 구조를 구현하였다.

### 실행 예산

| 예산 유형 | 기본 제한 |
|---|---:|
| 검색 도구 호출 | 파이프라인당 6회 |
| 페이지 조회 호출 | 파이프라인당 6회 |
| Agent 실행 시도 | Agent 단계별 2회 |

실행 예산은 프롬프트에만 의존하지 않고 Python 코드에서 직접 관리한다.

검색 및 페이지 조회 함수에는 예산 관리 Decorator를 적용하였다.

ContextVar를 사용하여 현재 실행 중인 파이프라인과 도구 호출 예산을 연결한다.

### 재시도 정책

다음과 같은 일시적인 오류에 대한 재시도 기능을 구현하였다.

- `TimeoutError`
- `ConnectionError`

최대 실행 시도 횟수는 실행 예산에 의해 제한된다.

재시도 대상이 아닌 오류는 자동으로 재시도하지 않는다.

### Fail-Fast 검증

Intent, Search, Evaluation 또는 Reviewer 단계에서 유효하지 않은 결과가 감지되면 이후 실행을 중단할 수 있도록 구현하였다.

실행 예산 및 재시도 예산이 소진되면 구조화된 오류 결과를 반환한다.

현재 Harness는 도구 호출 횟수와 Agent 실행 시도 횟수를 제어하며, 전체 토큰 사용량, 금전적 비용 및 실행 시간에 대한 완전한 예산 관리 기능은 구현하지 않았다.

## 11. 최종 추천 의사결정

최종 추천 판단은 결정론적인 Python 로직을 통해 수행한다.

Evaluation Agent의 평가 상태와 Reviewer 판단 및 출처 검증 결과를 결합하여 `effective_status`를 생성한다.

기존 평가 상태가 supported 또는 contradicted인 경우, Reviewer 검토를 통과하고 출처 인용문 검증까지 완료되어야 해당 상태를 유지한다.

그렇지 않은 경우 최종 평가 상태를 unknown으로 변경한다.

후보별 추천 상태:

- `eligible`
- `unresolved`
- `excluded`

파이프라인 실행 상태:

- `success`
- `partial`
- `error`

현재 의사결정 모듈은 필수 평가 기준을 입력받을 수 있도록 구현되어 있다.

그러나 Main Orchestrator에서는 아직 빈 필수 평가 기준 집합을 전달한다.

따라서 Reviewer 관련 차단 사유가 없다면 평가 기준이 unknown인 후보도 eligible로 처리될 수 있다.

현재 eligible 상태를 모든 근거가 확인된 확정적인 추천으로 해석해서는 안 된다.

또한 Reviewer가 fail 또는 uncertain을 반환하더라도 자동으로 추가 검색을 수행하지는 않는다.

## 12. Personalized Ranking

Phase 4에서는 독립적인 개인화 점수 계산 모듈을 구현하였다.

주요 함수:

- `calculate_weights()`
- `calculate_candidate_score()`

사용자가 선호하는 평가 기준에는 3의 기본 가중치를 부여하고, 나머지 기준에는 1의 기본 가중치를 부여한다.

이후 전체 가중치의 합이 1이 되도록 정규화한다.

최종 평가 상태인 effective_status가 supported인 기준만 후보 점수 계산에 반영한다.

Unknown 또는 contradicted 상태는 점수를 증가시키지 않는다.

현재 구현은 사용자 선호도에 따라 평가 기준별 중요도를 조정하는 점수 계산 방식을 보여준다.

사용자 의도와 선호 기준의 자동 연결, 후보 정렬 및 Main Orchestrator 통합은 향후 개발 과제로 남아 있다.

## 13. 테스트 및 검증

고정된 테스트 데이터, Mock Agent Runner 및 모의 도구 호출을 활용한 오프라인 테스트를 수행하였다.

### 테스트 환경

| 구성 요소 | 버전 |
|---|---|
| Python | 3.14.6 |
| Google ADK | 2.8.0 |
| Google GenAI | 2.22.0 |
| Tavily Python | 0.8.1 |
| Python dotenv | 1.2.3 |

위 버전은 2026년 12월 검증에 사용된 실행 환경이며, 최초 개발 당시의 환경과 동일하다고 확인된 것은 아니다.

### 오프라인 테스트 결과

| 평가 항목 | 초기 결과 | 최신 결과 |
|---|---:|---:|
| 성공한 테스트 파일 | 15 | 21 |
| 실패한 테스트 파일 | 6 | 0 |
| 오프라인 테스트 파일 통과율 | 71.4% | 100% |
| 미실행 실제 API 테스트 | 5 | 5 |

초기에 실패한 6개의 테스트는 Phase 3에서 Intent Agent를 추가한 이후 기존 Mock Runner가 새로운 실행 구조를 반영하지 못하여 발생하였다.

핵심 Agent 구현 및 Main Orchestrator의 실행 로직은 변경하지 않고, 해당 테스트 파일의 호환성을 수정하였다.

최신 결과는 초기 테스트에서 통과한 15개 파일과 수정 후 재실행하여 통과한 6개 파일의 결과를 합산한 것이다.

수정 이후 전체 테스트를 일괄 재실행하는 추가 회귀 테스트는 수행하지 않았다.

이번 결과는 선택된 오프라인 테스트의 성공적인 실행을 의미하며, 실제 추천 정확도를 의미하지 않는다.

상세한 테스트 결과는 [TEST_RESULTS.ko.md](TEST_RESULTS.ko.md)를 참고할 수 있다.

## 14. 기존 실험 및 테스트 데이터

개발 과정에서 사용한 대표적인 평가 및 검토 데이터를 프로젝트에 보존하였다.

| 파일 | 목적 |
|---|---|
| `test_evaluation_input.json` | 가상의 후보 및 출처 근거 |
| `test_evaluation_output.json` | 저장된 평가 결과 |
| `test_reviewer_challenge_input.json` | 의도적으로 불일치하는 평가 주장과 근거 |
| `test_reviewer_challenge_expected.json` | 예상 Reviewer 판단 |
| `test_reviewer_output.json` | 저장된 Reviewer 출력 |

Reviewer Challenge는 온라인 전통차 판매 정보만 존재하는 상황에서 해당 장소가 휴식에 적합하다는 평가를 탐지할 수 있는지 확인하기 위한 테스트이다.

저장된 Reviewer 결과에서는 근거가 부적절한 rest 기준이 fail로 처리되었으며, 적절하게 불확실성을 유지한 나머지 평가 기준은 pass로 처리되었다.

이 데이터는 의도된 근거 검토 동작을 보여주는 테스트 사례이다.

실제 찻집 추천 성능이나 반복적인 LLM 실행의 신뢰성을 검증한 벤치마크 데이터는 아니다.

## 15. 프로젝트 구조

```text
04-multi-agent/
├── README.md
├── README.ko.md
├── TEST_RESULTS.md
├── TEST_RESULTS.ko.md
├── requirements.txt
└── tea_search_Multi_agenticAI/
    ├── main_orchestrator.py
    ├── intent_agent.py
    ├── intent_analysis.py
    ├── search_agent.py
    ├── search_validation.py
    ├── evaluation_agent.py
    ├── reviewer_agent.py
    ├── reviewer_validation.py
    ├── validation.py
    ├── orchestrator_budget.py
    ├── orchestrator_retry.py
    ├── orchestrator_tool_budget.py
    ├── orchestrator_validation.py
    ├── orchestrator_source.py
    ├── orchestrator_decision.py
    ├── personalized_ranking.py
    ├── tools.py
    ├── reviewer.py
    ├── extract_evaluation_rules.py
    ├── principles/
    │   ├── search.txt
    │   ├── evaluation.txt
    │   ├── evaluation_criteria.txt
    │   ├── reviewer.txt
    │   ├── orchestrator.txt
    │   └── orchestrator_contract.txt
    ├── test_*.py
    └── test_*.json
```

프로젝트에는 기존 개발 과정에서 사용한 Legacy 구성 요소 및 개발 보조 도구도 함께 보존하였다.

`reviewer.py`는 tools 모듈에서 import하는 기존 Reviewer 구현이며, 현재 Main Pipeline에서 실행하는 Reviewer Agent와는 구분된다.

`extract_evaluation_rules.py`는 과거 개발 과정에서 사용한 보조 도구이며, 현재 추천 파이프라인의 실행 구성 요소는 아니다.

Orchestrator Principle 및 Contract 파일은 아키텍처 설계를 기록한 문서이며, 현재 Main Orchestrator가 실행 시 직접 읽어 사용하는 파일은 아니다.

## 16. 설치 및 실행 방법

### 의존성 설치

`04-multi-agent` 폴더에서 다음 명령어를 실행한다.

```bash
python -m pip install -r requirements.txt
```

### 환경 변수 설정

실제 API를 사용하는 실행에는 Gemini 및 Tavily API 인증 정보가 필요하다.

환경 변수 설정 예시:

```dotenv
GOOGLE_API_KEY=your_google_api_key
TAVILY_API_KEY=your_tavily_api_key
```

실제 API Key는 GitHub 저장소에 업로드하지 않는다.

실제 Agent 실행 전에는 해당 환경 변수가 실행 프로세스에서 사용 가능한 상태여야 한다.

### 주요 오프라인 테스트 실행

```bash
cd tea_search_Multi_agenticAI

python test_orchestrator_budget.py
python test_orchestrator_tool_budget.py
python test_orchestrator_retry.py
python test_main_orchestrator.py
python test_orchestrator_intent.py
python test_personalized_ranking.py
```

위 테스트는 실제 외부 API를 호출하지 않도록 구성되어 있다.

일부 기존 테스트는 실제 외부 API를 호출하므로 전체 테스트 파일을 자동 탐색하여 일괄 실행하는 방식은 주의해야 한다.

### 메인 파이프라인 실행 진입점

```python
from main_orchestrator import run_pipeline
```

`run_pipeline()`은 자연어 사용자 요청을 입력받는 비동기 함수이다.

현재 저장소에는 전체 Multi-Agent Pipeline을 실행하기 위한 별도의 CLI가 구현되어 있지 않다.

실제 Agent 실행에는 추가적인 환경 설정이 필요하며 API 비용이 발생할 수 있다.

## 17. 아키텍처의 장단점

| 구성 요소 | 기대 효과 | Trade-off |
|---|---|---|
| 전문화된 Agent | 역할 및 책임의 명확한 분리 | Agent 간 상호작용 증가 |
| 명시적인 Contract | 구조화된 중간 결과 관리 | Contract 유지보수 필요 |
| 결정론적 Orchestration | 실행 제어 가능성 향상 | Orchestration 복잡성 증가 |
| Reviewer 검토 단계 | 추가적인 근거 검토 | LLM 호출 증가 |
| 실행 예산 | 도구 및 Agent 실행 횟수 제한 | 근거 수집이 불완전할 가능성 |
| Fail-fast 검증 | 감지된 잘못된 결과의 전파 방지 | 조기 종료 가능성 |
| 개인화 점수 계산 | 사용자 선호도에 따른 평가 | 추가적인 통합 작업 필요 |

Multi-Agent Architecture는 실행 제어와 오류 원인 추적을 개선하기 위한 여러 메커니즘을 제공한다.

그러나 V4가 이전 Tea-Express 아키텍처보다 정확도, 실행 시간, 신뢰성 또는 비용 측면에서 우수하다는 사실을 통제된 실험으로 입증하지는 않았다.

## 18. 현재 한계

- 초기 PoC의 지리적 검증 범위가 제한적이다.
- 실제 End-to-End 추천 품질에 대한 체계적인 검증을 수행하지 않았다.
- 2026년 12월 검증에서 실제 API 테스트 5개를 실행하지 않았다.
- 실제 ADK 실행 환경에서의 Budget Context 전달은 아직 검증되지 않았다.
- 구조적 검증만으로 의미적 정확성을 보장할 수 없다.
- 정확한 인용문 일치만으로 출처의 신뢰도 및 현재 서비스 제공 여부를 판단할 수 없다.
- 평가 근거와 Search Agent의 원본 근거 기록 사이의 연결 검증이 완전하지 않다.
- 사용자 필수 조건이 최종 추천 의사결정에 완전히 통합되지 않았다.
- 개인화 점수 계산이 Main Pipeline에 연결되지 않았다.
- Reviewer 검토 실패 이후 자동으로 추가 검색을 수행하지 않는다.
- 일부 Agent Contract와 기존 구현 사이에 추가적인 정합성 개선이 필요하다.
- 수집된 출처 저장소가 파이프라인 실행별로 명시적으로 격리되거나 초기화되지 않는다.
- 아키텍처 간 통제된 성능 비교 실험을 수행하지 않았다.

## 19. 향후 개선 방향

- 개인화 점수 계산을 최종 후보 Ranking에 통합
- 구조화된 사용자 의도를 필수 평가 기준 및 선호 기준과 연결
- Agent 간 근거 추적 및 출처 연결 검증 강화
- 출처 최신성 및 현재 서비스 제공 여부 검증 개선
- 실행 예산을 고려한 목적 지향적 추가 검색
- 파이프라인 오류 처리 및 출처 상태 격리 개선
- 지리적 검색 범위 확장
- 재현 가능한 실제 API 기반 평가 시나리오 구축
- 토큰 사용량, 실행 시간, API 비용 및 반복 실행 일관성 측정
- 동일한 실험 조건에서 Hybrid, Workflow, Single-Agent 및 Multi-Agent Architecture 비교

## 20. 기술 스택

| 구분 | 사용 기술 |
|---|---|
| 프로그래밍 언어 | Python |
| Agent Framework | Google Agent Development Kit (ADK) |
| LLM 연동 | Gemini API |
| 외부 검색 | Tavily API |
| Orchestration | Python, asyncio |
| 실행 Context 관리 | ContextVar |
| 데이터 전달 | JSON |
| 환경 설정 | python-dotenv |
| 테스트 | Python assertion, Mock Runner, unittest.mock |
| 버전 관리 | Git, GitHub |

## 21. 프로젝트의 의의

V4는 Tea-Express 프로젝트에서 신뢰성을 고려한 Multi-Agent 시스템 설계 방식을 탐구한 아키텍처이다.

전문화된 LLM Agent와 명시적인 실행 제어, 구조적 검증, 출처 인용문 검증 및 결정론적 추천 의사결정을 결합한 것이 이번 버전의 주요 특징이다.

성공적으로 구현된 기능뿐만 아니라 개발 과정에서 발견된 문제와 현재 한계도 함께 기록하여 반복적인 아키텍처 탐구 과정을 보존하였다.

V4는 프로덕션 수준의 추천 시스템이나 모든 이전 버전보다 우수함이 입증된 시스템이 아닌, 신뢰성 중심의 실험적 Multi-Agent Architecture로 이해해야 한다.

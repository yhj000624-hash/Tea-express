# # Tea-Express — 신뢰성 중심 AI 추천 시스템 아키텍처 탐구 🍵

[English](./README.md) | **한국어**

## 1. 프로젝트 개요

Tea-Express는 사용자의 취향과 선호 조건을 기반으로 한국의 찻집, 차 관련 활동 및 문화 체험을 추천하는 실험적 AI 추천 시스템이다.

본 프로젝트에서는 근거 기반 추천, 실행 제어, 불확실성 처리 및 시스템 신뢰성을 중심으로 LLM 기반 추천 시스템을 구축하기 위한 네 가지 아키텍처를 탐구하였다.

단순히 추천 결과를 생성하는 것에 그치지 않고, 아키텍처 설계 방식에 따라 정보가 어떻게 검색되고, 평가되고, 검증되어 최종 추천 판단으로 이어지는지 살펴보고자 하였다.

## 2. 개발 배경

LLM 기반 추천 시스템은 충분한 근거가 존재하지 않는 상황에서도 자연스럽고 설득력 있는 추천 결과를 생성할 수 있다.

Tea-Express를 개발하는 과정에서 다음과 같은 문제를 관찰하였다.

- 수집된 근거가 충분하지 않은 추천 결과
- 중간 평가와 최종 추천 결과 사이의 불일치
- 인용문과 원본 출처 사이의 관계를 검증하는 과정의 어려움
- 반복적인 도구 호출 및 불필요한 API 비용 발생 가능성
- Agent 실행 및 종료 조건에 대한 제한적인 제어
- 확인된 정보와 불확실한 정보의 구분 문제

이러한 문제를 바탕으로 다양한 시스템 아키텍처와 신뢰성 중심의 실행 제어 방식을 탐구하였다.

## 3. 프로젝트 목표

- 근거 기반 AI 추천 시스템 개발
- 다양한 LLM 애플리케이션 아키텍처 탐구
- 추천 적합성과 근거 품질의 분리
- 근거가 부족한 경우 불확실성 유지
- 결정론적 검증 및 실행 제어 도입
- 중간 판단 과정의 추적 가능성 향상
- 향후 통제된 아키텍처 비교 실험을 위한 기반 구축

## 4. 프로젝트 범위

초기 PoC(Proof of Concept)는 서울 인사동 지역의 찻집 및 차 관련 체험을 중심으로 진행하였다.

사용자 선호 유형은 크게 네 가지로 구분하였다.

| 선호 유형 | 평가 기준 |
|---|---|
| 문화 탐방 | 차와 산책, 차와 전시 및 공예 |
| 휴식 및 교류 | 휴식, 대화 및 동행 |
| 한국 차 문화 | 한국 차 학습, 한국 차 체험 |
| 차 전문성 | 차 전문 지식 및 안내, 안내가 제공되는 시음 |

현재 지리적 검증 범위는 제한적이며, 본 프로젝트는 상용 여행 및 문화 추천 서비스가 아닌 실험적 AI 추천 시스템이다.

## 5. 아키텍처 탐구

Tea-Express는 개발 과정에서 구현한 네 가지 아키텍처를 각각 독립적인 버전으로 보존한다.

| 버전 | 아키텍처 | 주요 탐구 방향 | 상세 문서 |
|---|---|---|---|
| V1 | Hybrid Architecture | Workflow와 Agentic 실행 방식의 결합 | [V1 README](01-hybrid-architecture/README.ko.md) |
| V2 | Workflow-Based Architecture | 명시적인 실행 단계 및 결정론적 제어 | [V2 README](02-workflow-based/README.ko.md) |
| V3 | Single-Agent Architecture | 단일 Agent 중심의 추론 및 도구 사용 | [V3 README](03-single-agent/README.ko.md) |
| V4 | Multi-Agent Architecture | 역할 분리, 명시적인 Contract 및 신뢰성 중심 Orchestration | [V4 README](04-multi-agent/README.ko.md) |

버전 번호는 개발 순서와 아키텍처 탐구 과정을 나타내며, 검증된 성능 순위를 의미하지 않는다.

## 6. 전체 아키텍처 개요

```mermaid
flowchart TD
    T[Tea-Express 아키텍처 탐구]

    T --> V1[V1 Hybrid Architecture]
    T --> V2[V2 Workflow-Based Architecture]
    T --> V3[V3 Single-Agent Architecture]
    T --> V4[V4 Multi-Agent Architecture]

    V1 --> A[Workflow와 Agentic 실행 결합]
    V2 --> B[명시적인 실행 단계]
    V3 --> C[단일 Agent 중심 추론]
    V4 --> D[전문화된 Agent와 Python Orchestration]

    A --> G[근거 기반 추천]
    B --> G
    C --> G
    D --> G
```

네 가지 버전은 동일한 추천 도메인을 공유하지만 실행 방식, 추론 구조 및 검증 방식에서 서로 다른 설계 접근법을 탐구한다.

## 7. 버전별 상세 설명

### V1 — Hybrid Architecture

V1은 사전에 정의된 Workflow 구성 요소와 Agentic 실행 방식을 결합하는 아키텍처이다.

구조화된 실행 방식과 유연한 LLM 추론을 하나의 추천 시스템에서 어떻게 함께 활용할 수 있는지 탐구하였다.

주요 개발 방향:

- 초기 추천 파이프라인 구축
- 외부 검색과 LLM 추론의 결합
- Workflow 기반 실행과 Agentic 실행의 결합
- 실행 제어 과정에서 발생하는 문제 탐색

[V1 상세 문서](01-hybrid-architecture/README.ko.md)

### V2 — Workflow-Based Architecture

V2는 명시적인 실행 단계와 결정론적인 Workflow 제어를 중심으로 설계한 아키텍처이다.

총 26개의 순차적 Node와 7개의 LLM 기반 실행 단계로 구성되며, 외부 도구 실행은 Python에서 제어한다.

주요 구현 기능:

- 명시적인 Workflow 실행 구조
- 8개의 사전 정의된 평가 기준
- Evidence ID 및 Source ID 관리
- 평가 상태와 근거 강도의 분리
- 근거 최신성 관리
- 출처 및 인용문 검증
- 초기 후보 평가 및 선택
- 제한된 추가 검색
- 재평가 및 재순위화
- API 사용량 추적
- 중간 결과의 추적 가능성 확보

추가 검색은 후보별 최대 3회로 제한한다.

기록된 검증 과정에서 9개의 회귀 테스트 모듈이 통과하였다.

[V2 상세 문서](02-workflow-based/README.ko.md)

### V3 — Single-Agent Architecture

V3는 하나의 LLM Agent가 추천 과정의 여러 역할을 담당하는 아키텍처이다.

사전에 정의된 Workflow에 전적으로 의존하지 않고, Agent 중심의 유연한 추론과 도구 사용 방식을 탐구하였다.

주요 개발 방향:

- 단일 Agent 중심 추론
- Agent 기반 정보 검색
- 근거 기반 평가
- 도구 사용 판단
- 추천 결과 생성

개발 과정에서는 근거 기반 평가, 반복적인 도구 호출 및 중간 판단과 최종 결과 사이의 일관성 문제도 관찰하였다.

기존 Single-Agent 구현은 독립적인 아키텍처 버전으로 보존하였다.

[V3 상세 문서](03-single-agent/README.ko.md)

### V4 — Multi-Agent Architecture

V4는 추천 과정의 주요 역할을 전문화된 LLM Agent로 분리하고, Python 기반 Main Orchestrator를 통해 실행을 제어하는 아키텍처이다.

네 개의 전문화된 Agent로 구성된다.

- Intent Agent
- Search Agent
- Evaluation Agent
- Reviewer Agent

Main Orchestrator는 실행 순서, 중간 결과 검증, 실행 예산, 재시도 조건, 출처 인용문 검증 및 결정론적 추천 판단을 담당한다.

주요 구현 기능:

- 명시적인 Agent별 역할 및 Contract
- 구조화된 자연어 사용자 의도 분석
- 순차적 Multi-Agent Orchestration
- 검색 및 페이지 조회 예산
- Agent 실행 시도 횟수 제한
- 재시도 및 Fail-fast 처리
- Agent 간 구조적 일관성 검증
- 출처 및 인용문 검증
- Reviewer 판단 기반 의사결정 제어
- 독립적인 개인화 점수 계산

Personalized Scoring은 부분적으로 구현되었으며, 현재 Main Recommendation Pipeline에는 통합되지 않았다.

[V4 상세 문서](04-multi-agent/README.ko.md)

## 8. 아키텍처별 설계 특성 및 Trade-off

다음 비교는 실험적으로 측정된 성능이 아닌 각 아키텍처의 설계 특성을 나타낸다.

| 비교 항목 | V1 Hybrid | V2 Workflow | V3 Single-Agent | V4 Multi-Agent |
|---|---|---|---|---|
| 실행 방식 | 혼합형 | 사전 정의된 Workflow | Agent 중심 | Python 기반 Agent 제어 |
| 역할 분배 | 혼합형 | Workflow 단계별 분리 | 단일 Agent 집중 | 전문 Agent별 분리 |
| 제어 방식 | Workflow 및 Agent 로직 | 명시적인 실행 단계 | Agent 추론 및 도구 사용 | 결정론적 Orchestration |
| 주요 설계 방향 | 유연성과 구조의 결합 | 예측 가능한 실행 | 유연한 추론 | 역할 분리 및 신뢰성 제어 |
| 잠재적 Trade-off | 혼합 실행 제어의 복잡성 | Workflow의 경직성 | 실행 과정의 변동성 | 조정 및 Contract 관리 복잡성 |

각 아키텍처는 서로 다른 설계 선택을 나타낸다.

아키텍처의 복잡성이 증가한다고 해서 추천 품질, 비용 효율성 또는 신뢰성이 반드시 개선되는 것은 아니다.

이러한 차이를 실증적으로 확인하기 위해서는 통제된 비교 실험이 필요하다.

## 9. 신뢰성 중심 시스템 설계

Tea-Express의 핵심 탐구 주제 중 하나는 AI 추천 시스템의 신뢰성이다.

프로젝트에서는 다음과 같은 상호보완적인 신뢰성 확보 방식을 고려하였다.

### 근거 기반 평가

추천 판단은 LLM이 생성한 추론에만 의존하지 않고 식별 가능한 근거와 연결되어야 한다.

### 불확실성 처리

충분한 근거가 존재하지 않는 경우 이를 자동으로 긍정 또는 부정적인 적합성 판단으로 변환하지 않고 불확실성을 유지해야 한다.

### 구조적 검증

중간 출력은 사전에 정의된 데이터 구조 및 허용된 값에 부합하는지 확인해야 한다.

### 출처 검증

인용문이 수집된 출처 내용에 실제로 존재하는지 확인하는 검증 방식을 활용한다.

다만 인용문 일치만으로 출처의 신뢰도나 의미적 정확성까지 보장할 수는 없다.

### 실행 제어

명시적인 실행 예산, 재시도 정책 및 종료 조건을 통해 통제되지 않는 실행을 제한할 수 있다.

### 평가, 검토 및 최종 판단의 분리

평가, Reviewer 검토 및 최종 의사결정 로직을 분리하면 일관성이 부족하거나 근거가 불충분한 판단을 추가적으로 탐지할 수 있다.

이러한 메커니즘은 네 가지 아키텍처에서 서로 다른 범위와 방식으로 구현되었다.

## 10. 테스트 및 검증

프로젝트에는 확인 가능한 범위에서 테스트 파일, 기존 실험 Fixture 및 검증 결과를 보존하였다.

### V2 — Workflow-Based Architecture

- 9개의 회귀 테스트 모듈 통과
- Workflow 실행, 근거 처리, 제한된 추가 검색 및 관련 실행 제어 검증

### V4 — Multi-Agent Architecture

| 평가 항목 | 초기 결과 | 최신 결과 |
|---|---:|---:|
| 오프라인 테스트 성공 파일 | 15 | 21 |
| 오프라인 테스트 실패 파일 | 6 | 0 |
| 오프라인 테스트 파일 통과율 | 71.4% | 100% |
| 미실행 실제 API 테스트 | 5 | 5 |

V4에서 초기에 실패한 6개의 테스트는 기존 Mock Runner가 새롭게 추가된 Intent Agent를 반영하지 못하여 발생하였다.

핵심 Agent 구현 및 Main Orchestrator의 실행 로직은 변경하지 않고 해당 테스트 파일의 호환성을 수정하였다.

최신 결과는 초기 테스트에서 통과한 15개 파일과 수정 후 재실행하여 통과한 6개 파일의 결과를 합산한 것이다.

수정 이후 전체 테스트를 일괄 재실행하는 추가 회귀 테스트는 수행하지 않았다.

V2와 V4는 테스트 구성 및 검증 목적이 서로 다르므로 테스트 결과를 아키텍처 간 직접적인 성능 비교 지표로 사용하지 않는다.

상세 결과: [V4 테스트 결과](04-multi-agent/TEST_RESULTS.ko.md)

## 10.1 V1–V4 Benchmark 결과

Easy, Medium, Hard 난이도가 섞인 동일 의미의 query 5개를 사용하여 네 가지 아키텍처를 비교했습니다. 실패한 실행도 결과에 포함하고 smoke test는 제외했으며, 최종 생성된 추천 61개는 시스템 내부 평가가 아닌 공통 external requirements를 기준으로 채점했습니다.

| Version | Non-error execution | 평균 응답시간 | 평균 관측 토큰 | Supported Pass | Supported Pass가 1개 이상인 Case |
|---|---:|---:|---:|---:|---:|
| V1 Hybrid | 5/5 (100%) | 49.963초 | 36,333 | 20/41 (48.8%) | 5/5 |
| V2 Workflow | 2/5 (40%) | 202.334초 | 89,233 | 1/7 (14.3%) | 1/5 |
| V3 Single-Agent | 5/5 (100%) | 231.267초 | 554,793* | 7/11 (63.6%) | 4/5 |
| V4 Multi-Agent | 2/5 (40%) | 88.030초** | 83,899 | 2/2 (100%) | 2/5 |

\* V3의 토큰 수는 관측 가능한 Main Agent 사용량입니다. 측정되지 않은 Reviewer 토큰은 추정하지 않았습니다.
\** V4의 전체 실행 평균에는 조기 실패가 포함되어 있습니다. 오류 없이 반환된 두 실행도 모두 최종 pipeline status가 `partial`이었습니다.

주요 결과:

- **V1**은 가장 빠르고 실행 안정성이 높은 high-recall baseline이었지만, 근거가 부족하거나 조건과 충돌하는 추천 비율이 더 높았습니다.
- **V2**는 현재 설정에서 실행 안정성과 외부 근거로 확인된 추천 산출량이 가장 낮았습니다.
- **V3**는 높은 토큰 비용이 필요했지만 실행 안정성, 외부 조건 충족률, query coverage 간 가장 좋은 균형을 보였습니다.
- **V4**는 실제 추천을 생성한 경우 높은 정밀도를 보였지만, 검색 예산 및 validation 실패로 end-to-end coverage가 제한되었습니다.

현재 결과를 기준으로 **근거 중심 최종 추천에는 V3**, **빠른 후보 탐색에는 V1**이 가장 적합합니다. V4는 guardrail을 약화하지 않고 budget robustness를 개선한 후 정밀도 중심 구조로 다시 평가할 가치가 있습니다.

- [전체 Benchmark 보고서](benchmark/V1_V4_BENCHMARK_REPORT.md)
- [실행별 측정 결과](benchmark/benchmark_run_log.csv)
- [External scoring 요약](benchmark/external_scoring/final/external_scoring_by_version.csv)

> Supported Pass 비율은 실제로 생성된 추천만을 분모로 계산했습니다. 따라서 execution success 및 case coverage와 함께 해석해야 합니다. 또한 각 version–case 조합은 한 번씩만 실행했으므로 반복 실행에 따른 분산은 측정하지 않았습니다.

## 11. 저장소 구조

```text
Tea-Express/
├── README.md
├── README.ko.md
├── .gitignore
├── .env.example
│
├── 01-hybrid-architecture/
│   ├── README.md
│   ├── README.ko.md
│   └── ...
│
├── 02-workflow-based/
│   ├── README.md
│   ├── README.ko.md
│   └── ...
│
├── 03-single-agent/
│   ├── README.md
│   ├── README.ko.md
│   └── ...
│
└── 04-multi-agent/
    ├── README.md
    ├── README.ko.md
    ├── TEST_RESULTS.md
    ├── TEST_RESULTS.ko.md
    ├── requirements.txt
    └── tea_search_Multi_agenticAI/
```

각 버전의 아키텍처 특성과 기존 구현을 보존하기 위해 독립적인 폴더로 관리한다.

세부 파일 구조, 의존성 및 실행 방법은 각 버전의 README를 참고한다.

## 12. 기술 스택

| 구분 | 사용 기술 |
|---|---|
| 프로그래밍 언어 | Python |
| Agent Framework | Google Agent Development Kit (ADK) |
| LLM 연동 | Gemini API |
| 외부 정보 검색 | Tavily API |
| 데이터 전달 | JSON |
| 환경 설정 | python-dotenv |
| 테스트 | Python assertion, Mock Runner, unittest.mock |
| 개발 환경 | Visual Studio Code |
| 버전 관리 | Git, GitHub |

세부 기술 및 구현 방식은 아키텍처 버전에 따라 달라질 수 있다.

## 13. 실행 방법

저장소를 Clone하거나 다운로드한 후 확인하고자 하는 아키텍처 버전의 폴더로 이동한다.

의존성 설치, 환경 설정 및 실행 방법은 해당 버전의 README를 참고한다.

실제 API 기반 실행에는 Gemini 및 Tavily API 인증 정보가 필요할 수 있다.

실제 API Key는 GitHub 저장소에 업로드하지 않는다.

일부 기존 테스트는 실제 외부 API를 호출하므로, 의도하지 않은 API 사용 및 비용 발생을 방지하기 위해 실행 전 개별 테스트 파일을 확인해야 한다.

## 14. 현재 한계

- 초기 지리적 검증 범위가 인사동으로 제한되어 있다.
- 실제 추천 품질에 대한 체계적인 벤치마크를 수행하지 않았다.
- 구조적 검증만으로 의미적 정확성을 보장할 수 없다.
- 출처 인용문 검증만으로 출처 신뢰도 및 현재 서비스 제공 여부를 보장할 수 없다.
- 아키텍처별 기존 테스트 범위가 서로 다르다.
- V4의 개인화 점수 계산이 최종 추천 파이프라인에 통합되지 않았다.
- 실제 API 비용, 실행 시간 및 반복 실행 일관성에 대한 통제된 비교 실험을 수행하지 않았다.
- 특정 아키텍처가 다른 모든 아키텍처보다 우수하다는 사실을 입증하지 않았다.

## 15. 향후 연구 방향

Tea-Express는 LLM 기반 시스템의 신뢰성에 대한 추가 연구를 위한 기반으로 활용할 수 있다.

향후 탐구할 수 있는 연구 방향은 다음과 같다.

- 네 가지 아키텍처에 대한 통제된 비교 실험
- 반복 실행 결과의 일관성 분석
- 근거 기반 평가 및 Hallucination 분석
- Agent 실패 탐지 및 유형 분류
- Abstention 및 종료 정책
- 도구 사용의 신뢰성 분석
- API 비용 및 실행 시간 분석
- 개인화 추천 성능 평가
- 실행 예산을 고려한 목적 지향적 추가 검색
- 지리적 검색 범위 확장

향후 비교 실험에서는 동일한 시나리오, 평가 기준, 실행 예산 및 측정 방법을 적용할 필요가 있다.

## 16. 프로젝트의 의의

Tea-Express는 Hybrid 및 Workflow 기반 방식부터 Single-Agent와 Multi-Agent 방식에 이르기까지 AI 추천 시스템의 다양한 아키텍처를 탐구한 프로젝트이다.

LLM 추론, 외부 정보 검색, 구조화된 평가 및 결정론적 실행 제어를 결합하는 과정에서 발생하는 실제 개발 문제를 살펴보았다.

본 프로젝트의 주요 의의는 특정 아키텍처의 절대적인 우수성을 주장하는 것이 아니라, 서로 다른 구현 방식과 기술적 의사결정, 개발 과정에서 발견된 문제 및 검증 메커니즘을 보존하는 데 있다.

이를 통해 실험적 AI 시스템 개발 포트폴리오를 구축하고 향후 Agent Reliability 연구를 위한 기반을 마련하고자 한다.

## Author

**Hyeonjeong Yoon (윤현정)**

Advanced Analytics — Big Data 석사 과정

SGH Warsaw School of Economics

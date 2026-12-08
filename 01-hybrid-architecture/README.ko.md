
# Tea-Express V1: 하이브리드 아키텍처

[English](README.md) | [메인 저장소](../README.ko.md)

## 1. 프로젝트 개요

Tea-Express는 사용자의 관심사와 선호하는 차 경험을 기반으로 적합한 차 중심 공간을 탐색할 수 있도록 돕는 AI 기반 프로젝트이다.

V1은 LLM 기반 검색 에이전트와 결정론적 Python 워크플로를 결합하여 후보 수집, 근거 관리, 중복 제거 및 순위 결정을 수행하는 초기 프로토타입이다.

초기 구현에서는 서울 인사동을 대상으로 실험하였다.

## 2. 문제 정의 (Problem Statement)

일반적인 검색 엔진과 지도 서비스에서는 차 중심 경험에 관한 세부적인 정보를 충분히 제공하지 못하는 경우가 있다.

관련 정보가 블로그, 소셜 미디어, 리뷰 플랫폼 및 다양한 웹사이트에 분산되어 있어 사용자의 구체적인 관심사에 적합한 장소를 탐색하고 비교하기 어렵다.

V1의 주요 목표는 다음과 같다.

- 다양한 웹 출처에서 차 중심 공간 후보 수집
- 경험 유형에 따른 후보 분류
- 판단 근거 및 출처 URL 보존
- 중복 후보 및 불필요한 추가 검색 감소
- 후속 평가를 위한 구조화된 결과 생성

## 3. 시스템 아키텍처 (System Architecture)

V1은 에이전트 기반 정보 수집과 규칙 기반 후처리를 결합한 구조이다.

```mermaid
flowchart TD
    A[검색 조건] --> B[Google ADK 검색 에이전트]
    B --> C[Gemini LLM]
    C --> D[Tavily Search API]
    D --> E[후보 및 근거 수집]
    E --> F{추가 조사 필요 여부}
    F -->|필요| G[횟수 제한이 적용된 추가 조사 도구]
    G --> E
    F -->|불필요| H[구조화된 JSON 출력]
    H --> I[Python 후처리]
    I --> J[후보 중복 제거]
    J --> K[규칙 기반 순위 결정]
    K --> L[최종 수집 후보]
```

기존에 수집된 후보 데이터를 처리하고 추가 검토 대상을 선정하는 별도의 오프라인 워크플로도 구현하였다.

## 4. 주요 기능 (Key Features)

### 4.1 경험 유형 기반 검색

검색 과정은 네 가지 경험 유형으로 구성된다.

| Segment | 경험 유형 |
|---------|----------|
| S2 | 차와 산책, 전시, 공예를 결합한 경험 |
| S3 | 휴식, 대화 및 동행 중심 경험 |
| S4 | 한국 차 문화 및 다도 체험 |
| S5 | 차 종류, 우리는 방법 및 전문적인 시음 경험 |

### 4.2 근거 기반 후보 수집

각 후보는 다음과 같은 구조화된 정보를 포함한다.

- 장소 이름 및 주소
- 발견 Segment 및 검색어
- 판단 근거
- 출처 URL
- 수집 상태

확인되지 않은 정보는 임의로 추정하지 않고 미확인 상태로 유지하도록 설계하였다.

### 4.3 추가 조사 횟수 제한

장소 식별자별로 추가 검색과 웹페이지 본문 추출을 합하여 최대 3회의 추가 조사를 허용한다.

이를 통해 불필요한 반복 조사와 외부 API 사용량을 제한하고자 하였다.

### 4.4 후보 중복 제거

정규화된 장소 이름과 주소를 기준으로 중복 후보를 식별한다.

동일한 후보가 발견되면 검색 경로와 판단 근거를 병합하여 정보를 보존한다.

### 4.5 규칙 기반 순위 결정

충족된 평가 조건의 개수를 기준으로 후보의 순위를 결정한다.

순위 계산 자체는 추가적인 LLM 호출 없이 결정론적으로 수행된다. 다만 순위 계산에 사용되는 평가 결과는 LLM이 생성한다.

### 4.6 실험 결과 기록

다음과 같은 중간 및 최종 실행 결과를 기록한다.

- 에이전트 원본 응답
- 초기 검색 결과
- 추가 조사 결과
- 중복 제거 전후의 후보 데이터
- 순위 정보

이를 통해 실행 과정의 디버깅과 사후 분석이 가능하도록 구성하였다.

## 5. 설계 결정 (Design Decisions)

LLM 기반 정보 수집의 유연성과 일반적인 Python 처리 방식의 예측 가능성을 결합하기 위해 하이브리드 아키텍처를 선택하였다.

LLM 기반 구성 요소의 역할:

- 검색어 해석
- 정보 추출
- 장소 후보 식별
- 근거 평가

결정론적 Python 구성 요소의 역할:

- 추가 조사 횟수 관리
- 후보 중복 제거
- 검토 후보 선정
- 순위 결정
- JSON 출력 관리

일반적인 프로그래밍으로 처리할 수 있는 작업은 LLM에 의존하지 않도록 역할을 분리하였다.

## 6. 프로젝트 구조 (Project Structure)

```text
01-hybrid-architecture/
├── README.md
├── README.ko.md
├── requirements.txt
└── tea_search_agent/
    ├── __init__.py
    ├── agent.py
    ├── run_collection.py
    ├── ranking.py
    ├── process_candidates.py
    ├── review_candidates.py
    ├── test_budget.py
    ├── test_deduplicate.py
    ├── test_read_page.py
    └── agent_candidates_input.json
```

| 파일 | 역할 |
|------|------|
| agent.py | 에이전트 설정, 검색 도구 및 추가 조사 횟수 관리 |
| run_collection.py | 에이전트 실행 및 실험 결과 기록 |
| ranking.py | 중복 제거, 후보 선정, 순위 결정 및 JSON 관리 |
| process_candidates.py | 기존 후보 데이터의 오프라인 후처리 |
| review_candidates.py | 사전에 정의된 검토 결과 적용 |
| test_budget.py | 추가 조사 횟수 제한 단위 테스트 |
| test_deduplicate.py | 후보 중복 제거 단위 테스트 |
| test_read_page.py | 웹페이지 본문 추출 수동 통합 테스트 |
| agent_candidates_input.json | 오프라인 후처리용 예시 입력 데이터 |

## 7. 설치 및 실행 방법 (Installation and Usage)

### 실행 환경

다음 환경에서 단위 테스트를 재검증하였다.

- Python 3.14.6
- Google ADK 2.8.0
- Google GenAI 2.22.0
- Tavily Python 0.8.1
- Python Dotenv 1.2.3

### 가상환경 생성

저장소의 루트 디렉터리에서 실행한다.

```bash
cd 01-hybrid-architecture
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

### 라이브러리 설치

```bash
python -m pip install -r requirements.txt
```

### API Key 설정

`tea_search_agent` 폴더 내부에 `.env` 파일을 생성한다.

```env
GOOGLE_API_KEY=your_google_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here
```

저장소 루트의 `.env.example` 파일을 참고할 수 있다.

실제 API Key는 GitHub에 업로드하지 않는다.

### 후보 수집 실행

```bash
python -m tea_search_agent.run_collection
```

외부 API를 사용하므로 실행 비용이 발생할 수 있다.

### 기존 후보 데이터 후처리

```bash
python -m tea_search_agent.process_candidates
```

포함된 예시 입력 데이터를 사용하며 추가적인 외부 API 호출 없이 실행할 수 있다.

## 8. 테스트 (Testing)

현재 로컬 환경에서 다음 검증을 통과하였다.

| 테스트 | 결과 |
|--------|------|
| 패키지 의존성 충돌 검사 | 통과 |
| 장소별 추가 조사 횟수 제한 | 통과 |
| 후보 중복 제거 및 데이터 보존 | 통과 |

테스트 실행 명령어:

```bash
python -m pip check
python -m tea_search_agent.test_budget
python -m tea_search_agent.test_deduplicate
```

웹페이지 본문 추출 기능의 수동 통합 테스트도 구현하였다.

```bash
python -m tea_search_agent.test_read_page
```

해당 테스트는 실제 Tavily API를 사용한다.

현재 환경에서 전체 API 실행에 대한 재검증은 아직 수행하지 않았다.

## 9. 기술적 한계 (Limitations)

V1 구현에서 다음과 같은 한계를 확인하였다.

- LLM이 생성한 근거 평가 결과와 원본 출처의 일치 여부를 독립적으로 검증하지 않는다.
- 검색 실행 제약 조건의 일부가 프롬프트에 의존한다.
- 추가 조사 횟수 관리에 사용되는 장소 식별자의 정규화가 충분하지 않다.
- 주소가 없는 후보의 중복 제거 신뢰성이 낮다.
- 순위 결정 시 충족된 조건의 개수만 고려하며, 모순되거나 확인되지 않은 근거에 대한 별도의 감점이 없다.
- 추가 조사에서 추출한 웹페이지 본문이 구조화된 근거 데이터에 완전히 통합되지 않는다.
- 추가 조사 전후의 평가 결과가 독립적으로 기록되지 않는다.
- 일부 검토 결과가 하드코딩되어 있다.
- 초기 구현의 지리적 범위가 인사동으로 제한되어 있다.

따라서 V1은 상용 서비스 수준의 추천 시스템보다는 탐색적 초기 프로토타입에 해당한다.

## 10. 향후 개선 방향 (Future Improvements)

- 검색 실행 과정에 대한 명시적인 제어
- 근거 검증 및 추적 가능성 개선
- 일관된 장소 식별 방식 적용
- 순위 결정 기준 개선
- 중간 상태 관리의 신뢰성 향상
- API 사용량, 실행 신뢰성 및 출력 품질에 대한 체계적인 평가

이러한 관찰 결과를 바탕으로 Tea-Express의 이후 버전에서 다양한 아키텍처를 탐색하고자 한다.

## 11. 기술 스택 (Technology Stack)

- Python
- Google Agent Development Kit (ADK)
- Gemini API
- Tavily Search 및 Extract API
- JSON
- Git 및 GitHub

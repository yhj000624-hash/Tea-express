# V4 — 테스트 결과

#### [English Version](TEST_RESULTS.md)|Korean

## 1. 테스트 환경

- 테스트 수행일: 2026년 12월 9일
- 운영체제: Windows
- Python: 3.14.6
- Google ADK: 2.8.0
- Google GenAI: 2.22.0
- Tavily Python: 0.8.1
- Python dotenv: 1.2.3
- 실행 환경: Python 가상환경 (.venv)

## 2. 테스트 방법

V4 아키텍처의 검증을 위해 고정된 테스트 데이터(Fixture), Mock Agent Runner 및 모의 도구 호출을 활용한 오프라인 테스트를 수행하였다.

주요 검증 목적은 다음과 같다.

- 실행 예산 및 도구 호출 예산 관리
- 재시도 및 종료 조건
- Agent 실행 순서
- 입력 및 출력 데이터 검증
- Agent 간 데이터 일관성
- 출처 및 인용문 검증
- 근거 기반 추천 의사결정
- 사용자 의도 분석 및 파이프라인 통합
- 개인화 점수 계산

외부 API 호출 및 비용 발생을 방지하기 위해 실제 API를 사용하는 테스트는 이번 검증에서 제외하였다.

## 3. 초기 테스트 결과

| 테스트 유형 | 성공 | 실패 | 미실행 |
|---|---:|---:|---:|
| 독립 모듈 테스트 | 5 | 0 | 0 |
| 검증 및 의사결정 테스트 | 5 | 0 | 0 |
| Orchestrator 통합 테스트 | 5 | 6 | 0 |
| 실제 API 테스트 | 0 | 0 | 5 |
| 합계 | 15 | 6 | 5 |

초기 오프라인 테스트 파일 통과율: **71.4% (15/21)**

## 4. 테스트 실패 원인 분석

초기 테스트 실행 과정에서 다음 6개의 통합 테스트 파일이 실패하였다.

- `test_orchestrator_search_failfast.py`
- `test_orchestrator_page_budget_integration.py`
- `test_orchestrator_tool_budget_integration.py`
- `test_orchestrator_retry_integration.py`
- `test_orchestrator_reviewer_failfast.py`
- `test_orchestrator_budget_cleanup.py`

### 근본 원인

Phase 3에서 Intent Agent를 추가하면서 파이프라인의 실행 구조가 변경되었으나, 기존 일부 테스트의 Mock Agent Runner에는 해당 변경 사항이 반영되지 않았다.

기존 파이프라인:

Search → Evaluation → Reviewer

Intent Agent 추가 이후의 파이프라인:

Intent → Search → Evaluation → Reviewer

기존 Mock Runner는 Search Agent부터 실행되는 구조를 전제로 작성되었기 때문에, 새롭게 추가된 Intent 단계에서 AssertionError가 발생하였다.

이에 따라 해당 테스트들은 본래 검증하고자 했던 단계까지 도달하지 못하였다.

대표 오류 메시지:

```text
AssertionError: Unexpected stage: intent
```

## 5. 수정 및 개선 사항

현재 아키텍처와의 호환성을 확보하기 위해 문제가 발생한 6개의 테스트 파일을 수정하였다.

주요 수정 사항은 다음과 같다.

- Intent Agent에 대한 유효한 Mock 응답 추가
- 필요한 경우 예상 Agent 실행 순서 수정
- 기존 예산, 재시도, 검증 및 종료 조건에 대한 assertion 유지

핵심 Agent 구현 및 Main Orchestrator의 실행 로직은 변경하지 않았다.

수정 이전의 테스트 파일은 GitHub Commit History에 보존하였다.

## 6. 최종 테스트 결과

| 테스트 파일 | 초기 결과 | 최신 결과 |
|---|---|---|
| test_orchestrator_budget.py | PASS | PASS |
| test_orchestrator_tool_budget.py | PASS | PASS |
| test_orchestrator_retry.py | PASS | PASS |
| test_intent_analysis.py | PASS | PASS |
| test_personalized_ranking.py | PASS | PASS |
| test_reviewer_validation.py | PASS | PASS |
| test_orchestrator_validation.py | PASS | PASS |
| test_orchestrator_decision.py | PASS | PASS |
| test_orchestrator_source.py | PASS | PASS |
| test_orchestrator_source_decision.py | PASS | PASS |
| test_main_orchestrator.py | PASS | PASS |
| test_orchestrator_budget_integration.py | PASS | PASS |
| test_orchestrator_retry_exhaustion.py | PASS | PASS |
| test_orchestrator_failfast.py | PASS | PASS |
| test_orchestrator_intent.py | PASS | PASS |
| test_orchestrator_search_failfast.py | FAIL | PASS |
| test_orchestrator_page_budget_integration.py | FAIL | PASS |
| test_orchestrator_tool_budget_integration.py | FAIL | PASS |
| test_orchestrator_retry_integration.py | FAIL | PASS |
| test_orchestrator_reviewer_failfast.py | FAIL | PASS |
| test_orchestrator_budget_cleanup.py | FAIL | PASS |

### 수정 전후 비교

| 평가 항목 | 수정 전 | 수정 후 |
|---|---:|---:|
| 오프라인 테스트 성공 파일 수 | 15 | 21 |
| 오프라인 테스트 실패 파일 수 | 6 | 0 |
| 오프라인 테스트 파일 통과율 | 71.4% | 100% |
| 미실행 실제 API 테스트 | 5 | 5 |
| 핵심 구현 변경 | 0 | 0 |

최종 결과는 초기 테스트에서 통과한 15개 파일과 수정 후 재실행하여 통과한 6개 파일의 결과를 합산한 것이다.

수정 이후 전체 테스트를 일괄 재실행하는 추가 회귀 테스트는 수행하지 않았다.

## 7. 실제 API 테스트 — 미실행

다음 테스트는 오프라인 검증 대상에서 제외하였다.

- `test_adk_budget_context.py`
- `test_intent_agent.py`
- `test_search_agent.py`
- `test_evaluation_agent.py`
- `test_reviewer_agent.py`

해당 테스트들은 실제 LLM 또는 외부 검색 API를 호출하는 방식으로 구성되어 있다.

## 8. 검증된 기능

이번 오프라인 테스트를 통해 설정된 테스트 조건 내에서 다음 기능의 동작을 확인하였다.

- 검색 및 페이지 조회 횟수 제한
- Agent 실행 시도 횟수 제한
- 재시도 및 재시도 예산 소진 처리
- Budget Context 복원
- 순차적 Multi-Agent Orchestration
- 사용자 의도 데이터 검증 및 파이프라인 통합
- Agent별 중간 출력의 구조적 검증
- Agent 간 후보 식별 정보의 일관성 검증
- 수집된 출처 내용과 인용문의 일치 여부 검증
- Reviewer 판단을 반영한 추천 의사결정 제어
- 유효하지 않은 중간 결과에 대한 Fail-fast 처리
- 독립적인 개인화 가중치 및 점수 계산

## 9. 테스트의 한계

이번 오프라인 테스트만으로는 다음 항목을 검증할 수 없다.

- 실제 사용자 대상 추천 정확도
- 실제 LLM의 신뢰성 및 의미적 평가 정확도
- 외부 검색 결과의 품질
- 실제 ADK 실행 환경에서의 도구 호출 예산 Context 전달
- 프로덕션 수준의 시스템 안정성
- 실제 API 비용 절감 효과
- 다른 Tea-Express 아키텍처 대비 성능 우위

또한 Personalized Ranking은 독립적인 모듈로 구현되어 있으며, Main Orchestrator의 최종 추천 파이프라인에는 아직 통합되지 않았다.

사용자의 필수 선호 조건을 최종 추천 의사결정에 반영하는 기능 역시 완전히 통합되지 않은 상태이다.

따라서 오프라인 테스트 파일 통과율 100%는 설정된 테스트들의 성공적인 실행을 의미하며, 전체 추천 시스템의 정확도나 신뢰성이 완전히 검증되었음을 의미하지 않는다.

## 10. 개발 과정에서 얻은 교훈

초기 테스트 실패를 통해 새로운 아키텍처 구성 요소를 도입할 때 기존 회귀 테스트를 함께 관리하는 것이 중요하다는 점을 확인하였다.

Intent Agent의 추가는 단순히 새로운 Agent 하나를 도입하는 것에 그치지 않고, 전체 파이프라인의 실행 계약(Execution Contract)을 변경하였다.

이에 따라 기존 Mock Runner와 예상 실행 순서 역시 새로운 구조에 맞게 수정할 필요가 있었다.

이러한 개발 경험을 통해 Multi-Agent 시스템에서 다음 요소들의 중요성을 확인하였다.

- 명시적인 Agent별 Contract 정의
- 아키텍처 변경에 따른 테스트 코드 유지보수
- 핵심 실행 로직과 테스트 코드의 분리
- 재현 가능한 오프라인 검증
- 테스트 실패 원인 및 수정 과정의 체계적인 기록

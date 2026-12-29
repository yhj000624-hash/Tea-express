# Tea-Express V5 아키텍처 설계

**상태:** 설계 초안 — 구현 및 성능 검증 전  
**버전:** V5 (LangGraph 기반 Adaptive Multi-Agent Architecture with a ReAct Main Orchestrator)

## 1. 프로젝트 개요 (Project Overview)

Tea-Express는 한국인과 외국인 사용자의 지역, 활동, 분위기, 선호 조건에 적합한 찻집과 차 관련 경험을 추천하는 서비스이다. V5는 서울 지역을 대상으로 기존에 구축한 SQLite 찻집 데이터베이스를 활용한다. 기존 버전은 V1 Hybrid, V2 Workflow-based, V3 Single-Agent, V4 Multi-Agent로 발전해 왔다. V5의 목표는 모든 질의에 동일한 Agent를 호출하는 대신, 질의의 특성에 적합한 실행 경로를 선택하는 것이다.

## 2. V4의 한계 및 전환 배경 (Motivation and Limitations)

V4는 Google ADK, Gemini, Tavily, Python을 사용한다. 실제 `main_orchestrator.py`의 실행 순서는 Intent → Search → Evaluation → 평가 결과 검증 → 출처 검증 → Reviewer → 파이프라인 검증 → 추천 자격 판정 → 개인화 랭킹이다. Search Agent는 `search_places`, `read_page`를 사용하고 Intent, Evaluation, Reviewer Agent는 Tool을 사용하지 않는다. 기존 Principle, Contract, 출처 검증, 재시도, 예산 관리, 추천 자격 및 랭킹 규칙은 유지할 가치가 있다.

고정된 실행 순서는 단순 사실 질의에도 불필요한 Agent를 호출할 수 있고, 복잡한 실패에 대한 복구 경로를 추가하기 어렵다. 중간 결과가 주로 함수 내부 변수에 있고 `collected_sources`와 벤치마크 사용량은 전역 변수여서 동시 실행 시 상태 분리가 어려울 수 있다. 필수 조건을 검사할 수 있는 판정 함수가 있지만 현재 호출에서는 `required_criteria=set()`을 전달한다. V4는 토큰 사용량을 기록하지만 전체 토큰 상한을 강제하지 않는다. 현재 Execution Budget의 기본값은 검색 6회, 페이지 조회 6회, 단계별 시도 2회이며, 재시도는 Timeout과 Connection 오류를 대상으로 한다. 출처 검증은 이미 수집한 원문에 인용문이 존재하는지 검사하므로 검색 요약에만 인용문이 있는 것은 원문 검증과 구분된다.

## 3. V5 설계 목표 (Design Objectives)

- **Adaptive Orchestration:** 질의와 현재 상태에 따라 필요한 Agent 및 Tool을 선택한다.
- **Controlled Agent Autonomy:** ReAct Orchestrator가 다음 Action을 제안하고 결정론적 정책이 실행 경로, 검증, 예산과 종료를 통제한다.
- **Database-assisted Retrieval:** 적절한 경우 SQLite를 활용하고 누락·오래된 정보·충돌에 대해서만 필요한 웹 근거를 추가 확보한다.
- **Reliability Preservation:** 기존 평가 기준, 독립 검토, 근거 검증, 추천 자격 및 랭킹 규칙을 유지하며 필수 조건과 선호 조건을 구분한다.
- **Continuous Data Enrichment:** 저장이 허용된 검증된 사실 정보를 안전하게 DB에 축적하고 추천 평가 결과와 분리한다.
- **Measurability:** 성능 향상을 전제하지 않고 신뢰성, 비용, 응답 시간을 비교한다.

## 4. 전체 아키텍처 (Overall Architecture)

```mermaid
flowchart TD
    START([사용자 요청]) --> I[의도 분석 및 검증]
    I --> O[ReAct Main Orchestrator]
    O <--> ST[(실행별 Shared State)]
    O --> P{Action 정책 및 라우팅}
    P -->|탐색| R[DB Tools 또는 Search Agent]
    P -->|평가| E[Evaluation Agent]
    P -->|근거 검증| V[Evidence Verification]
    P -->|검토| W[Reviewer Agent]
    P -->|의도 수정| I
    R --> X[결과 검증 및 State 업데이트]
    E --> X
    V --> X
    W --> X
    X --> O
    R -->|신규 사실 근거| Q[보강 후보 등록]
    Q --> H{검증 및 승인 완료?}
    H -->|Yes| DB[(Tea House SQLite DB)]
    H -->|No| M[승인 대기 또는 수동 검토]
    DB --> R
    P -->|최종화| F[결정론적 자격 판정 및 답변 또는 랭킹]
    P -->|중단 또는 보류| Y[부분 답변 또는 Abstention]
    F --> Z([최종 응답])
    Y --> Z
```

LangGraph는 전체 Graph, State, Conditional Edge와 제한된 반복을 관리한다. LangChain은 모델·Tool 인터페이스 및 Agent 반복 실행 구성을 제공하며 Gemini 연동은 구현 단계에서 확인한다. 기존 ADK Agent를 우선 Graph Node로 감싸 재사용한 뒤 필요성을 확인해 전환할 수 있다. Termination Decision을 별도 Node로 두지 않고 Orchestrator와 정책 라우터에 통합한다. 잘못된 Action이 복구 가능하면 오류를 기록하고 예산 내에서 재계획하되, 그렇지 않으면 안전하게 종료한다.

단순 사실 질의는 관련 사실과 근거의 충분성·최신성을 결정론적으로 검증한 경우에만 정성적 Evaluation 및 LLM Reviewer를 생략할 수 있다. 복합 추천은 필요한 독립 검토를 유지한다. 자체 DB에 존재한다는 사실이 정보의 완전성이나 정확성을 보장하는 것은 아니다.

## 5. 구성 요소별 역할 (Component Responsibilities)

| 구성 요소 | 역할 | V5 처리 방향 |
|---|---|---|
| Main Orchestrator | 현재 State 기반 다음 Action 선택 | 고정 실행을 제한된 ReAct Supervisor로 전환 |
| Intent Analysis | 지역, 선호, 필수 조건, 질의 유형 파악 | 기존 Contract 확장 |
| Search Agent | 필요한 후보 탐색 및 웹 원문 수집 | 역할과 Tool 재사용, 실행 제한 |
| Evaluation Agent | 근거를 활용한 기존 8개 기준 평가 | 유지 |
| Reviewer Agent | 근거와 평가 판단의 독립 검토 | 정책상 필요한 경우 유지 |
| Evidence Verification | 출처·매장 동일성·최신성·근거 검증 | 웹 검증을 DB 근거까지 확장 |
| Validators | 입력, State 전이, 출력, 최종 답변 검증 | 필수 Python 검증 유지 및 확장 |
| Decision & Ranking | 추천 자격, 기준별 가중치 또는 사실 기반 정렬 | 유지하되 질의 유형별 적용 |
| DB Tool Layer | 제한된 조회 및 통제된 업데이트 | 신규 |
| Harness | 예산, 재시도, Timeout, 오류 처리, 로깅 | 유지 및 확장 |

각 Agent는 역할·제약·근거 사용 정책을 정하는 Principle과 입력·출력·오류·불변조건을 정하는 Contract를 유지한다. Orchestrator는 등록된 Action만 사용한다. Agent는 호출 가능한 Tool 또는 Graph Node로 연결할 수 있지만 필수 검증을 선택 사항으로 만들지는 않는다.

## 6. State 구조 설계 (State Design)

아래는 논리적 Schema 초안이며 Python 구현은 아직 하지 않았다. 각 Node는 필요한 State만 받아 사용하고, 전체 데이터는 실행별 `run_id`로 분리한다. 긴 원문은 외부 저장소나 실행별 자료에 두고 Evidence ID로 참조한다. 모델의 내부 추론 전문 대신 선택 사유 요약, Action 및 관찰 가능한 결과만 기록한다.

| State 그룹 | 주요 필드 | 생성 시점 및 관리 주체 |
|---|---|---|
| Input | `run_id`, `user_request` | 시작 시 필수, 변경하지 않음 |
| Intent | `search_intent`, `task_type`, `hard_constraints`, `preferred_criteria` | 의도 분석 이후 필수, Intent Node |
| Retrieval | `candidates`, `evidence_refs`, `db_coverage`, `missing_requirements` | 필요한 경우, 탐색·검증 Node |
| Assessment | `evaluations`, `review_results`, `verification_results` | 필요한 경우, 담당 Node |
| Control | `next_action`, `completed_steps`, `action_history`, `progress_signature`, `stop_reason` | 실행 중 필수, 라우터 |
| Budget | `step_count`, `retry_counts`, `tool_calls`, `token_usage`, `deadline` | 필수, 예산 관리자 |
| Errors | `errors`, `failure_reason` | 오류 발생 시 누적, 검증기·라우터 |
| Enrichment | `pending_update_refs` | 선택 사항, 보강 서비스 |
| Output | `status`, `recommendations`, `limitations`, `benchmark_metrics` | 종료 시 필수, Finalizer |

DB 매장은 고유 `tea_house_id`로 관리하고, 웹에서 찾은 신규 후보는 동일 매장 확인 이전까지 임시 ID를 사용한다. 근거는 후보, 필드 또는 평가 기준, 출처, 수집 시점, 검증 상태와 연결한다. DB·웹 결과를 중복 저장하지 않고 하나의 후보 및 근거 집합을 관리한다. 의도, 매장 동일성, 근거가 변경되면 관련 평가·검토 결과를 무효화하고 다시 확인한다. 카운터는 일관되게 증가시키며 현재 판단은 갱신하고 이력은 재시도에서 중복되지 않도록 누적한다. 순차적 MVP에서는 병렬 State 쓰기를 추가하지 않는다. 중단 후 재개 또는 대화 연속성이 필요하면 Checkpointer와 Thread ID를 검토한다. 찻집 SQLite DB는 Graph Checkpoint 저장소와 별개이다.

## 7. Node 및 Edge 설계 (Node and Edge Design)

| Node | 입력 → 출력 | 라우팅 및 필수 검증 |
|---|---|---|
| `analyze_intent` | 요청 → 구조화된 의도 | Schema 검증, 모호한 요구 확인 또는 수정 |
| `orchestrator` | State 요약 → 다음 Action 및 인자 | 허용 Action, 선행조건, 예산 검사 |
| `retrieve_db` | 의도 또는 매장 ID → 사실·근거 | 읽기 전용 조회, 결과 검증 |
| `search_web` | 검색이 필요한 조건 → 후보·근거 | 허용 Tool, 예산, 매장·출처 검증 |
| `evaluate` | 후보·근거·의도 → 평가 결과 | 입력 확인, 출력 검증 |
| `verify_evidence` | 근거·주장 → 검증 상태 | 결정론적 검사, unknown/mismatch 기록 |
| `review` | 검증된 평가 → 검토 결과 | 평가·근거 선행 확인, Reviewer 적합성 검증 |
| `finalize` | 검증된 State → 최종 결과 | 자격 판정, 최종 주장 검증, 질의별 정렬 |

성공한 결과나 복구 가능한 실패는 State에 반영한 뒤 Orchestrator로 돌아간다. Fixed Edge를 통해 필요한 입력·출력 검증을 강제하고 Conditional Edge는 허용된 다음 Node를 선택한다. 일시적 오류는 예산 내 같은 작업 재시도를 허용할 수 있지만, 의미상 실패는 원인에 맞는 복구 작업으로 라우팅한다. 검증되지 않은 출력은 사용자에게 전달하지 않는다.

```mermaid
flowchart TD
    I[검증된 의도] --> O[Orchestrator Action 선택]
    O --> G{정책상 허용되는 Action?}
    G -->|Tool 또는 Agent| A[예산 내 실행]
    A --> V[관찰 결과 검증 및 State 갱신]
    V --> O
    G -->|복구 가능한 거절| C[사유 기록 및 재계획]
    C --> O
    G -->|최종화 가능| F[검증된 후보 답변 또는 랭킹]
    G -->|예산 초과 또는 복구 불가| P[부분 답변, Abstention 또는 오류]
```

질의별 예시 경로(미실험):

- **단순 사실 질의:** “인사동에서 가장 싼 찻집을 알려줘.” → Intent → DB 가격 조회 → 검증된 사실 기반 정렬. 동일한 가격 기준과 통화를 비교해야 하고 DB 커버리지가 부족하다면 인사동 전체 최저가가 아닌 **검증된 후보 중 최저가**라고 답한다. 누락 가격이 있다면 필요한 정보만 추가 검색한다.
- **복합 추천:** “친구와 조용히 대화하면서 한국 차 문화를 경험할 수 있는 찻집” → DB/웹 탐색 → 평가 → 근거 검증 → Reviewer → 추천 자격 및 랭킹.
- **Reviewer 실패:** 의도 오류, 근거 부족, 출처 불일치, 평가 오류를 구분하여 의도 재분석·추가 검색·재평가를 선택하고 영향을 받은 중간 결과를 무효화한다. 전체 파이프라인을 무조건 반복하지 않는다.

## 8. ReAct Agent 설계 (ReAct Agent Design)

ReAct를 모든 Agent에 적용하지 않고 **Main Orchestrator**의 판단 흐름에 우선 적용한다. 각 Iteration에서 현재 State의 요약을 관찰하고, 등록된 Action과 인자 및 짧은 선택 사유를 제안한다. 정책이 Action을 검사하고 Node 또는 Tool을 실행한 뒤 관찰 결과를 State에 기록한다. 갱신된 결과를 바탕으로 다음 선택을 한다. Intent, Evaluation, Reviewer는 전문적인 단일 목적 역할을 유지한다.

| Action | 허용 조건 |
|---|---|
| `ANALYZE_INTENT` | 의도가 없거나 유효하지 않거나 해석 오류가 확인됨 |
| `QUERY_DB` | 후보, 사실 정보 또는 출처 조회가 필요함 |
| `SEARCH_WEB` | DB 커버리지·근거 부족, 정보가 오래되거나 상충함 |
| `EVALUATE` | 정성적 또는 복수 기준 평가가 필요함 |
| `VERIFY_EVIDENCE` | 검증되지 않은 주장 또는 근거가 있음 |
| `REVIEW` | 검증된 정성 평가에 독립적 검토가 필요함 |
| `FINALIZE` | 질의별 필수 검증 통과, 미해결 필수 조건 없음 |
| `ABSTAIN` | 충분한 근거를 확보할 수 없음, 가능하면 검증된 부분 답변 |

명확한 실행 규칙이 있으면 매 단계마다 LLM을 호출하지 않고 Python 라우터가 결정할 수 있다. 동일 Action 및 인자 반복과 State의 변화 여부를 추적해 진전이 없는 반복을 차단한다. 모델은 실행 예산을 스스로 늘리거나 필수 검증을 생략할 수 없다.

## 9. Database 및 Tool 연동 (Database and Tool Integration)

기존 DB 파이프라인은 공공데이터, 공개 API와 AI-assisted Enrichment를 사용한다. Google/Kakao API 수집을 테스트했지만 저장·통합 정책을 고려해 영구 통합 DB에서는 제외했다. `data_pipeline/schema/schema.sql`에서 확인한 현재 주요 테이블은 `tea_houses`(매장 기본 정보), `place_sources`(출처별 정보), `tea_house_details`(메뉴, 가격 범위 등), `collection_logs`(수집 기록), `detail_evidence`(필드별 근거)이다. 평가 결과는 사실 정보와 분리하며 영구 저장은 향후 확장 사항이다.

| Tool | 입력 | 출력 | 예외 처리 |
|---|---|---|---|
| `search_tea_houses` | 지역, 선택 카테고리, 제한된 결과 수 | 매장 ID, 이름, 주소, 영업 상태 | 결과 없음, 잘못된 지역·필터, DB 오류 |
| `get_tea_house_details` | `tea_house_id`, 허용된 필드 | 사실 정보 및 결측 상태 | 존재하지 않는 ID, 정보 누락 |
| `get_tea_house_evidence` | `tea_house_id`, 필드 | 필드별 근거, 출처 및 시점 | 근거 없음, 미검증, 오래된 정보 |
| `search_places` | 검증된 검색어 | 웹 검색 결과 및 출처 정보 | 요청 제한, Timeout, 결과 없음 |
| `read_page` | 검증된 출처 URL | 원문 또는 원문 참조 | 페이지 접근 실패, Timeout |
| `submit_data_enrichment` | 후보 ID 정보, 필드·값, 근거, 출처 및 날짜 | 승인 대기 후보 ID | 동일 매장 불명확, 근거 부족, 저장 정책 위반 |
| `apply_verified_update` | 승인된 제안 ID | 갱신 완료 또는 거절 | 충돌, 승인 이후 변경, Transaction 실패 |

Tool 공통 응답 Contract는 `status`(`success`, `partial`, `empty`, `error`), `data`, `missing_fields`, `limitations`, `errors`로 구성한다. Parameterized SQL, 조회 전용 연결, 허용된 컬럼·필터, 결과 수 제한, 인자 검증을 사용한다. 정확한 함수 시그니처, SQL 매핑, 출처 시점과 필드별 유효기간은 구현 단계에서 확정한다.

Reviewer와 Evaluation은 호출 가능한 Agent Interface로 제공할 수 있다. 반면 `validate_state`, `validate_output`, 근거·추천 자격·쓰기 검증은 필요한 경로에서 강제 실행한다. 모델이나 임의 SQL Tool에 데이터 수정 권한을 주지 않는다. `apply_verified_update`는 제한된 내부 서비스로만 제공하며 Supervisor가 무제한 호출하는 Action이 아니다.

### 데이터 보완 및 Feedback 정책

| 상황 | 다음 작업 | DB 반영 |
|---|---|---|
| 충분한 최신 정보 존재 | 검증 후 답변 | 변경 없음 |
| 일부 필드 누락 | 해당 정보만 웹 검색 | 검증 후 누락 정보 보완 |
| 정보가 오래됨 | 최신 근거 확인 | 검증 후 갱신 |
| DB에 후보 없음 | 웹 기반 후보 탐색 | 동일 매장 및 중복 검사 후 신규 등록 |
| 정보 상충 | 출처·매장·시점 비교 | 충돌 해결 후 갱신 또는 수동 검토 |
| 충분한 근거 확보 실패 | 부분 답변 또는 Abstention | 근거 없는 업데이트 금지 |

```mermaid
flowchart TD
    DB[(Tea House DB)] --> R[사실 정보 조회]
    R --> G{근거 충분?}
    G -->|Yes| A[검증된 추천 경로]
    G -->|No| W[필요한 웹 정보 추가 탐색]
    W --> S[사실 정보 및 근거 보강 후보 등록]
    S --> V[동일 매장, Schema, 출처, 최신성, 저장 권한 검증]
    V --> H{충돌 없이 승인 완료?}
    H -->|Yes| T[Transaction 기반 갱신 및 근거 기록]
    T --> DB
    H -->|No| Q[승인 대기 또는 수동 검토]
```

출처 이력과 수집 정보를 유지하고, 출처별 저장 허용 조건을 준수하며, 중복 갱신을 막는 Transaction으로 처리한다. 이미 확인한 값을 무조건 unknown으로 덮어쓰거나 근거 없는 정보 및 주관적 평가를 매장 사실 정보로 저장하지 않는다. MVP는 보강 후보 등록과 승인된 업데이트(초기에는 수동 승인 권장)부터 도입한다. DB 쓰기 실패 또는 승인 대기가 검증된 사용자 답변을 차단하지 않도록 한다. 저장 조건상 가능한 경우 현재 요청의 검증 근거만 활용하고 영구 저장하지 않을 수 있다. 변경 없는 정보를 계속 조회하지 않도록 피드백 루프를 제한한다.

## 10. 재시도 및 종료 정책 (Retry and Termination Policies)

| 제한 항목 | V4 기준 | V5 초기 제안값 |
|---|---|---|
| 웹 검색 | 6회 | 6회 |
| 페이지 조회 | 6회 | 6회 |
| 재시도 가능 작업의 최대 시도 | 단계별 2회 | 각 작업 인스턴스 총 2회 |
| DB Tool 호출 | 없음 | 10회(동일 실행에서 쓰기 호출을 시도한 경우 포함) |
| Orchestrator 판단 횟수 | 없음 | 15회 |
| 동일 Action·인자 실행 | 명시적 제한 없음 | 최대 총 2회 및 진전 없음 검사 |
| 전체 시간 | 명시적 전체 상한 미확인 | 180초 |
| 토큰 | 사용량 기록 | 기초 실험 후 상한 설정, 미확정 |

제안값은 초기 실험용이며 최적 설정으로 확정한 것이 아니다. 호출 실행 전에 시도를 차감하고 재시도와 하위 Agent/Tool Loop가 같은 실행 예산을 공유하게 한다. Graph 전체 Step 상한을 독립적인 안전장치로 설정하며 Recursion Limit를 Orchestrator 판단 횟수와 동일하게 설정하지 않고 Node 전이 수를 고려한다. 개별 호출 Timeout과 전체 Deadline을 함께 사용한다. Timeout, 일시적 연결 오류, 재시도 가능한 요청 제한은 제한적으로 Backoff 후 재시도한다. 잘못된 출력 형식은 예산 내에서 한 번 수정할 수 있다. 의미상 실패는 원인별 복구 경로로 처리하고 영구적 입력 오류나 DB 충돌은 무조건 재시도하지 않는다.

종료는 라우터에 통합한다. `success`: 필요한 근거 및 검증을 확보함. `partial`: 검증된 일부 결과와 한계 제공. `abstained`: 충분한 근거가 없어 추천을 보류함. `error`: 안전한 결과를 만들 수 없는 복구 불가능한 시스템 오류. 전체 시간 또는 예산 소진, 진전 없는 반복, 복구 불가능한 오류에서는 안전하게 종료한다. 예산 부족을 이유로 검증 기준을 완화하지 않는다.

## 11. 예외 처리 및 Guardrails (Exception Handling and Guardrails)

| 실패 유형 | 대응 방식 |
|---|---|
| 잘못된 의도·Action | 실행 거절, 사유 기록, 필요 시 확인 또는 재계획 |
| 네트워크·API Timeout | 제한적 재시도 후 복구 또는 종료 |
| 잘못된 Agent 출력 | Schema 검증, 제한적 수정 또는 실패 처리 |
| 사실 누락·근거 부족 | 필요한 부분만 검색, 부족하면 unknown |
| 출처 불일치·동일 매장 오류 | 해당 근거 거절, 매장 확인 또는 근거 재수집 |
| Reviewer Reject | 의도·근거·평가 오류를 구분하여 복구 |
| DB 충돌·저장 불허 출처 | 쓰기 금지, 검토 대기 또는 거절 |
| 예산·반복 제한 초과 | 검증된 부분 답변 또는 Abstention |

필수 통제는 Action 허용 목록 및 선행조건, Tool 입출력 검증, 실행별 상태 분리, 출처와 필드별 근거, 필수 조건 충족, 필요한 정성 평가에 대한 Reviewer 일관성, 최종 주장 검증, 제한된 DB 쓰기, 카운터 및 추적 로그이다. 외부 웹 콘텐츠는 지시가 아니라 검증할 데이터로 취급한다. 로그에는 비밀키나 민감한 원문을 노출하지 않는다. 실행별 지표를 관리하며 성공뿐 아니라 실패한 호출도 기록한다.

## 12. V4와 V5 비교 (V4 vs V5 Comparison)

| 관점 | V4 | V5 설계안 |
|---|---|---|
| Architecture | 고정형 Multi-Agent Workflow | Adaptive Multi-Agent Graph |
| State / Execution Flow | Python 내부·전역 변수, 순차 실행 | 실행별 Shared State, Conditional Edge |
| Agent Autonomy | Agent별 Tool Calling | 제한된 Supervisor 동적 라우팅 |
| Database | 웹 검색 중심 | DB + 필요한 웹 검색 + 통제된 데이터 보강 |
| Tool Calling | ADK 검색·페이지 조회 Tool | 등록된 Agent/Tool Action 및 권한 관리 |
| Reliability | 검증, Reviewer, 예산 | 기존 통제 유지, Action/State 검증 및 원인별 복구 추가 |
| Observability | 실행 지표 | 실행 경로, 판단, 상태 변경, 실패 추적 추가 |
| Maintainability | 직접 Python Workflow 관리 | Graph 기반 모듈화, 추가 인터페이스 관리 필요 |
| Latency / API Cost | 대부분의 단계 호출 | 단순 질의에서 절감 가능, 판단 호출로 시간·비용 증가 가능 |
| Complexity | 상대적으로 낮은 라우팅 복잡성 | 라우팅·검증 복잡성 증가 |

## 13. 기대 효과 및 Trade-offs (Expected Benefits and Trade-offs)

- H1: 동적 라우팅은 단순 질의의 불필요한 Agent 호출을 줄일 수 있으나 잘못된 경로 선택은 품질 저하를 유발할 수 있다.
- H2: DB는 정보가 충분할 때 외부 호출을 줄일 수 있지만 불완전하거나 오래된 데이터는 잘못된 답변의 원인이 될 수 있다.
- H3: 실패 원인별 복구는 검증된 결과 확보 가능성을 높일 수 있지만 실행 반복 비용도 증가할 수 있다.
- H4: 승인된 데이터 보강은 이후 DB 커버리지를 높일 수 있지만 검증되지 않은 업데이트는 DB 품질을 저하시킬 수 있다.
- H5: 명시적 State는 추적과 테스트를 개선할 수 있지만 Schema 관리 및 유지보수 비용이 증가할 수 있다.

모두 검증 대상 가설이며, V5의 성능 향상을 확인한 결과가 아니다.

## 14. 평가 계획 (Evaluation Plan)

기존 B1~B5 질의와 평가 기준을 재사용하고 단순 사실·가격, 복합 선호, DB 누락·오래된 정보, Reviewer Reject, 근거 충돌, 예산 소진을 검증하는 시나리오를 추가한다. 동일한 모델·설정·질의·DB Snapshot·가능한 한 동일한 예산을 사용해 반복 실험하고 실행 시점, 실패 및 변동성을 기록한다. 실제 API 호출 이전에 Mock Tool로 분기·실패 경로를 테스트한다.

평가 지표는 평균/중앙 응답 시간, 실제 모델 호출 횟수와 사용량 이벤트 수(구분 기록), 토큰, 추정 API 비용, DB/웹/페이지 호출 수, 조건 충족률, 근거 없는 통과 건수, 검증된 정보 커버리지, Abstention 비율, 반복 일관성, 부적절한 라우팅 및 불필요한 호출 수, 복구 성공률, 검증된/잘못된 DB 업데이트 수 등이다. 시스템 실행 성공과 추천 정확도를 구분한다.

| 실험 구성 | 동적 라우팅 | DB 연결 |
|---|---|---|
| V4 Baseline | 미적용 | 미적용 |
| V5 Fixed Routing | 미적용 | 미적용 |
| V5 Dynamic Routing | 적용 | 미적용 |
| V5 Dynamic Routing + DB | 적용 | 적용 |

이 구성 요소별 비교(Ablation Study)는 Framework 전환, 라우팅, DB 효과를 분리하는 데 도움이 된다. 실험별 DB Snapshot을 고정하고 Enrichment 효과는 별도 관리된 Snapshot으로 평가한다. 예산·모델·기준 차이와 교란요인을 기록하고 통제되지 않은 차이에 대한 인과적인 결론을 피한다.

## 15. 구현 로드맵 (Implementation Roadmap)

1. **LangGraph 전환:** Shared State 및 Contract를 정의하고 V4 기능을 순차 Graph Node로 연결한다. 기존 회귀 테스트를 진행한다.
2. **Dynamic Routing:** Supervisor, 질의 유형, Action 정책과 제한된 Loop를 구현하고 Mock Tool로 Short/Extended Path를 확인한다.
3. **DB 조회:** 읽기 전용 Tool 3개와 근거 변환, 웹 보완을 구현하고 누락·오래된 정보·충돌을 테스트한다.
4. **Harness 강화:** 공유 예산, Deadline, Retry, 반복 제한, 안전한 종료와 실행별 지표를 확인한다. 최소한의 Guardrail은 1단계부터 적용하고 이 단계에서 확장한다.
5. **DB Feedback:** 검증된 사실 보강 후보 등록, 수동 승인, Transaction 기반 업데이트와 출처 이력을 처리한다. 중복 및 충돌을 테스트한다.
6. **Benchmark:** V4/V5 반복 실험과 Ablation을 수행하고 정확도·시간·비용 간 Trade-off를 분석한다. 기존 V1~V4 및 데이터 파이프라인을 불필요하게 변경하지 않는다.

## 16. 현재 한계 및 추가 검토 사항 (Current Limitations and Open Questions)

- 어떤 질의 및 평가 기준에 독립적 Reviewer가 필요하며, 필드별 근거 충분성 및 최신성 기준은 어떻게 정의할 것인가?
- 기존 ADK Agent를 안정적으로 감싸 재사용할지 LangChain 모델 Adapter와 Agent Interface로 전환할지? Python 3.14.7에서 패키지 호환성을 확인해야 한다.
- 토큰, 판단 횟수, 호출, 후보 수의 적정 상한은 얼마인가? 실험으로 결정한다.
- 실제 DB의 커버리지, 가격 비교 가능성, 근거 품질, 출처별 저장 허용 조건은 어떠한가? DB 내용 확인 이전에 완전성을 단정하지 않는다.
- 승인 대기 및 감사 이력 저장을 어떻게 설계할 것인가? 신규 Schema는 별도 검토가 필요하며 초기 MVP에서는 무승인 운영 DB 자동 쓰기를 금지한다.
- 초기 단일 질의 처리 MVP에서 지속성 Checkpointer 및 실행 재개가 필요한가? 필요성을 확인한 뒤 도입한다.

### 참고 자료 및 설계 근거

- V4 실제 소스: `04-multi-agent/tea_search_Multi_agenticAI/` (`main_orchestrator.py`, `orchestrator_budget.py`, `orchestrator_retry.py`, `orchestrator_decision.py`, `orchestrator_validation.py`, `tools.py`, `personalized_ranking.py` 등).
- 기존 DB Schema: `data_pipeline/schema/schema.sql`.
- LangGraph 공식 문서: [Overview](https://docs.langchain.com/oss/python/langgraph/overview), [Graph API build checklist](https://docs.langchain.com/oss/python/langgraph/use-graph-api), [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence).
- 본 문서는 실제 코드 열람과 설계 논의를 바탕으로 작성하였다. V5 구현, 통합 테스트 및 성능 실험은 아직 진행하지 않았다.

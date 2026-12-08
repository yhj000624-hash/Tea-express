## Evidence Recency Validation Completed

- Separated assessment status from the publication date of supporting evidence.
- Introduced `evidence_recency` to distinguish recent evidence, outdated evidence, unknown publication dates, and conflicting dates.
- Kept current availability marked as `unverified`, even when the supporting evidence was recently published.
- Passed unit tests and validation checks using previously saved real execution results.
- A complete end-to-end model rerun using the revised assessment instructions has not yet been performed.


## 최신성 처리 검증 완료
- 적합성 status와 근거 작성 시점을 분리함
- evidence_recency로 최근·오래됨·날짜 미확인·날짜 충돌을 표시함
- 최근 자료도 현재 제공 여부는 unverified로 유지함
- 단위 테스트와 기존 실제 결과 적용 검사 통과
- 변경한 평가 지시문으로 전체 모델 재실행은 아직 하지 않음

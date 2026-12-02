---
name: validation-designer
description: "실제 고객 검증을 위한 실험을 사전 설계하고 기준을 잠근다."
license: MIT
---

# validation-designer

[공통 실행 규칙](../../../workflows/protocol.md), [이벤트 계약](../../../workflows/events.md), [보존한 v1.0 스킬](../../../vendor/pdh-v1.0.0/skills/validation-designer/SKILL.md)을 읽는다. 원본 스킬이 지정한 MIT 참조 절차를 재사용한다. 정지 조건과 상태 전이는 저장소 공통 규칙 및 CLI를 따른다.

원본 실험·인터뷰 절차로 저비용 검증을 설계하고 `lock_test`로 측정·실패·성공 기준을 잠근다. HOLD 상태에서 문제 근거를 모을 경우 evidence_only 범위를 적용한다. 연락·실험 실행·유료 지출 승인을 별도로 확인한다. `start_test` 없이는 실제 결과를 등록할 수 없다.

문제 검증 카드를 잠그기 전에 기존 방법으로 쉽게 끝난 최근 사건을 성공 기준에 대입한다. 그 사건도 통과한다면 확인할 수 있는 결론은 행동의 존재까지다. 남은 불편이 가설이라면 기존 방법을 쓴 뒤 발생한 재작업·누락·비용 중 어떤 관찰을 성공으로 셀지 정하고, 수월하게 끝난 사례는 분모에 포함한다. 행동 빈도 자체를 묻는 실험은 그 범위로 결론을 한정한다. 이미 잠근 카드에서 이 문제가 발견되면 원래 기준과 결과 해석의 한계를 보존한다.

## 참조 원문

- [Forjd 검증 설계](../../../vendor/pdh-v1.0.0/references/upstream/forjd/startup-validation-test-designer.md)
- [Huryn 실험 설계](../../../vendor/pdh-v1.0.0/references/upstream/phuryn/brainstorm-experiments-new.md)
- [Huryn 인터뷰 스크립트](../../../vendor/pdh-v1.0.0/references/upstream/phuryn/interview-script.md)
- [기존 Test Card 양식](../../../vendor/pdh-v1.0.0/references/test-card.md)

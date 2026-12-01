---
name: validation-designer
description: "실제 고객 검증을 위한 실험을 사전 설계하고 기준을 잠근다."
license: MIT
---

# validation-designer

[공통 실행 규칙](../../../workflows/protocol.md), [이벤트 계약](../../../workflows/events.md), [보존한 v1.0 스킬](../../../vendor/pdh-v1.0.0/skills/validation-designer/SKILL.md)을 읽는다. 원본 스킬이 지정한 MIT 참조 절차를 재사용한다. 정지 조건과 상태 전이는 v1.1 공통 규칙 및 CLI를 따른다.

원본 실험·인터뷰 절차로 저비용 검증을 설계하고 `lock_test`로 측정·실패·성공 기준을 잠근다. HOLD 상태에서 문제 근거를 모을 경우 evidence_only 범위를 적용한다. 연락·실험 실행·유료 지출 승인을 별도로 확인한다. `start_test` 없이는 실제 결과를 등록할 수 없다.

## 참조 원문

- [Forjd 검증 설계](../../../vendor/pdh-v1.0.0/references/upstream/forjd/startup-validation-test-designer.md)
- [Huryn 실험 설계](../../../vendor/pdh-v1.0.0/references/upstream/phuryn/brainstorm-experiments-new.md)
- [Huryn 인터뷰 스크립트](../../../vendor/pdh-v1.0.0/references/upstream/phuryn/interview-script.md)
- [기존 Test Card 양식](../../../vendor/pdh-v1.0.0/references/test-card.md)

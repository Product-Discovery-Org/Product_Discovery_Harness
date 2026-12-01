---
name: decision-gate
description: "사전 기준과 실제 고객 결과를 비교하고 개발 준비 및 최종 결정을 기록한다."
license: MIT
---

# decision-gate

[공통 실행 규칙](../../../workflows/protocol.md), [이벤트 계약](../../../workflows/events.md), [보존한 v1.0 스킬](../../../vendor/pdh-v1.0.0/skills/decision-gate/SKILL.md)을 읽는다. 원본 스킬이 지정한 MIT 참조 절차를 재사용한다. 정지 조건과 상태 전이는 v1.1 공통 규칙 및 CLI를 따른다.

원본 인터뷰 종합과 feasibility 절차를 실행한다. `result`에 원자료, 표본, 관찰 근거와 기준 digest를 기록한다. 통과한 중요 가설 및 기능에 한해 `build_ready`를 검토한다. 검증 결과에 따른 HOLD, PIVOT, STOP은 `validation_decision`으로 기록한다. 실제 개발·배포는 별도 사용자 승인으로 기록한다.

## 참조 원문

- [Forjd 인터뷰 종합](../../../vendor/pdh-v1.0.0/references/upstream/forjd/startup-interview-synthesis.md)
- [Forjd 초기 제품 실현 가능성](../../../vendor/pdh-v1.0.0/references/upstream/forjd/startup-v1-feasibility.md)

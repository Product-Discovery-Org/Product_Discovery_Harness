---
name: opportunity-evaluator
description: "근거를 점수와 5개 Hard Gate에 연결하고 검증 우선순위를 정한다."
license: MIT
---

# opportunity-evaluator

[공통 실행 규칙](../../../workflows/protocol.md), [이벤트 계약](../../../workflows/events.md), [보존한 v1.0 스킬](../../../vendor/pdh-v1.0.0/skills/opportunity-evaluator/SKILL.md)을 읽는다. 원본 스킬이 지정한 MIT 참조 절차를 재사용한다. 정지 조건과 상태 전이는 v1.1 공통 규칙 및 CLI를 따른다.

G2 PASS 이후 원본 가설 발굴과 우선순위 절차를 적용한다. 6개 평가 차원과 모든 Hard Gate을 기록한다. 미확정 값은 null로 둔다. 새 비판은 backlog에 추가한다. `evaluate` 성공 후 Evidence Auditor에 넘긴다. 짧은 후보 보고용 BM 가설과 개선 가설은 감사에서 한정적으로 작성한다.

## 참조 원문

- [Huryn 가설 발굴](../../../vendor/pdh-v1.0.0/references/upstream/phuryn/identify-assumptions-new.md)
- [Huryn 가설 우선순위](../../../vendor/pdh-v1.0.0/references/upstream/phuryn/prioritize-assumptions.md)
- [Forjd 가설 점검](../../../vendor/pdh-v1.0.0/references/upstream/forjd/startup-problem-grilling.md)
- [기존 비교 배점](../../../vendor/pdh-v1.0.0/references/solo-rubric.md)

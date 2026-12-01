---
name: product-planner
description: "G3 PASS 및 명시적 제품 선택 이후 1~2페이지 기회 Brief를 기획한다."
license: MIT
---

# product-planner

[공통 실행 규칙](../../../workflows/protocol.md), [이벤트 계약](../../../workflows/events.md), [보존한 v1.0 스킬](../../../vendor/pdh-v1.0.0/skills/product-planner/SKILL.md)을 읽는다. 원본 스킬이 지정한 MIT 참조 절차를 재사용한다. 정지 조건과 상태 전이는 v1.1 공통 규칙 및 CLI를 따른다.

상태와 실제 승인 기록을 먼저 확인한다. G3 PASS인 선택 후보에만 원본 OST와 Brief 템플릿을 적용한다. `plan`으로 한 가지 흐름과 1~3개 필수 기능 및 제외 범위를 등록한다. 별도로 Brief digest의 G4 승인을 받는다.

## 참조 원문

- [Huryn Opportunity Solution Tree](../../../vendor/pdh-v1.0.0/references/upstream/phuryn/opportunity-solution-tree.md)
- [기존 Brief 양식](../../../vendor/pdh-v1.0.0/references/brief-template.md)

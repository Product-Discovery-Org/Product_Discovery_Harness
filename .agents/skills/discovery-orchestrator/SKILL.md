---
name: discovery-orchestrator
description: "PDH v1.1 저장소에서 자동·수동 탐색과 세션 재개, 상태 조회를 실행한다."
license: MIT
---

# discovery-orchestrator

[공통 실행 규칙](../../../workflows/protocol.md), [이벤트 계약](../../../workflows/events.md), [보존한 v1.0 스킬](../../../vendor/pdh-v1.0.0/skills/discovery-orchestrator/SKILL.md)을 읽는다. 원본 스킬이 지정한 MIT 참조 절차를 재사용한다. 정지 조건과 상태 전이는 저장소 공통 규칙 및 CLI를 따른다.

공통 규칙과 이벤트 계약을 연다. `init` → `next` → 스킬 로드 → `apply`를 반복한다. 자동 모드는 사용자 중간 선택을 요구하지 않으며 사용자는 최종 후보부터 검토한다. 수동 모드는 G1부터 기존 인간 선택을 유지한다. `/retro`는 재현 가능한 실패를 기록한다.

## 집중 탐색

한 시장을 파는 요청은 [집중 탐색](../../../workflows/focus.md)을 사용한다. 첫 가설이 막히면 같은 시장의 반례·대체 행동을 확인하고, 보류 시 구체적인 후속 질문을 남긴다.

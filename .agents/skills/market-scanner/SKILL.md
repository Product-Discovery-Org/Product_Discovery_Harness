---
name: market-scanner
description: "창업자 조건에 맞는 한국 B2C 고객 과업을 조사 후보로 등록한다."
license: MIT
---

# market-scanner

[공통 실행 규칙](../../../workflows/protocol.md), [이벤트 계약](../../../workflows/events.md), [보존한 v1.0 스킬](../../../vendor/pdh-v1.0.0/skills/market-scanner/SKILL.md)을 읽는다. 원본 스킬이 지정한 MIT 참조 절차를 재사용한다. 정지 조건과 상태 전이는 v1.1 공통 규칙 및 CLI를 따른다.

프로필을 먼저 읽고 고객·상황·과업·접근 경로·창업자 적합성을 기록한다. 원본 Forjd inventory 절차를 사용한다. 초기 시장 후보까지만 작성하고 `add_round`로 등록한다. 해외 제품 존재를 탈락 사유로 삼지 않는다. 상세 경쟁 비교는 Competitor Hunter에서 한다.

## 참조 원문

- [Forjd 문제 목록](../../../vendor/pdh-v1.0.0/references/upstream/forjd/startup-problem-inventory.md)

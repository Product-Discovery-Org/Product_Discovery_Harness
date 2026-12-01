---
name: pain-point-miner
description: "실제 한국 고객의 반복 문제와 현재 대체 행동을 원문에서 확인한다."
license: MIT
---

# pain-point-miner

[공통 실행 규칙](../../../workflows/protocol.md), [이벤트 계약](../../../workflows/events.md), [보존한 v1.0 스킬](../../../vendor/pdh-v1.0.0/skills/pain-point-miner/SKILL.md)을 읽는다. 원본 스킬이 지정한 MIT 참조 절차를 재사용한다. 정지 조건과 상태 전이는 저장소 공통 규칙 및 CLI를 따른다.

G1 PASS 이후 원본 절차의 ledger·인터뷰 정리 방식을 실행한다. 같은 고객군과 가설에 속하는 독립 원문 2개 이상과 실제 대체 행동을 연결한다. 제품 업데이트로 해결된 관찰과 접근 실패를 제외한다. `mine`에 가설·문제·대체 행동과 근거 ID를 제출한다.

## 참조 원문

- [Forjd 문제 원장](../../../vendor/pdh-v1.0.0/references/upstream/forjd/startup-problem-ledger.md)
- [Huryn 인터뷰 요약](../../../vendor/pdh-v1.0.0/references/upstream/phuryn/summarize-interview.md)

## 집중 탐색

집중 모드에서는 G1과 병행할 수 있다. 같은 고객군·가설의 최근 경험과 대체 행동을 찾아 근거 ID로 기록하고, 이후 G1/G2가 모두 PASS일 때 평가한다.

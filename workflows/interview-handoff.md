# 고객 인터뷰 준비와 결과 기록

보류한 문제 가설에서 독립 고객의 최근 행동을 직접 확인할 때 쓴다. 실제로 접근할 수 있는 모집 경로와 관찰 기준은 [검증 설계 스킬](../.agents/skills/validation-designer/SKILL.md)에 따라 정한다. 모집 경로가 불명확하면 확인할 접근 경로부터 기록한다.

1. 대상, 모집 조건, 분모, 제외 기준과 판정 기준을 정해 `scope: evidence_only`, `metric_kind: problem_behavior`, `contact_required: true`인 `lock_test` 이벤트를 적용한다. 집중 탐색에서는 같은 가설의 `focus_gap`에 카드 ID를 연결한다.
2. 카드에서 모집 문안과 최근 사건 중심의 인터뷰 질문을 생성한다. `[대상 과업]`과 `[소요 시간]`을 실제 조사에 맞게 채운다. 질문 설계는 [보존한 인터뷰 스크립트](../vendor/pdh-v1.0.0/references/upstream/phuryn/interview-script.md)를 참고한다.

   ```sh
   python3 scripts/pdh.py handoff RUN --candidate CANDIDATE --test TEST_ID \
     --output reports/runs/RUN-interview-pack.md
   ```

3. 준비 문서에 표시된 승인 범위를 확인한다. 필요한 승인을 기록하고 `start_test` 이벤트를 적용한 뒤 모집과 관찰을 진행한다. `handoff`는 카드와 승인 기록을 읽어 문서를 출력하는 명령이다.
4. 실제 참여자의 관찰을 익명화해 해당 카드의 `experiment_id`와 연결한다. `observed_at`에 인터뷰 관찰일을 쓰고 실제 사건일은 관찰 기록에 포함한다. 같은 참여자의 여러 사건은 하나의 `independent_group`으로 연결한다. 원자료는 Git에서 제외한 `research/raw/`에 둔다. [Ledger 및 결과 이벤트 계약](events.md)
5. 잠긴 기준으로 `result`를 기록한다. 집중 실행에서는 다음 세션에 필요한 조건과 한도를 `next`에서 확인한다. G2에서는 고객군·가설이 일치하는 독립 관찰과 실제 대체 행동을 계속 확인하며, 평가에는 G1과 G2가 필요하다. [집중 탐색과 재개](focus.md)

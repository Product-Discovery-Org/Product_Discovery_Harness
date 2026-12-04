# 실행 상태와 이벤트 계약

`state/<run>.json` 형식은 `schema`("1.1"), `id`, `mode`(auto/manual), `budget`, `created_at`, `events`다. `init`이 예산을 스냅샷으로 고정한다. 이벤트는 성공할 때만 순서대로 누적된다. CLI가 UTC 시각을 넣고, 파일 잠금과 원자적 교체를 사용한다. `check`는 이벤트를 처음부터 재생한다. 전체 예제는 [고정 테스트 이벤트](../tests/fixture_data.py)에 있다.

집중 모드의 일지는 `schema: "1.2"`, `mode: "focus"`와 해당 실행의 시장·세션 수·분류별 예산을 담은 `focus`를 추가한다. 기존 1.1 일지는 그대로 재생한다.

`research_priority` 또는 `validation_lead`가 들어 있는 일지는 CLI에서 성공적으로 저장할 때 기존 모드를 유지하며 `schema: "1.3"`으로 기록한다. 이전 1.1·1.2 일지도 새 CLI에서 읽을 수 있다. 이전 실행 파일이 필요한 경우, 롤백 전에 아래 명령으로 별도 사본을 만든다.

```sh
python3 scripts/pdh.py export-legacy RUN --output-dir /path/to/legacy-state
```

사본은 두 조사 우선순위 이벤트만 제외하고 최근 승인·시작·결과를 원래 순서로 보존한다. 원본과 기존 사본을 덮어쓰지 않는다. 이전 형식으로 재생할 수 없는 경우에는 사본을 쓰지 않으므로 현재 일지를 호환 버전에서 계속 사용한다. 사본도 원자료와 동일하게 로컬에 저장하고, 이전 실행 파일의 `--state-dir`에 사본 디렉터리를 지정한다.

### 검증 기준 변경 후 과거 일지 복구

`check`가 과거 이벤트를 거절하면 `recover RUN`으로 첫 실패 번호와 사유, 원래 이벤트 배열을 확인한다. 출력에는 원자료와 승인 참조가 포함되므로 로컬에서 확인한다. 복구 시에는 유지할 마지막 이벤트 번호를 직접 고른다. 예를 들어 19번 개발 준비 판정이 실패했다면 18번까지 복사해 현재 판정을 확인할 수 있다. 실제 실험 결과를 정정해야 한다면 결과 기록 전의 번호를 고른다.

```sh
python3 scripts/pdh.py recover RUN
python3 scripts/pdh.py recover RUN --through 18 --output-dir /path/to/recovered-state
python3 scripts/pdh.py --state-dir /path/to/recovered-state view RUN
```

번호는 1부터 시작하며 0은 빈 이력이다. CLI는 선택한 구간에서 개발 준비 판정과 개발·배포 승인을 제외하고 현재 규칙으로 다시 재생한다. 성공하면 별도 디렉터리에 새 사본을 만들고 제외된 승인·판정 번호와 구간 뒤의 이벤트 수를 출력한다. 원본에는 실패 뒤의 기록도 남는다. 사본에서 계속하기 전에 이후 근거 무효화, 중단 결정, 추가 가설 등 현재 판단에 필요한 기록을 원본과 대조해 반영한다. 개발 인계에는 재검증과 새 승인이 필요하다.

이벤트 파일은 JSON 객체로 작성한다. `type` 이외의 데이터는 아래 표를 따른다. 후보 이벤트에는 `candidate` ID를 넣는다. `at`은 CLI가 생성한다. `approve` 이벤트는 승인 전용 명령으로 기록한다.

| 이벤트 | 데이터 |
|---|---|
| `add_round` | `candidates` 배열. 각 행은 id, market_key, name, segment, job, founder_fit(PASS/HOLD/FAIL), founder_fit_rationale, access_route. 기본 후보 수 미만이면 exhausted_reason을 기록해 추가 라운드를 닫는다. |
| `reserve_web` | count, purpose. 검색어·URL 등 입력 항목 수를 차감한다. 마지막 호출의 결과는 후속 단계에 반영할 수 있다. |
| `assumption` | item 객체. id, claim, category, impact, uncertainty, evidence_ids, cheapest_test, status, critical(boolean). |
| `evidence` | rows 배열. 아래 Ledger 필드 사용. 재인용은 원문·그룹으로 연결한다. |
| `competition` | channels 객체의 키는 policy.json의 국내 8채널. 각 값은 query, finding, outcome(found/no_match/inaccessible), evidence_ids. domestic, foreign 배열은 name, customer, job, features, price_bm, launch, update, reviews_usage, complaints_resolution, advantage, coverage(full/partial/none/unknown), evidence_ids를 포함한다. foreign은 korean_usage, korean_access도 포함한다. domestic이 비면 no_domestic_reason이 필요하며 G1은 HOLD다. |
| `mine` | problem, hypothesis_id, problem_ids, actual_workaround, workaround_ids. |
| `evaluate` | scores, hard_gates, priority_assumptions(1~3개 ID). scores의 각 값은 null 또는 rating(0~5), anchor, evidence_ids 객체. hard_gates의 각 값은 아래 체크 형식. |
| `audit` | basis(평가 fingerprint), context(same_context/separate_context), review_locator, unknowns 배열, counter_evidence_ids, critical_blockers 배열, review와 checks 객체. 통과 시 report는 policy.json의 아홉 필드이며 각 항목은 text, evidence_ids를 가진다. |
| `disposition` | outcome(HOLD/PARKED/STOP), code, reason, evidence_ids. 코드는 insufficient_evidence, founder_fit, fatal_constraint, domestic_task_solved, valid_falsification, out_of_scope, budget. |
| `reinforce`, `reopen` | 각각 gap과 target, 또는 reason. 보강 이후 신규 독립 원문을 ledger에 추가한 뒤 reopen을 제출한다. |
| `invalidate` | id, reason. 무효화된 행을 보존하고 후속 Gate를 다시 HOLD로 둔다. |
| `finish` | reason(shortlist_cap, inventory_exhausted, round_budget, web_budget, event_budget, time_budget, 집중 모드의 focus_review). 프로그램이 종료 조건을 확인한다. |
| `focus_gap` | 집중 실행 후속 검증. id, hypothesis_id, kind(competition/customer/counterevidence/access), question, method, advance_if, hold_if, evidence_ids, 필요하면 evidence_only test_id와 유효한 반증을 정의하는 stop_if. |
| `research_priority` | 조사 우선순위. outcome(CHECK_ONCE/PARK), reason, reopen_if, 선택 evidence_ids. CHECK_ONCE에는 question, 접근 가능한 target, 집중 모드의 미사용 gap_id가 필요하다. 종료 뒤 보류한 집중 후보에도 기록할 수 있다. |
| `validation_lead` | 우선 검증 후보. hypothesis_id, signal(problem/workaround), evidence_ids, question, target, advance_if, stop_if. 조사 중 후보당 1회 기록하며, 같은 고객군·가설의 날짜가 있는 현재 E2 이상 문제나 우회 행동이 한 건 이상 필요하다. |
| `failure` | id, observed_issue, reproduction, consequence, corrective_action. |
| `plan` | brief 객체. locator, journey, features(ID→기능 설명, 최대 3개), excluded 배열, evidence_ids. brief digest는 `view`에서 확인한다. |
| `lock_test` | test_id, scope(product/evidence_only), card. card 키는 segment, recruitment, n_min, denominator, exclusions, duration, metric, metric_kind(problem_behavior/product_behavior/payment/repeat_use), success_min, failure_max, success_rule, failure_rule, stop, validity, owner, method, cost_krw, contact_required, hypothesis_ids, feature_ids다. 측정값이 높을수록 좋은 기준으로 정규화한다. |
| `start_test` | test_id, criteria_digest. 실험 실행과 해당되는 연락·유료 승인 및 사전 잠금을 확인한다. |
| `result` | test_id, criteria_digest, sample_n, metric_value, valid, raw_locator, rationale, evidence_ids. 실제 관찰의 원자료와 관련 가설·고객군을 연결한다. |
| `validation_decision` | recommendation(HOLD/PIVOT/STOP), rationale. PIVOT/STOP 추천에는 유효한 반증이 필요하다. |
| `build_ready` | rationale, unresolved_critical_contradictions(빈 배열). 모든 제품 테스트·중요 가설·범위의 검증을 확인한다. |

### 실험 결과와 재검증

- 근거 확인용 카드는 후보가 `PARKED`·`STOP`이거나 조사 우선순위가 `PARK`이면 시작할 수 없다. 기존 승인은 보존한다. 보류 전에 시작한 카드에는 관찰 결과를 기록할 수 있다.
- 결과에 사용하는 직접 근거는 같은 실험·고객군·가설에 연결해야 한다. 실험 시작일 ≤ 관찰일 ≤ 원자료 확인일 ≤ 결과 기록일 범위에서 판정한다. `problem_behavior`에는 직접 관찰한 E3 우회 행동도 쓸 수 있다. 제품 행동, 결제, 반복 사용 지표는 각각 기존 근거 유형을 요구한다.
- 결과에 인용한 근거를 무효화하면 현재 카드 판정은 `HOLD`로 돌아간다. 결정 이력에는 결과 기록 당시의 판정이 남는다.
- 제품 실험이 모두 통과해도 중요 가설 또는 기획 기능이 빠져 있으면 `validation_decision`으로 `HOLD`를 기록할 수 있다. 남은 카드 한도에서 추가 실험을 잠그고 자체 승인과 결과를 기록한다. `BUILD_READY` 뒤 중요 가설이 추가되면 G5·G6가 보류되고, 새 가설까지 검증한 뒤 `build_ready`를 다시 적용한다.

체크 객체는 `status`, `rationale`, `evidence_ids`를 가진다. G3와 Shortlist 키는 `config/policy.json`을 따른다. audit review 키는 original_access, version_recency, independence_duplicates, current_resolution, competitor_job_coverage, demand_scope, score_traceability, counter_evidence_unknowns, access_solo다. PASS에는 실제 원문 Evidence ID가 필요하다.

집중 모드의 `reserve_web`은 `phase`(landscape/competition/customer/followup)를 받는다. `competition`에는 `critical_channels`(web, manual 및 과업별 필수 채널)와 `critical_unknowns`(미확인 중요 정보 배열)를 추가한다. 후속 입력의 채널을 기존 기록 위에 반영하고 경쟁군 목록은 전체 스냅샷으로 갱신한다. 보류 세션은 `resume-focus RUN --gap ID --reason REASON`으로 이어간다. [집중 탐색 예시](focus.md)

`research_priority`는 조사 순서를 기록한다. `CHECK_ONCE`의 집중 질문은 `focus_gap.question`과 일치해야 한다. 연결된 검증의 시작 후 결과가 없으면 `AWAIT_RESULT`, 유효한 통과 결과가 있으면 `REFINE`으로 검토할 근거를 표시한다. 평가 진입은 G1·G2 요건을 따른다. 확인을 마쳐도 진행 조건을 충족하지 못하면 `PARK`로 표시하고, 기록된 실험 결과는 후속 행동에서 검토한다. 재개하면 이전 보류 또는 다른 질문의 우선순위는 해제하되 결정 이력은 보존한다. 자동 탐색의 보강은 `triage`와 `reinforcement_options`를, 집중 탐색의 후속 작업은 `triage`와 `followup_actions`를 함께 읽는다.

`validation_leads`는 종료 후 `next`와 `view`, 보고서에서 확인한다. 기록은 고객 검증 우선순위이며 정식 쇼트리스트, Gate, 예산 종료 조건에는 영향을 주지 않는다. 보류 우선순위 `PARK`, 제외 `PARKED`, 중단 `STOP`, 정식 후보 승격, 근거 무효화가 적용되면 해당 후보를 목록에서 제거한다. 실행별 쇼트리스트 개수 설정을 우선 검증 후보의 개수 상한에도 사용한다.

집중 탐색에서 우선 검증 후보를 `CHECK_ONCE`로 표시하려면 같은 가설과 질문으로 등록된 후속 질문과 재개 가능 회차가 필요하다. 연결된 카드가 시작됐거나 결과가 있으면 `followup_actions`에서 해당 상태를 확인한다. 보고서에는 확인 경로와 카드의 모집 정보를 복사하지 않는다. 상세 경로는 로컬 `view` 또는 `handoff`에서 확인한다.

## Ledger 행

| 필드 | 형식 |
|---|---|
| id | 후보에서 유일한 Evidence ID |
| url, locator | HTTP(S) 원문 URL 또는 null, 구체적인 원문 위치 또는 로컬 원자료·행 |
| observed_at, accessed_at | ISO 날짜 또는 null |
| observed_month | 선택값. 정확한 날짜 없이 관찰 월만 알면 YYYY-MM으로 보관한다. 이때 observed_at은 null이다. 시작 이후의 고객 실험 결과에는 관찰 일자가 필요하다. |
| segment, observation | 관찰 대상 고객군 또는 미확인, 관찰 사실 |
| level, hypothesis_ids | E0–E5를 정수 0–5로 표현, 가설 ID 배열 |
| limitations, counter_evidence_ids | 출처 한계, 반례 Evidence ID 배열 |
| independent_group, product_version | 원 참여자·사건·출처 그룹, 제품 버전. 미확인은 null/unknown |
| kind | ai_hypothesis, official, market_signal, public_experience, observed_workaround, customer_interview, product_behavior, payment, repeat_use |
| accessed, synthetic, invalidated | 각각 원문 접근, 합성, 무효화 여부 |
| current_status | current, resolved, unknown, not_applicable |
| experiment_id | 시작을 기록한 해당 실험 ID 또는 null. 해당 실험의 직접 결과만 결과 판정에 사용한다. |

평가 fingerprint는 유효한 원문 위치의 SHA-256 집합을 고정한다. 재평가는 새 원문 위치와 기존과 다른 그룹이 모두 있을 때만 가능하다. 증거 추가는 원 행을 덮어쓰지 않는다. 원문 접근·독립성·현재성 등 사람이 판단한 필드를 체크하므로 데이터의 진위는 실제 원문에서 감사한다.

## 승인 범위

`pdh.py approve RUN CANDIDATE ACTION --scope SCOPE --user-message-ref REF`

- market_selection, product_selection의 scope는 후보 ID.
- brief_approval, development는 기획 Brief의 digest.
- customer_contact, experiment_execution, paid_experiment의 scope는 시작 전 잠긴 test ID.
- deployment의 scope는 실제 사용자 승인에 명시된 배포 대상이다. 개발 승인이 선행한다.

CLI는 GitHub 또는 ChatGPT 신원·권한 서비스 없이 동작한다. 승인 출처가 사실인지 확인할 책임은 실행자에게 있다. 로컬 파일 직접 편집 및 외부 웹 도구의 우회 호출을 OS 수준에서 차단하지 않는다.

## 조사 중 추천과 진행 집계

`next`와 이벤트 적용 직후의 출력은 기존 `task`와 함께 선택적인 `recommended_action`을 표시한다. 가설에 연결된 유효한 관찰을 방금 적용했다면 `review_observations`로 원문을 검토한다. 우선 검증 후보 또는 근거 검증 카드를 방금 기록했다면 해당 질문이나 카드의 다음 행동을 확인한다. 예약만 기록한 경우 새 관찰 검토를 제안하지 않는다. 명시적 `PARK` 상태인 진행 중 후보에는 종료 처리를 제안한다.

종료 출력의 `recommended_action`은 선택된 후속 질문이나 카드의 다음 행동을 보여준다. 종료한 자동 탐색의 우선 검증 후보는 새 집중 탐색에서 이어갈 수 있다. `tree`는 시작·승인·결과 검토가 필요한 추천 카드가 있으면 `review_followup`으로 표시한다.

`view`의 `research_progress`는 첫 판단 이벤트, 그때까지 예약한 웹 입력과 일지의 시작 이후 경과 초, 카드 잠금·시작·결과 수와 현재 중단 후보 수를 제공한다. 첫 판단은 disposition, research_priority, validation_lead, lock_test 중 첫 이벤트다. 해당 이벤트가 없는 일지의 first_decision은 null이다. 기록 시점 사이의 경과이며 사람의 작업 시간을 나타내지 않는다.

공유용 `report`는 기본값으로 근거 ID를 표시한다. URL, 위치, 관찰 문구와 한계까지 공개 가능한지 확인한 행은 생성할 때 `--publish-evidence 후보ID/근거ID`로 지정한다. 여러 행은 옵션을 반복한다. 기존 공개 출처 유형·수준·유효성 조건도 적용한다. 이는 일지 행을 출력하는 옵션이며 보고서의 직접 작성 문구는 공유 전에 별도로 확인한다.

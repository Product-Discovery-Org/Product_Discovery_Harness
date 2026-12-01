# 한 시장 집중 탐색

한 고객군에서 중요한 가설 2~3개를 비교한다. 시장을 먼저 등록하고 가설은 각기 다른 Assumption ID로 기록한다. 새 제품 후보를 만들 때마다 시장을 추가하는 대신, 기존 도구를 쓰는 상황과 쓰고도 남는 문제를 같은 실행에서 구분한다.

## 시작과 재개

```sh
python3 scripts/pdh.py init shift-pay --mode focus --market '교대·시급 근로자의 생활비 관리'
python3 scripts/pdh.py next shift-pay
```

Codex 또는 Work에서 “`shift-pay` 실행을 열고 교대·시급 근로자가 급여가 적은 달에 월세와 카드값을 어떻게 남기는지 조사해”라고 요청한다. `add_round`에 시장 후보 하나를 추가하고, Assumption Backlog에는 예를 들어 급여 예상, 예상 이후의 결제 계획, 별도 통장으로 충분히 해결되는 반례를 나눠 기록한다.

`next`의 `focus_research`는 지금 기록 가능한 조사 단계와 빠진 경쟁 정보를 제공한다. 같은 실행 ID에서 작업 중인 세션을 이어갈 때는 `next`를 다시 읽는다. 이미 보고서를 출력한 보류 세션은 다음과 같이 재개한다.

```sh
python3 scripts/pdh.py next shift-pay
python3 scripts/pdh.py resume-focus shift-pay --gap recent-pay-cycle --reason '급여일 직전 실제 자금 이동 사례 확인'
python3 scripts/pdh.py view shift-pay
```

`recent-pay-cycle`은 실행에 저장된 예시 후속 질문 ID다. 실제로는 `next`의 `resume_options`에서 고른다. 기존 근거, 가설, 종료 기록과 유효한 G1/G2를 이어받는다. 같은 후속 질문에 세션을 두 번 배정할 수 없다. 지난 평가를 다시 제출하려면 선택한 질문의 가설을 지지하거나 반박하는 새로운 독립 근거가 있어야 한다. 고객 문제를 다시 판단할 질문에서는 E2 이상의 새 근거가 필요하다.

## 조사 예산과 Gate

| 웹 입력 분류 | 세션별 기본 한도 | 사용처 |
|---|---:|---|
| `landscape` | 12 | 고객 상황과 국내 문제 지형 |
| `competition` | 18 | 국내 직접 경쟁자 및 대표 수동 대체재 |
| `customer` | 36 | 최근 첫인칭 경험, 실제 대체 행동, 반례 |
| `followup` | 16 | 판단을 바꿀 한 가지 공백의 표적 보강 |

검색어 하나 또는 원문 열기 하나마다 `reserve_web`에 `phase`와 `count`를 기록한다. 기본 한도는 세션당 82개, 실행당 최대 세션 3회다. [집중 탐색 설정](../config/focus.json)은 새 실행에 반영된다.

- 고객 문제와 국내 경쟁 조사는 순서에 관계없이 기록할 수 있다. G2는 같은 가설·고객군에 대해 서로 독립된 최근 문제 원문 두 개와 실제 대체 행동을 요구한다.
- 경쟁 조사에서는 웹과 수동 대안을 기본 필수 채널로 둔다. 주요 직접 경쟁자가 스토어에서만 확인 가능하다면 해당 스토어도 필수로 추가한다. 판정을 바꿀 수 있는 미확인 사항은 `critical_unknowns`로 기록한다. 주변 채널의 접근 실패와 미조사 상태는 별도로 보고한다.
- G1과 G2가 모두 PASS일 때 평가·감사를 진행한다. 출처 독립성, 창업자 적합성, 사용자 승인, 정식 기획과 BUILD 조건은 기존 규칙을 따른다.
- 재개 후 `competition`에 보완한 채널만 제출해도 기존 채널 기록이 유지된다. `domestic`과 `foreign`에는 최신 전체 경쟁군을 제출한다.

## 보류를 검증 과제로 남기기

`focus_gap`으로 질문과 두 가지 판정 조건을 기록한다. 아래 카드는 고객 행동을 검토하기 위한 예시다.

```json
{
  "type": "focus_gap",
  "candidate": "shift-workers",
  "id": "recent-pay-cycle",
  "hypothesis_id": "bill-planning",
  "kind": "customer",
  "question": "월급이 적은 달에 교대·시급 근로자는 월세와 카드값을 어떻게 남겨 두는가?",
  "method": "근로자 5명의 최근 두 급여 주기를 재구성하고 실제로 사용한 기록이나 분리 방식을 확인",
  "advance_if": "3명 이상이 예정 지출을 실제로 조정했고 2명 이상이 사용한 기록이나 분리 방법을 보여줌",
  "hold_if": "판정 기준 미달이나 모집·자료 부족",
  "evidence_ids": []
}
```

이 숫자는 파일럿의 진행 기준이다. 고객 검증을 진행할 때는 `lock_test`에 `scope: evidence_only`로 사전 고정하고, 연결할 카드가 있으면 `focus_gap`에 `test_id`를 추가한다. 연락·실험 실행·비용 지출은 해당 사용자 승인을 기록한 뒤 진행한다. 파일럿에서 관찰한 문제와 대체 행동은 연결한 가설에만 쓴다.

`{"type":"finish","reason":"focus_review"}` 이벤트로 현재 조사 세션을 마친다. `pdh.py report RUN`은 추천 0개일 때도 보류 이유와 기록된 다음 검증 과제를 출력한다. 예산을 소진한 경우 사용 가능한 조사 결과를 반영한 뒤 예산 종료를 기록한다. 여러 세션을 비교할 때는 추천 수와 함께 새 독립 고객 관찰, 실제 반례, 실행 가능한 검증 카드, 지출한 웹 입력 수를 본다.

## 참고 구현

관점별 질문은 [Stanford STORM](https://github.com/stanford-oval/storm), 조사 공백별 반복은 [LangChain Open Deep Research](https://github.com/langchain-ai/open_deep_research) 및 [GPT Researcher](https://github.com/assafelovic/gpt-researcher), 근거 우선순위와 출처 중복 검토는 [ASReview](https://github.com/asreview/asreview)를 참고했다. 집중 모드는 PDH의 Python 이벤트 검사를 사용한다.

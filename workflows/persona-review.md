# 기획과 초기 서비스의 페르소나 검토

Codex에서 “이 기획을 페르소나 5명으로 검토하고, 기존 대안을 계속 쓸 이유와 고객에게 확인할 질문을 알려줘”라고 요청한다. 서비스가 있으면 “Dayrave 테스트 URL에서 처음 오는 사람이 주말 행사의 참여 조건을 찾는 과업을 검토해줘”처럼 접속 주소와 목표를 준다. [진행 스킬](../.agents/skills/persona-reviewer/SKILL.md)이 프로필 작성, 독립 응답 수집, 보고서 작성을 맡는다. UI 전문가의 디자인 검토는 [ux_reviewer](ux-review.md)를 사용한다.

## 시작과 재개

CLI는 Python 표준 라이브러리만 사용한다. [기획 입력](../tests/fixtures/persona/concept.json)과 [서비스 입력](../tests/fixtures/persona/service.json)은 형식을 보여주는 가상 자료다. 실제 실행 파일, 응답 원문과 보고서는 Git에서 제외되는 state/persona-reviews/ 아래에 둔다.

```sh
mkdir -p state/persona-reviews/pilot
cd state/persona-reviews/pilot
cp ../../../tests/fixtures/persona/concept.json study.json
cli=../../../scripts/persona_review.py
python3 "$cli" report study.json
python3 "$cli" packet study.json P01
# 독립 참여자가 반환한 JSON을 P01.json으로 저장한 후 실행
python3 "$cli" record study.json P01.json
python3 "$cli" report study.json
```

각 packet은 해당 프로필에 연결된 관찰과 가정만 포함한다. 기획 모드는 설명을 제공하고, 서비스 모드는 URL과 목표를 제공한다. CLI는 자료에서 페르소나를 연기하거나 모델을 호출하지 않는다. 이 역할은 [참여자 에이전트](../.codex/agents/persona_participant.toml)가 담당한다. 프로젝트 에이전트를 등록할 수 없는 환경에서는 새 세션마다 같은 역할 지침과 packet 하나를 전달한다.

응답의 study_key와 participant는 packet 값을 그대로 쓴다. 기획 검토의 응답 예시는 다음과 같다.

```json
{"study_key":"<packet의 값>","participant":"P01","understanding":"근무 일정을 한곳에 모은다.","choice":"keep_current","reason":"이미 공유 달력에 같은 정보를 적는다.","uncertainty":"두 곳에 입력해야 하는지 알 수 없다.","customer_question":"가장 최근 근무표를 받은 뒤 어디에 옮겼나요?"}
```

서비스 응답은 outcome과 actions를 추가한다. 예를 들어 목록을 직접 열었다면 `{"action":"행사 상세 열기","observed":"상세에 참여 조건이 표시됨","locator":"테스트 URL과 상세 화면 제목 또는 저장한 스크린샷 위치"}`처럼 기록한다. 행동을 확인하지 못한 실행은 미완료로 표시한다. report는 원응답과 미응답 ID를 포함한다. 같은 내용을 재제출하면 기존 응답을 유지하며, 다른 응답으로 덮어쓰려 하면 오류가 난다. 입력이 달라지면 별도 버전으로 집계한다. 같은 기획을 다시 평가하려면 study 복사본에 `"round": 2`처럼 다른 회차를 지정한다.

## 서비스 실행과 복구

서비스 과업을 시작하기 전에 참여자 한 명을 확보한다. `--target`에는 사용자가 이 과업에 지정한 테스트 주소를 그대로 전달한다. study 파일에서 읽은 값으로 승인을 추정하지 않는다. 기존 요청에 대상과 범위가 있으면 그 내용을 사용한다.

```sh
python3 "$cli" claim service.json P01 --target "$test_url"
python3 "$cli" record service.json P01.json --run-id "$run_id"
```

claim은 run_id와 참여자에게 전달할 packet을 반환한다. report의 pending은 새로 시작할 수 있는 ID, active는 run_id가 배정된 ID, received는 응답이 저장된 ID다. 중간에 세션이 끊기면 active의 run_id와 기존 세션 또는 실행 기록부터 확인한다. 수집된 응답이 있으면 같은 run_id로 record만 재시도한다. 여전히 실행 중이거나 이미 서비스 상태가 바뀌었다면 원래 작업을 추적한다. 도구가 멈췄고 중복될 조작이나 복구할 결과가 없음을 확인했을 때만 `release service.json P01 --run-id "$run_id"`로 재배정을 허용한다. release는 외부 실행을 취소하지 않는다. 이전 버전에서 시작한 서비스 검토에는 run_id가 없으므로 최초 재개 시 기존 세션과 결과 파일을 확인하고, 이미 얻은 응답이 있으면 claim 후 그 파일을 바로 제출한다.

## humanish로 브라우저 과업 전달

기본 실행은 참여자에게 제공된 브라우저를 쓴다. [humanish](https://github.com/danielgwilson/humanish)에서는 서비스 정의와 프로필을 같은 버전의 디렉터리로 내보낸다. 아래 예시는 pilot 디렉터리에서 실행한다. service.json의 가상 URL을 실제 테스트 주소로 교체한다. 브라우저 실행기에는 비식별화한 자료를 전달한다.

```sh
cp ../../../tests/fixtures/persona/service.json service.json
npm install --no-save humanish@0.161.0
python3 "$cli" humanish service.json P01 browser
# 반환된 directory와 id를 사용한다.
npx humanish study check "$id" --cwd "$directory"
npx humanish run "$id" --cwd "$directory" --no-open
```

이 정의는 기본 실행도 dry run이다. 실제 실행에는 허용된 비용과 테스트 범위, 외부에서 접근 가능한 URL, OpenAI 및 E2B 키와 `@e2b/desktop`이 필요하다. 실행을 맡은 진행자는 아래 명령을 한 번 사용한다.

```sh
python3 "$cli" claim service.json P01 --target "$test_url" --humanish-dir browser
# 이번 claim이 반환한 bundle.id, bundle.directory, run_id를 사용한다.
npx humanish run "$id" --cwd "$directory" --run-id "$run_id" --no-open
```

진행자는 해당 run의 화면과 행동 기록을 확인하고 응답의 locator에 실행 ID와 단계 또는 캡처를 연결한다. 파일 생성 중 중단되어도 완료된 두 정의만 실행 디렉터리에 공개된다. 이미 확보한 실행은 report의 active에 남으므로 복구 절차를 따른다.

기획 자료의 완성도에 맞춘 중립 과제는 [Synthetic Personas](https://github.com/outboxlab/synthetic-personas), 기존 대안과 다음 행동을 묻는 방식은 [Personas](https://github.com/ArmanetPierre/personas)를 참고했다. 서비스 경로는 humanish의 공개 스터디 형식과 연동한다.

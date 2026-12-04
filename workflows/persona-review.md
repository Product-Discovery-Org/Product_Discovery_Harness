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

서비스 응답은 outcome과 actions를 추가한다. 예를 들어 목록을 직접 열었다면 `{"action":"행사 상세 열기","observed":"상세에 참여 조건이 표시됨","locator":"테스트 URL과 상세 화면 제목 또는 저장한 스크린샷 위치"}`처럼 기록한다. 행동이 없으면 pending에 둔다. report는 원응답과 미응답 ID를 포함한다. 같은 내용을 재제출하면 기존 응답을 유지하며, 다른 응답으로 덮어쓰려 하면 오류가 난다. 입력이 달라지면 별도 버전으로 집계한다. 같은 기획을 다시 평가하려면 study 복사본에 `"round": 2`처럼 다른 회차를 지정한다.

## humanish로 브라우저 과업 전달

기본 실행은 참여자에게 제공된 브라우저를 쓴다. [humanish](https://github.com/danielgwilson/humanish)를 쓰려면 아래처럼 service 입력 한 명을 독립 스터디와 프로필로 내보낸다. 아래 경로는 앞 절의 pilot 디렉터리 기준이다. service.json의 예제 주소를 실제 테스트 URL로 교체하고, 별도 작업 디렉터리에 humanish 0.161.0을 설치한다.

```sh
cp ../../../tests/fixtures/persona/service.json service.json
mkdir -p browser/humanish/studies browser/humanish/personas
python3 "$cli" humanish service.json P01 study > browser/humanish/studies/p01.yaml
python3 "$cli" humanish service.json P01 persona > browser/humanish/personas/p01.yaml
cd browser
npm install --no-save humanish@0.161.0
npx humanish study check p01
npx humanish run p01 --dry-run --no-open
```

생성 파일은 YAML에서 읽을 수 있는 JSON 형식이다. dry run은 정의와 결과 묶음만 확인한다. 실제 실행에는 외부에서 접근 가능한 테스트 URL, OpenAI 및 E2B 키와 `@e2b/desktop`이 필요하다. 허용된 비용과 테스트 범위에서 `npx humanish run p01 --no-open`을 실행한다. 진행자는 실제 run의 화면·행동 기록을 확인하고 원응답의 locator에 run ID와 캡처 또는 단계 위치를 연결한 다음 record로 수집한다. 외부 실행기에는 비식별화한 자료를 전달한다.

기획 자료의 완성도에 맞춘 중립 과제는 [Synthetic Personas](https://github.com/outboxlab/synthetic-personas), 기존 대안과 다음 행동을 묻는 방식은 [Personas](https://github.com/ArmanetPierre/personas)를 참고했다. 서비스 경로는 humanish의 공개 스터디 형식과 연동한다.

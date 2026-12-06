# Product Discovery Harness v1.2

한국 소비자와 특정 직군·소규모 사업자의 과업을 조사해 1인 개발자가 검토할 기회를 고릅니다. 초기 근거가 있는 우선 검증 후보와 정식 쇼트리스트를 표시합니다. 각 목록은 최대 두 개이며 적합한 후보가 없으면 0개입니다.

## 빠른 시작

Python 3.10 이상이 설치된 macOS 또는 Linux에서 실행합니다. Python 패키지 설치는 필요 없으며 실제 조사를 시작하려면 Codex 또는 Work에서 웹 도구를 사용할 수 있어야 합니다.

```sh
git clone https://github.com/Product-Discovery-Org/Product_Discovery_Harness.git
cd Product_Discovery_Harness
cp -n config/founder.json config/founder.local.json
```

`config/founder.local.json`에 익숙한 분야와 실제로 접근할 수 있는 고객층을 적습니다. 시간과 지출 한도가 미정이면 `null`로 둡니다. 자동 탐색의 기본 예산은 3라운드, 라운드당 5~8개 후보, 전체 최대 24개입니다. 검색 호출과 실행 예산은 설정에서 조정할 수 있습니다. [예산 설정](config/discovery.json)

### 자동 탐색

Codex 또는 Work에서 저장소를 열고 다음과 같이 요청합니다.

> AGENTS.md를 읽고 korea-b2c 실행 ID로 PDH 자동 탐색을 시작해. 국내 경쟁사와 고객 근거를 확인하고, 기준을 충족한 후보만 최대 두 개 보고해.

에이전트가 중간 시장을 선별하고 조사합니다. 새 세션에서는 같은 실행 ID를 지정해 이어서 진행하도록 요청합니다. Work에서 스킬이 자동으로 발견되지 않으면 문서에 명시된 경로를 직접 사용합니다. [에이전트 실행 규칙](AGENTS.md)

### 특정 시장만 조사하거나 실행 상태 확인

아래 명령은 저장소 루트에서 실행합니다.

```sh
python3 scripts/pdh.py init job-case --mode manual
python3 scripts/pdh.py queries '취업 관리'
python3 scripts/pdh.py next job-case
python3 scripts/pdh.py view job-case
```

그다음 에이전트에 “job-case 실행에서 취업 관리 시장을 등록하고 국내 경쟁사 조사부터 진행해”라고 요청합니다. `queries`는 초기 검색 계획을 출력합니다. 수동 모드의 시장 선택은 사용자가 명시적으로 승인합니다. 조사 종료 후에는 다음 명령으로 실행을 재검사하고 보고서를 파일로 저장합니다.

```sh
python3 scripts/pdh.py check job-case
python3 scripts/pdh.py report job-case --output reports/runs/job-case.md
```

## 조사와 의사결정 흐름

직접 겪은 엑셀·카카오톡·수기 업무가 있으면 그 과업을 먼저 집중 조사합니다. 해외 모델을 참고하고 싶다면 실제 운영 사례에서 출발해 한국 고객이 같은 일을 어떻게 처리하는지 확인합니다. [두 탐색 경로](workflows/discovery-entry.md)

창업자 프로필 → 시장 탐색 → 국내 경쟁사·대체재 조사 → 실제 문제 확인 → 기회 평가 → 근거 감사 → 최종 후보

| 판단 | 필요한 조건 |
|---|---|
| 우선 검증 후보 | 같은 고객군의 국내 문제나 실제 우회 행동 한 건, 확인 경로와 구체화·중단 조건 |
| `SHORTLIST_READY` | 국내 경쟁과 대체 행동, 독립적인 문제 근거, 창업자 적합성, 고객 접근과 저비용 검증 경로 확인 |
| `G3 PASS` | 다섯 Hard Gate 충족과 사용자의 명시적 제품 선택. 이후 정식 기획 가능 |
| `BUILD_READY` | 실제 고객 검증이 사전에 잠근 기준을 충족하고, 중요 가설과 기획 범위가 검증됨 |

Codex가 검색, 원문 확인, 평가를 수행합니다. Python CLI는 조사 기록을 재생하고 단계 순서, 예산, 근거 연결, 승인 범위, 잠긴 실험 기준을 검사합니다. 고객 연락, 실험 실행과 비용 지출, 개발, 배포는 해당 범위의 명시적 승인을 거칩니다. [공통 실행 규칙](workflows/protocol.md) · [상태와 승인 명령](workflows/events.md)

## 페르소나로 기획과 초기 서비스 검토

“이 기획을 페르소나 5명으로 검토해줘” 또는 “이 테스트 URL에서 처음 온 사람이 행사 참여 조건을 찾는 흐름을 검토해줘”라고 요청합니다. 독립 응답에서 기존 대안, 의견이 갈린 조건과 다음 고객 질문을 정리합니다. 서비스에서는 브라우저 행동도 함께 기록합니다. [실행과 재개 방법](workflows/persona-review.md)

## 웹 조사 없이 실행 확인

고정 입력으로 후보가 0개인 실행을 만들어 상태 저장과 보고서 출력을 확인할 수 있습니다. 아래 명령은 임시 상태 디렉터리를 사용합니다.

```sh
demo_dir="$(mktemp -d)"
python3 scripts/pdh.py --state-dir "$demo_dir" init zero-demo
python3 scripts/pdh.py --state-dir "$demo_dir" apply zero-demo tests/fixtures/empty-round.json
python3 scripts/pdh.py --state-dir "$demo_dir" apply zero-demo tests/fixtures/finish-inventory.json
python3 scripts/pdh.py --state-dir "$demo_dir" check zero-demo
python3 scripts/pdh.py --state-dir "$demo_dir" report zero-demo
```

보고서에는 `최종 후보 0개`와 종료 사유 `inventory_exhausted`가 표시됩니다. 전체 검사는 다음과 같이 실행합니다.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s vendor/pdh-v1.0.0/evals -v
python3 -B vendor/pdh-v1.0.0/scripts/validate_bundle.py
```

고정 테스트는 프로그램 동작을 확인합니다. 실제 웹 조사, 시장의 사업성, Work의 스킬 자동 발견은 별도 확인이 필요합니다. [구현 검증 기록](reports/implementation-verification.md) · [테스트 범위](tests/README.md)

## 한 시장 집중 탐색

```sh
python3 scripts/pdh.py init shift-pay --mode focus --market '교대·시급 근로자의 생활비 관리'
python3 scripts/pdh.py next shift-pay
```

집중 모드에서는 같은 시장 안에서 고객 문제, 기존 대안, 반례를 함께 조사합니다. 후속 질문과 검증 기준을 기록하면 보류한 세션도 같은 실행에서 이어갈 수 있습니다. [집중 탐색과 재개 예시](workflows/focus.md) · [큰 시장을 세부 과업으로 나눠 탐색하기](workflows/market-tree.md)

세부 과업을 여러 번 조사했다면 `python3 scripts/pdh.py tree research/raw/market-tree.json`으로 다음 과업과 보류 질문의 조사·승인·실험 상태를 확인합니다. [실행 회고](reports/focus-discovery-retrospective.md)

직접 관찰이 필요한 보류 후보의 문제 검증 카드를 잠근 후 `handoff`로 모집 문안, 인터뷰 질문, 승인 상태와 판정 기준을 확인합니다. [고객 인터뷰 준비와 결과 기록](workflows/interview-handoff.md)

## 여러 저장소의 개발 작업 관리

공통 개발 절차와 작업 목록은 여기서 관리합니다. 코드를 수정하고 검증할 때는 대상 저장소를 열고 해당 프로젝트의 규칙과 테스트를 사용합니다. 다른 저장소에서도 이곳의 `scripts/dev.py`를 절대 경로로 호출할 수 있습니다.

```sh
python3 scripts/dev.py start alert-settings --repo /path/to/project \
  --goal '알림 수신 설정을 저장한다' --acceptance '설정을 저장하고 새로고침하면 이전 값이 표시된다'
python3 scripts/dev.py list
python3 scripts/dev.py view alert-settings
```

`checkpoint`에 확인한 결과와 다음 행동을 남기면 새 세션에서 이어갈 수 있습니다. PDH에서 이어가는 작업은 `start --from-discovery RUN CANDIDATE`로 개발 승인된 Brief에 연결합니다. [개발 실행 절차와 재개 예시](workflows/development.md)

UI 변경 검토에는 Codex 프로젝트 에이전트 `ux_reviewer`를 사용할 수 있습니다. 화면이나 URL과 사용자의 과업을 주면 모바일·데스크톱에서 확인한 문제, 근거, 수정 제안과 재검증 기준을 정리합니다. [디자인·UX 검토 절차](workflows/ux-review.md) · [오픈소스 후보 비교](reports/ux-review-open-source.md)

## 저장소에서 찾을 수 있는 것

| 경로 | 내용 |
|---|---|
| [AGENTS.md](AGENTS.md) | 스킬 9개와 로드 순서 |
| [state/](state/) | 실행 일지. 후보별 근거·가설 및 실행별 결정·실패 기록은 `pdh.py view`로 조회 |
| [research/](research/), [candidates/](candidates/) | 초기 검색 계획과 상세 후보 기록 위치 |
| [failures/](failures/), [reports/](reports/) | 과거 실패 사례, 검증 기록과 보고서 위치 |
| [vendor/](vendor/) | v1.0 배포 원본, MIT 라이선스, 저작자, 고정 upstream URL·커밋·해시 |

개인화 프로필, 실제 고객 원자료, 실행 일지 및 실행별 보고서 경로는 Git에서 제외됩니다.

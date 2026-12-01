# Product Discovery Harness v1.1

AI를 활용해 한국 B2C에서 1인 개발·운영으로 진입할 만한 사업 아이템을 발굴하고 검증하는 저장소입니다. 조사 실행은 최대 두 개의 사용자 검토 후보를 반환합니다. 조건을 충족하는 후보가 없으면 결과는 0개입니다.

## 실행

Python 3.10 이상과 POSIX 파일 잠금을 제공하는 macOS 또는 Linux에서 실행합니다. 표준 라이브러리만 사용합니다.

```sh
python3 scripts/pdh.py init korea-b2c --mode auto
python3 scripts/pdh.py next korea-b2c
python3 scripts/pdh.py view korea-b2c
```

Codex 또는 Work에서 저장소를 연 후 “PDH 자동 탐색을 시작해”라고 요청하면 [AGENTS.md](AGENTS.md)의 순서에 따라 에이전트가 스킬을 읽고, 웹 도구로 조사하며, CLI에 결과를 기록합니다. 자동 모드에서는 에이전트가 중간 시장을 고릅니다. 개별 시장을 볼 때는 `--mode manual`로 시작하고 `/compete` 등 개별 스킬을 요청합니다. 이 별칭은 에이전트 요청 문구입니다.

```sh
# 취업 관리 케이스의 초기 검색 계획만 출력
python3 scripts/pdh.py queries '취업 관리'

# 0개 결과 재현. 아래 명령의 zero-demo는 새 실행 ID로 사용
python3 scripts/pdh.py init zero-demo
python3 scripts/pdh.py apply zero-demo tests/fixtures/empty-round.json
python3 scripts/pdh.py apply zero-demo tests/fixtures/finish-inventory.json
python3 scripts/pdh.py check zero-demo
python3 scripts/pdh.py report zero-demo --output reports/runs/zero-demo.md

python3 -B -m unittest discover -s tests -v
python3 -B vendor/pdh-v1.0.0/scripts/validate_bundle.py
```

[공통 실행 규칙](workflows/protocol.md)과 [상태·이벤트 계약](workflows/events.md)에 단계, 예산, JSON 예시 위치와 명시적 승인 명령이 있습니다. [공용 창업자 설정](config/founder.json)을 `config/founder.local.json`으로 복사해 경험 영역과 실제 접근 경로를 추가합니다. 실행 예산은 [설정 파일](config/discovery.json)에서 변경하거나 `init --budget`으로 지정합니다.

## 단계와 책임

창업자 프로필 → Scanner → Competitor Hunter → Miner → Evaluator → Auditor → Shortlist Gate. Python 엔진은 일지 재생, 예산 및 전이 검사, 승인 등록, 0~2개 보고서 생성을 실제 수행합니다. 에이전트는 검색, 원문 확인, 근거 해석 및 이벤트 작성에 웹 도구를 사용합니다. CLI 자체에서 AI 호출이나 웹 조사가 시작되지는 않습니다.

`SHORTLIST_READY`는 사용자 검토 후보입니다. G3 PASS에는 다섯 Hard Gate와 사용자의 제품 선택이 필요합니다. 실제 유효한 고객 결과가 사전 기준을 충족하면 `BUILD_READY`를 기록할 수 있습니다. 실제 대외 연락, 실험, 개발 및 배포에는 승인된 범위가 필요합니다.

## 저장소 안내

- `.agents/skills/`에 스킬 9개와 기존 절차의 로드 경로를 둡니다.
- `state/`에 실행 이벤트와 Evidence Ledger, Assumption Backlog, Decision Log, Failure Log가 쌓입니다. 실제 실행 기록은 기본적으로 로컬에 보관합니다.
- `research/`, `candidates/`, `failures/`, `reports/`에서 검색 계획, 시장 상세 기록, 재현 사례, 산출물을 찾을 수 있습니다.
- `vendor/pdh-v1.0.0/`에 배포 원본의 스킬 7개, 라이선스, 저작자, 고정 upstream URL·커밋·해시를 보존합니다. [이전 기록](vendor/README.md)을 참고하세요.

고정 회귀 테스트는 단계 통제와 근거 구조를 검사합니다. 실제 웹 호출, 독립 에이전트와 외부 승인 시스템 연동은 이번 구현 검증 범위 밖입니다. 검사 통과는 해당 시장의 사업성을 입증하지 않습니다.

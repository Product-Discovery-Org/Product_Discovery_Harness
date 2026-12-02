# 개발 실행 절차

공통 절차와 개발 작업 일지는 이 하네스 저장소에 둔다. 프로젝트의 `AGENTS.md`, 빌드·테스트 명령, 코드와 설계 문서는 대상 저장소의 해당 위치에서 읽는다. AI는 대상 저장소나 해당 작업의 Git worktree를 열어 이 자료와 변경 내역을 함께 확인한다. 대상 저장소에서도 하네스 CLI를 절대 경로로 호출할 수 있다.

## 시작과 재개

아래 예시에서는 `dev_cli`를 하네스 저장소의 `scripts/dev.py` 절대 경로로 지정하고, 터미널은 작업할 Git worktree에서 연다.

```sh
dev_cli=/path/to/product-discovery-harness/scripts/dev.py
python3 "$dev_cli" start alert-settings --repo . \
  --goal '알림 수신 설정을 저장한다' \
  --acceptance '설정을 저장하고 새로고침하면 이전 값이 표시된다'
python3 "$dev_cli" list
python3 "$dev_cli" view alert-settings
```

1. 시작할 때 사용자가 요청한 목표와 관찰 가능한 완료 기준을 기록한다. 기준이 여러 개면 `--acceptance`를 반복한다. 별도 브랜치나 worktree에서 진행할 작업은 해당 작업 트리에서 등록한다.
2. 재개할 때 `view`로 목표, 완료 기준, 기존 검증과 다음 행동을 확인한다. `repo`는 실제 작업 트리 경로다. 시작 시점의 `baseline`, 최근 체크포인트, 현재 `workspace`의 브랜치·커밋·미커밋 변경 여부를 비교한다. 예상과 다르면 대상 저장소에서 `git status`와 diff를 확인하고 사용자 변경을 보존한다. 작업 경로에 접근할 수 없어도 목록과 기존 일지를 조회할 수 있다.
3. 작업 트리에서 해당 경로의 `AGENTS.md`와 프로젝트 문서를 읽고 기존 동작을 확인한다. 요청 범위에서 구현한 다음 프로젝트에 맞는 검증을 실행하고 최종 diff를 확인한다. 사용자 경로를 확인하는 기능이라면 실제로 동작하는 진입점에서 검증한다. 디자인과 사용성 검토를 요청받았다면 [디자인·UX 검토](ux-review.md) 절차를 사용한다.
4. 세션을 끝내거나 다른 작업으로 넘어갈 때 `checkpoint`에 변경 내용, 실행한 검사와 결과, 다음 행동을 기록한다. 진행이 막혔다면 `--status blocked`를 사용하고 `--next`에 재개에 필요한 행동을 적는다. 완료는 완료 기준을 확인한 뒤 `--status complete`로 기록한다. `--verification`은 검증 결과를 저장하는 옵션이며 검사를 실행하는 명령은 아니다.

```sh
python3 "$dev_cli" checkpoint alert-settings --note '저장 API와 화면을 연결함' \
  --verification '저장 API 통합 테스트 3개 통과' --next '브라우저에서 새로고침 후 값 확인'
python3 "$dev_cli" checkpoint alert-settings --status complete --note '완료 기준 확인' \
  --verification '설정을 바꾸고 새로고침한 뒤 저장된 값 확인'
```

작업 ID는 이 하네스 안에서 고유하다. 일지는 `state/development/` 아래 로컬 파일에 보관하며 Git에서 제외한다. 다른 세션은 같은 하네스와 작업 트리에 접근할 수 있을 때 이 기록으로 이어갈 수 있다. 기본 경로 밖의 일지를 쓸 때는 `--state-dir`를 모든 명령에 동일하게 지정한다.

## 커밋과 PR 제출

이 저장소에서 커밋하기 전에 포함할 변경과 검증 결과를 확인한다. [저장소 작성 규칙](../AGENTS.md#커밋과-pr)에 따라 버그 수정은 `fix : 잘못된 상태 표시 수정`, 기능 추가는 `feat : 개발 작업 등록 기능 추가`처럼 적는다. 콜론 앞뒤에 공백을 하나씩 둔다. 커밋 본문을 작성할 때는 변경 이유를 한국어로 설명한다.

기능 PR 제목은 `[FEAT] 개발 작업 등록 기능 추가`처럼 작성한다. PR을 열기 전에 대상 브랜치와 diff를 확인하고, 본문에 변경 이유와 실제 검증 결과를 한국어로 적는다.

## PDH에서 개발로 넘기기

PDH 검증에서 넘어오는 작업은 [기존 개발 승인 절차](events.md#승인-범위)를 따른다. `start`에 `--from-discovery RUN CANDIDATE`를 추가하면 해당 실행 일지를 재생해 `BUILD_READY`와 현재 Brief 버전의 개발 승인 기록을 확인한다. 작업에는 실행 ID, 후보 ID, Brief 위치와 digest가 기록된다. 작업 전 `pdh.py view RUN --candidate CANDIDATE`로 Brief와 승인 범위를 읽고 목표와 완료 기준을 맞춘다. 재개 시 Brief가 바뀌었다면 현재 승인 범위부터 다시 확인한다.

이미 운영 중인 프로젝트의 기능 개발이나 버그 수정은 일반 개발 작업으로 등록할 수 있다. 실제 배포를 요청받으면 대상 프로젝트의 배포 절차와 해당 범위의 승인에 따라 별도로 진행한다.

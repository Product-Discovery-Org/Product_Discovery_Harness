# 실행 상태

`pdh.py init`은 실행별 JSON 일지를 여기에 만듭니다. 실제 고객 근거와 승인 기록이 들어갈 수 있어 Git에서 제외합니다. `pdh.py view RUN --candidate ID`에서 후보의 Evidence Ledger와 Assumption Backlog를 확인합니다. 실행 단위 Decision Log와 Failure Log는 `pdh.py view RUN`에서 확인합니다.

`dev.py start`는 `state/development/`에 개발 작업별 일지를 만듭니다. 이 디렉터리도 Git에서 제외됩니다. `dev.py list`로 여러 저장소의 작업을 보고, `dev.py view TASK`로 작업 경로와 진행 기록을 확인합니다.

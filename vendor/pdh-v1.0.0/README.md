# Product Discovery Harness v1.0.0
한국 B2C · 1인 개발 · 근거 중심 제품 발굴/검증. Orchestrator 1개 + 실행 단계 6개, 4개 기록, 근거 등급 E0–E5, human gates와 anti-loop 규칙을 유지한다.

## 사용
설치 후 새 대화에서 @ 메뉴로 discovery-orchestrator를 선택하고 `PDH /new` 또는 `PDH /status`를 요청한다. /scan → /mine → /evaluate → /plan → /validate → 실제 실험 → /decide. 기존 아이디어는 /mine부터 가능하나 근거 gate는 면제되지 않는다. /evidence /assumptions /history /retro로 기록을 확인한다. 이 문자열은 대화용 alias이며 host에 네이티브 slash command를 등록하지 않는다.

웹 조사 기능은 실행 세션의 도구를 사용한다. 접근 불가능하면 근거 부족으로 멈춘다. 별도 MCP, API key, hook, agent는 없다. 일반 ChatGPT에서 Python/로컬 파일 접근 없이도 절차를 적용할 수 있다. 이때 checkpoint를 대화에 출력하고 새 대화에 전달해야 한다. 자동 영구 저장이나 강제 차단을 보장하지 않는다.

## 내용
- skills/: 실제 설치 진입점 7개, 각 Trigger/Input/Procedure/Constraints/Output/Gate/Stop 명시
- references/protocol.md: 공통 상태와 gate
- references/upstream/: MIT 원본 13개 + 원본 LICENSE 2개
- references/source-lock.json / selection.md: 원본 URL, 고정 커밋, SHA-256, 선별/제외/변경 이유
- scripts/: 선택적 로컬 상태/패키지 검사
- evals/: 합성 데이터로만 수행하는 실패/정상 사례 검증. 실제 시장 검증 결과 아님

## 설치 및 검증 범위
현재 이 산출물은 패키지다. 계정에 설치되었다는 뜻이 아니다. 배포 루트의 INSTALL.md 및 VALIDATION.md를 읽는다. OpenAI portable plugin.json + .codex-plugin fallback을 제공하며 .claude-plugin은 별도 호환용이다. `.plugin`은 Claude 계열 전달용 ZIP 확장자이며 일반 ChatGPT에서 그 파일을 열면 설치된다고 보장하지 않는다. ChatGPT용 배포본은 marketplace가 포함된 ZIP을 사용한다.

## 라이선스
MIT. 원본 copyright/permission은 references/upstream의 LICENSE에 보존했다. Dean Peters 자료는 비교 기록/링크만 포함하고 원문, 번역, template, 예시는 배포하지 않는다. THIRD_PARTY_NOTICES.md 참조.

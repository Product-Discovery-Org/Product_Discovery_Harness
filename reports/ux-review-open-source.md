# 디자인·UX 리뷰 오픈소스 비교

2026년 12월 2일 공개 저장소의 설명과 라이선스를 확인했다. 비교 과업은 DAYRAVE처럼 실행 중인 웹 서비스를 모바일과 데스크톱에서 검토하고, 화면과 코드로 수정 근거를 남기는 일이다.

| 후보 | 라이선스 | 실제 범위와 활용 판단 |
| --- | --- | --- |
| [Humbleteam Design Review](https://github.com/humbleteam/design-review) | MIT | 스크린샷, URL, HTML을 받고 개선 제안과 근거를 붙인다. 도입 후보 중 과업에 가장 가깝다. 하네스에는 문제 수를 제한하고 근거를 요구하는 방식을 적용했다. |
| [UX Audit Skill](https://github.com/EliaAlberti/ux-audit-skill) | MIT | 스크린샷 중심 휴리스틱 평가. 조작이나 키보드 접근성을 화면 이미지에서 단정할 수 없는 경우를 명시한다. 실행 화면을 열 수 없을 때 참고할 만하다. |
| [Impeccable](https://github.com/pbakaus/impeccable) | Apache-2.0 | 레이아웃, 타이포그래피와 시각적 완성도를 평가하고 개선하는 스킬 모음. 디자인 방향이나 여러 변안을 다루는 작업에 적합하다. |
| [Vercel Web Interface Guidelines](https://github.com/vercel-labs/web-interface-guidelines) | MIT | 접근성, 폼, 인터랙션 등 웹 코드의 검토 기준을 제공한다. 에이전트 스킬은 기준을 특정 커밋으로 고정하고 파일과 줄 단위 결과를 반환한다. 브라우저 결과와 코드 원인을 연결할 때 참고한다. [스킬 원문](https://github.com/vercel-labs/agent-skills/tree/main/skills/web-design-guidelines) |
| [Playwright MCP](https://github.com/microsoft/playwright-mcp) | Apache-2.0 | 브라우저에서 화면 상태와 상호작용을 확인하는 도구. 기존 브라우저 도구로 재현하기 어려운 반복 검토에 붙일 수 있다. |
| [axe-core](https://github.com/dequelabs/axe-core) | MPL-2.0 | 렌더링된 웹 화면에서 자동화할 수 있는 접근성 규칙을 검사한다. 프로젝트에 검사가 있다면 규칙과 실행한 화면을 기록한다. |
| [Design Harness](https://github.com/ictechgy/design-harness) | Apache-2.0 | 로컬 URL에서 모바일·데스크톱 캡처와 검사 보고서를 생성한다. 저장소가 보관 상태여서 실행 흐름을 참고하는 데 그쳤다. |

## 채택안

Codex 프로젝트에 `ux_reviewer`를 두고, 리뷰 절차를 [개발 하네스 문서](../workflows/ux-review.md)에 연결한다. 공개 후보를 참고해 자체 지침을 작성하고 개발 일지와 연결했다. 기본 실행은 세션의 브라우저와 저장소에 이미 마련된 검증 도구를 사용한다. 화면에서 직접 재현한 문제의 영향과 재검증 조건을 남기고, 시각적 판단과 사용자 행동에 관한 가설을 구분한다.

# 원본 선별 비교와 변경 기록
확인일: 2026-12-01. 세 저장소의 최신 조회 커밋을 고정한 뒤 실제 SKILL.md를 읽었다. 인기/별점은 품질 근거로 사용하지 않았다. 원본별 고정 링크와 해시는 source-lock.json 참조.

| 원본 | 조사 깊이·실행/출력·검증 기준 | 한계/중복 | 결정 및 연결 단계 |
|---|---|---|---|
| Forjd problem-inventory | 고객/상황/대체수단/접근성 inventory, evidence packet seed | founder/확장/why-now, 점수는 B2C 필수 요건 아님 | 채택: market-scanner 문제 arena 절차. 점수는 별도 rubric으로 교체 |
| Forjd problem-ledger | 관찰→사용자/상황/비용→검증가능 문제 문장, Unknown 명시 | startup-shaped 스크린은 소형 제품에 과도 | 채택: pain-point-miner 원본 ledger/문제 정제 |
| Forjd problem-grilling | 약한 가설·대체수단·접근성·분배·검증 질문 | 반복 창업자 평가/추가 기능 유발 가능 | 조건부 채택: evaluator에서 동일 근거 1회만 |
| Forjd validation-test-designer | 최저비용 test, 과거 행동 질문, 사전 success/failure/kill criteria | 한국 모집 경로/표본 타당성/중단 상태 부족 | 채택: validation-designer 기본 실행 절차, G5와 결과 대기 추가 |
| Forjd interview-synthesis | 원자료별 강/혼합/약/잡음, 모순, 가설별 판정 | 직접 고객·행동별 claim 범위 명시 필요 | 채택: decision-gate 결과 정규화, E0–E5 연결 |
| Forjd v1-feasibility | 실제 검증 없으면 Not build-ready, scope cutter, 소규모 수동 MVP | 확장/why-now 필수 조건과 고정 2–4주 계획 | 채택: decision-gate에서만 build scope. 선택한 개발 기간 존중, 확장 필수 제외 |
| Huryn competitor-analysis | 실제 경쟁자·기능/차별/강약 비교의 구조 | 독립 source verification/날짜/편향 보완 필요 | 채택: scanner 현재 대체수단 비교. 이후 전략·판매·기능 도출 부분 보류 |
| Huryn identify-assumptions-new | 8종 위험을 PM/디자인/엔지니어 관점으로 식별 | 가설을 사실로 오인할 수 있음 | 채택: evaluator, E0 및 backlog 연결, solo에 맞춘 team 해석 |
| Huryn prioritize-assumptions | impact×risk 분류, 행동 실험/threshold | ICE/Confidence 척도 혼용, low risk→구현 branch가 G6와 충돌 | 채택: 비교와 실험 연결만. 자동 구현/폐기 및 근거 없는 수치 금지 |
| Huryn opportunity-solution-tree | outcome→opportunity→solution→experiment | weekly update/반복 탐색, 3–7 문제×3+해결책은 범위 확대 | 채택: planner에서 선택 문제 1개와 대안 ≤3. 주간 루프 제외 |
| Huryn brainstorm-experiments-new | XYZ 가설, 2–3 pretotype 대안, metric/threshold | waitlist와 pre-order 묶음은 결제 근거 혼동 | 채택: validation-designer, 가입·결제·리텐션 별도 판정 |
| Huryn interview-script | 과거 행동 중심 JTBD, opening→탐색→정리, note template | 미래/마법봉 질문은 수요 검증 부적합, 실명 template | 조건부 채택: 인터뷰 테스트에 사용. 가상 반응 금지, 참여자 ID 사용 |
| Huryn summarize-interview | transcript→현재 해법·좋은 점·불편·action item | 표본 독립성/출처 위치/편향 별도 필요 | 조건부 채택: miner 실제 인터뷰 노트에만 |
| Dean market-landscape-scan | segment/player/substitute/whitespace, 인용·반대 해석 | autonomous-investigation 의존, 고정 후속 옵션 | 비교만, 원문/번역/템플릿 재사용 제외 |
| Dean voice-of-customer-miner | 리뷰/포럼 편향, 빈도와 출처·전환 계기 | 공개 음성은 대표 표본 아님, 별도 protocol 의존 | 비교만. 수집 절차는 사용자 v1.0 + MIT ledger로 독립 작성 |
| Dean competitive-research-snapshot | source/confidence, 고정 비교 schema | sales/battlecard 흐름은 범위 밖 | 비교만. MIT competitor-analysis 선택 |
| Dean discovery-process | 프레이밍→연구→종합→검증→결정 | 3–4주/포화 기반 반복; v1 시간예산·anti-loop와 충돌 | 재사용 제외, PDH orchestrator 독립 구현 |
| Dean pol-probe | 위험별 경량 prototype과 폐기 계획 | synthetic simulation은 실제 고객 증거가 아님 | 재사용 제외, MIT validation + 사용자 prototype 예외 적용 |

## 원본/참조 파일 의존성 확인
Forjd의 여섯 Skill은 자체 본문에 template을 포함하며 내부 이름 호출은 adapter routing으로 대체했다. Huryn의 prioritize-assumptions는 별도 prioritization-frameworks Skill을 언급하지만 해당 수식/외부 Skill은 실행 의존성에서 제외한다. Further Reading의 유료 강의/외부 글은 읽거나 복제할 필요가 없다.

Dean의 autonomous-investigation, intelligence-collection-disciplines, market-landscape-scan/examples/sample.md, voice-of-customer-miner/examples/sample.md도 확인했다. 예시는 허구라고 명시되어 있어 시장 근거에 사용할 수 없다. 이들 및 template/연관 Skill은 모두 배포 제외한다. 검토한 제한 라이선스 원본을 번역·문장 치환해 MIT라고 표시하지 않았다. 독립 작성의 입력은 기존 사용자 계약, MIT 원본 및 일반적인 조사 작업 요건이다. 제한 문서와 기능상 비슷하다는 것만으로 원문 재사용을 주장하지 않는다.

## 보존과 adapter 변경
MIT 원본 13개는 byte-for-byte 보존했다. 본문 내 SKILL.md 명칭은 upstream 이름이며 실행 가능한 top-level Skill 13개가 추가된 것이 아니다. 오케스트레이터가 읽는 실제 진입점은 skills 아래 7개뿐이다. 공통 protocol이 원본의 선택 점수/확장 의무/자동 진행/반복/HTML 기본 조건을 명시적으로 제한한다. HTML은 사용자가 명시적으로 요청할 때만 제공한다.

## 기존 v1.0 보존/해석
7 Skill, 6 단계, 4 기록, E0–E5, hard gates, 10 규칙, 호출 alias, 작업 예산, brief 1–2페이지/흐름1/기능3/가설3, 실험결과 대기, human decision을 보존했다. 캐시의 점수 widget 수치와 기본 선택값은 텍스트로 복원되지 않으므로 가중치는 구현 기본값으로 표시하고 기간/수익모델을 추정하지 않는다. Stage 4 기획과 stage 6 개발 승인은 분리했다. 이전 대화의 설치·메모리 반영 주장은 현재 설치 증거로 취급하지 않았다.

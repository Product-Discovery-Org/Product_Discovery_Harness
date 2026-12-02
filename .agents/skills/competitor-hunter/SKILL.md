---
name: competitor-hunter
description: "한국의 직접 경쟁사, 플랫폼 기능과 수동 대체재를 고객 과업별로 초기에 조사한다."
license: MIT
---

# Competitor Hunter

[공통 규칙](../../../workflows/protocol.md)과 [경쟁 분석 원본](../../../vendor/pdh-v1.0.0/references/upstream/phuryn/competitor-analysis.md)의 Market Scoping, Competitor Identification, Competitive Intelligence 절차를 읽는다. 경쟁사 수 할당 없이 국내 고객 과업의 해결 범위를 조사한다.

1. 후보의 사람·상황·과업을 기준으로 서비스명뿐 아니라 ‘지원 일정 기록’처럼 고객이 실제로 쓰는 검색어를 만든다. 개선 가설이 이미 있다면 그 과업과 기능의 조합도 검색한다.
2. `python3 scripts/pdh.py queries "<시장명>"`으로 알려진 회귀 케이스의 초기 검색어를 받는다. 국내 사이트, 한국 앱스토어, Google Play, 대형 플랫폼 내부 기능, 개인 개발, 커뮤니티 공개 제품, 노션·엑셀·카카오톡 수동 방식, 전문가·오프라인 대안을 검색한다. 원문 접근 실패와 검색 결과 없음을 각각 기록한다. 결과가 적어도 실패한 서비스로 판정하지 않는다.
3. 고객, 과업, 실제 기능, 가격/BM, 출시·업데이트, 리뷰·공개 지표, 불만과 해결 여부, 현재 우위를 기록한다. 공식 페이지·스토어·변경 기록과 고객 경험을 연결한다. 근거 없는 항목은 null. 현 버전에서 과업을 어느 범위까지 해결하는지 판정한다.
4. 국내군과 해외 참고군을 분리한다. 해외 제품은 국내 이용 규모와 접근성의 확인 결과를 기록한다. 국내 대안의 정량 이용 규모를 추정하지 않는다.
5. UX 차이가 판단을 바꿀 수 있으면 [경쟁 서비스의 UX 비교](../../../workflows/discovery-entry.md#경쟁-서비스의-ux-비교)로 같은 과업 한 건을 확인한다. 저장 후 `competition`을 제출하고, 확인한 해결 범위와 남은 마찰을 다음 단계에 전달한다.

## 집중 탐색

집중 모드에서는 [집중 탐색의 경쟁 규칙](../../../workflows/focus.md)에 따라 필수 채널과 주변 채널을 구분한다. 아직 판정을 바꿀 수 있는 직접 경쟁 정보는 critical_unknowns에 남긴다.

# 이전 출처

`pdh-v1.0.0/`는 이전 작업의 `product-discovery-harness-1.0.0.zip`에 있던 플러그인 디렉터리입니다. 일곱 실행 스킬, 공통 프로토콜, 기존 테스트, 라이선스, 제3자 공지와 고정 upstream 원본을 그대로 보존했습니다. 설치된 패치 버전 1.0.1도 별도로 찾아 문서와 기본 검사를 확인했습니다. 새 실행 진입점은 루트 `.agents/skills/`입니다.

재사용된 upstream 원문 13개와 각 저작자의 MIT 라이선스 2개는 source-lock의 SHA-256으로 오프라인 검증할 수 있습니다. 기존 공지에서 비교 전용으로 분류한 Dean Peters 문서는 배포에 포함되어 있지 않습니다.

- [기존 제3자 공지](pdh-v1.0.0/THIRD_PARTY_NOTICES.md)
- [Upstream URL, 커밋, 라이선스 및 SHA-256](pdh-v1.0.0/references/source-lock.json)
- [기존 원본 선별 기록](pdh-v1.0.0/references/selection.md)

v1.0.0 ZIP은 참조를 플러그인 루트의 `references/`에 모아 두었습니다. 새 스킬에 적힌 참조 원문 링크로 해당 파일을 직접 로드합니다.

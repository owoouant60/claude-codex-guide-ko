# Claude Code·Codex 활용 가이드 (한국어)

Claude Code와 OpenAI Codex로 **웹 개발 밖에서도** 무엇을 할 수 있는지, 어떻게 따라 하고, 어떤 환경과 비용이 드는지를 정리한 한국어 가이드 사이트입니다. 글은 직접 실습해 확인한 내용을 바탕으로 쓰고, 공식 출처를 함께 답니다.

**▶ 사이트: https://claude-codex-guide-ko.owoouant60.workers.dev**

> Anthropic·OpenAI와 관계없는 **비공식** 개인 프로젝트입니다. Claude·Claude Code는 Anthropic의 상표이고, Codex는 OpenAI의 상표입니다.

![홈 화면](docs/evidence/step02/real-home-1280-light.jpg)

## 지금 있는 것

- **가이드 44편(공개 42편)**을 8개 분야로 나눴습니다.
  - 소프트웨어 개발
  - 업무 자동화
  - 데이터·연구
  - AI 시스템
  - 공학·하드웨어
  - 인프라
  - 고급 활용
  - 콘텐츠·생산성
- 용어 사전 63개
- 통합 검색(Pagefind)과 분야·도구·난이도 필터
- 라이트·다크 모드
- 패스키 로그인
- 관리자 승인 흐름: 초안 → 검토 → 승인 → 공개. 비공개 초안은 검색 색인에 들어가지 않습니다.
- 배포 전 자동 점검: 비밀 정보 검사, 비공개 문서 노출 검사, 깨진 링크와 렌더링 확인
- 테스트: 단위 테스트 26개 파일, Playwright 브라우저 테스트

**목표:** 128편(분야별 16편). 남은 주제와 작성 기준은 `docs/CONTENT_BACKLOG.md`, `docs/CONTENT_STANDARD.md`에 있습니다.

## 기술 스택

| 영역 | 사용 |
|---|---|
| 사이트 | Astro, React, MDX |
| 검색 | Pagefind |
| 서버·데이터 | Cloudflare Workers, D1 |
| 인증 | WebAuthn 패스키(SimpleWebAuthn) |
| 테스트 | Vitest, Playwright |

## 실행 방법

```powershell
npm install
npm run dev
```

| 명령 | 하는 일 |
|---|---|
| `npm run build` | 정적 사이트와 검색 색인을 만듭니다 |
| `npm test` | 단위 테스트를 실행합니다 |
| `npm run e2e` | 브라우저 테스트를 실행합니다 |
| `npm run check` | 배포 전 점검을 실행합니다 |

배포에는 본인의 Cloudflare 계정과 D1 데이터베이스가 필요합니다. 설정은 `wrangler.jsonc`에 있습니다.

## 만든 방식

AI 코딩 에이전트에게 역할을 나눠 맡긴 프로젝트입니다.

- **직접 한 것:** 요구사항과 설계 결정, 단계별 계획 승인, 글 주제 선정, 실습 결과 확인, 공개 승인
- **AI에게 맡긴 것:** 구현과 글 초안. Claude Code와 Codex가 나눠 맡았고, 한 도구가 만든 결과를 다른 도구가 교차 검토했습니다.
- **참고 문서:** 작업 규칙은 `AGENTS.md`, `CLAUDE.md`, `docs/AGENT_CORE.md`에 있습니다. 처음 AI에게 준 개발 지침 패키지는 `docs/개발_지침_패키지.md`에 있습니다.

## 라이선스

- 코드: [MIT](LICENSE). `src/content/` 밖의 파일에 적용됩니다.
- 가이드 글과 용어 사전(`src/content/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ko)
  - 글을 옮기거나 고쳐 쓸 때는 출처(이 사이트 주소)를 밝혀 주세요.

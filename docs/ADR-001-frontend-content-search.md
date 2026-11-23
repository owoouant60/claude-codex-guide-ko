# ADR-001 프론트엔드·콘텐츠·검색 스택

- 상태: **채택 (2026-11-23 사용자 승인 + POC 확인, §7)**
- 작성일: 2026-11-23
- 근거: `docs/SOURCES.md` (확인일 2026-11-23)
- 관련: `docs/ARCHITECTURE.md`, `docs/ADR-002-hosting-auth-data-publishing.md`

## 1. 맥락
- 정적 중심 콘텐츠: 128개 MDX 가이드, 엄격한 frontmatter 스키마(`docs/CONTENT_STANDARD.md`), 상태별 빌드 제외.
- 상호작용: 검색·동적 필터, 프롬프트 생성기, 코드 실습, 테마 3상태, 정보 밀도 3단계, 회원·관리자 UI.
- 제약: 월 0원 목표, Windows PowerShell 개발, WCAG 2.2 AA, 한국어 검색 품질.
- 회원·관리자 기능은 어떤 후보든 별도 백엔드(ADR-002)가 필요하다. 따라서 비교의 중심은 **콘텐츠 모델·검색·상호작용·정적 산출물 품질**이다.

## 2. 평가 기준과 점수
점수는 1~5점이며 `docs/SOURCES.md`의 확인 사실과 일반적 구조 특성에 근거한 **평가자 판단**이다. POC 결과로 수정할 수 있다.

| 기준 | 가중치 | Astro 7 + React Islands + MDX + Pagefind | Next.js 16 정적 내보내기 | Docusaurus 3.10 |
|---|---:|---:|---:|---:|
| SEO·정적 성능 (기본 JS 최소화) | 10 | 5 | 4 | 4 |
| 콘텐츠 스키마·128개 관리 (Zod, 상태 필터) | 15 | 5 | 3 | 4 |
| 검색 (한국어·커스텀 필터·0원) | 12 | 5 | 4 | 3 |
| 상호작용 (생성기·실습·필터) | 10 | 4 | 5 | 3 |
| 관리자·공개 파이프라인 적합성 | 8 | 3 | 3 | 2 |
| 회원/DB 연동 용이성 | 8 | 4 | 4 | 3 |
| 0원 운영·정적 배포 | 12 | 5 | 4 | 5 |
| Windows 개발 | 5 | 4 | 4 | 4 |
| 접근성 기반 | 8 | 4 | 4 | 4 |
| 확장성 (추후 SSR·API) | 7 | 4 | 4 | 3 |
| 학습·유지 난이도 | 5 | 4 | 3 | 4 |
| **가중 평균 (5점 만점)** | 100 | **4.41** | **3.82** | **3.59** |

### 점수 근거 요약
- **Astro:** 콘텐츠 컬렉션이 Zod 스키마 검증과 `glob()` MDX 로더를 공식 제공한다. 상태 필터링을 스키마 한 곳에서 강제할 수 있다. Pagefind는 빌드 산출물(`dist`)을 인덱싱하므로 '배포되는 페이지만 검색된다'는 경계가 자연스럽다. 상호작용은 React 아일랜드로 필요한 곳에만 넣는다. 관리자처럼 상태가 많은 화면은 React 비중이 커지므로 3점으로 매겼다.
- **Next.js 정적 내보내기:** React 생태계와 상호작용은 가장 강하다. 그러나 `output: 'export'`에서는 Server Actions, ISR, cookies, redirects/headers, 기본 이미지 최적화 등을 쓸 수 없다. MDX 스키마 검증은 외부 라이브러리 조합이 필요하다.
- **Docusaurus:** 문서 사이트에는 빠르다. 하지만 공식 1급 검색은 Algolia DocSearch뿐이고(외부 서비스 가입 필요), 로컬 검색은 커뮤니티 플러그인이다. SaaS형 홈, 학습 로드맵, 관리자 화면은 테마 바깥의 맞춤 개발량이 크다.

## 3. 결정 (제안)
**1안: Astro 7 + TypeScript + MDX 콘텐츠 컬렉션 + React 아일랜드 + Pagefind + Tailwind CSS 디자인 토큰.**

- Starlight는 기본 Pagefind 연동과 한국어 UI가 있지만 **채택하지 않는다**. 정보 밀도 3단계, SaaS형 홈, 로드맵·관리자 UI를 하나의 디자인 토큰으로 통일해야 하는데, Starlight 테마 위에서 이를 맞추면 이중 구현이 생긴다. 접근성 패턴과 검색 UI는 참고한다.
- 대체 2안: Next.js 16 정적 내보내기 + Velite 등 MDX 스키마 도구 + Pagefind. Astro POC가 실패할 때 쓴다.
- 대체 3안: Docusaurus + 커뮤니티 로컬 검색. 일정이 크게 부족할 때 문서 영역에 한정해 쓴다.

## 4. 구현 원칙
- 콘텐츠 원본: `src/content/guides/<category>/<id>-<slug>.mdx`. 스키마: `src/content.config.ts`(Zod)에 `docs/CONTENT_STANDARD.md` 필드를 그대로 반영한다.
- 빌드 포함 규칙: 프로덕션 빌드는 `editorial_status === 'published'`만 포함한다. 로컬 개발 서버에서는 전체를 보여 주되 상태 배너를 강제로 표시한다(정의는 ADR-002 §4).
- 검색: 빌드 후 `pagefind --site dist`로 인덱싱한다. 필터는 `data-pagefind-filter`(도구·분야·난이도·지원 상태·OS·비용·실습 여부)로 넣는다. `<html lang="ko">`.
- 빌드 후 검사 스크립트: `dist`, `pagefind` 인덱스, `sitemap`에 비공개 상태 문서가 0건인지 확인한다. 1건이라도 있으면 빌드를 실패시킨다.
- 패키지 관리자: Node 기본 npm + `package-lock.json`(재현성). 버전은 설치 시점에 `npm view`로 확인하고 고정한다.

## 5. POC로 확인한 뒤 확정할 항목 (STEP 02 첫 작업)
1. Windows에서 Astro 7 + React + MDX 빌드가 되는지. **현재 저장소 경로에 한글과 공백이 있다**(`AI 활용 방법`). 경로 문제가 생기면 `C:\dev\claude-codex-guide` 같은 ASCII 경로로 옮기는 방안을 보고한다.
2. Pagefind 한국어 검색 품질: 30개 질의 테스트셋을 만든다. 조사가 붙은 형태('검색은', '검색을'), 영문 용어('hooks', 'MCP'), 혼합 질의를 포함한다. 상위 5개 결과의 재현율을 측정한다. 부족하면 frontmatter `search_aliases`(동의어·영문 표기)를 인덱싱하는 보완책을 검증한다.
3. 상태 필터: 더미 문서 상태를 섞어 비공개 문서가 산출물에 0건인지 확인한다.
4. 커스텀 필터 7종이 조합 필터로 동작하는지 확인한다.
5. 더미 128개 문서로 빌드 시간과 산출 파일 수를 잰다(Cloudflare 파일 20,000개·25 MiB 제한 대비).

## 6. 결과와 영향
- 장점: 정적 산출물만으로 읽기·검색·실습·템플릿 생성이 서버 없이 동작한다. 0원 운영과 장애 격리에 유리하다.
- 단점: 회원·관리자 기능은 클라이언트 + 외부 백엔드 조합이므로 보안 검증 부담이 백엔드(RLS·서버 함수)로 집중된다.
- 재검토 조건: POC 1·2번이 실패하거나 Astro 주요 버전 변경으로 콘텐츠 컬렉션 API가 바뀌는 경우.

## 7. POC 결과 (2026-11-23, 브랜치 `feature/step02-prototype`)
환경: Windows 11, Node.js 26.13.1, npm 11.20.0, astro 7.4.13, @astrojs/react 7.1.9, @astrojs/mdx 8.1.6, pagefind 1.6.0, tailwindcss 4.3.5, typescript 6.0.3 (`@astrojs/check` 0.9.12가 TS 5·6만 지원하므로 7 미사용). 픽스처는 `CONTENT_BACKLOG.md` 128개 제목으로 만든 **가짜 문서**(published 120 / 비공개 8)이며 커밋하지 않는다.

| # | 확인 항목 | 결과 | 증거(재현 명령) |
|---|---|---|---|
| 1 | 한글·공백 경로에서 빌드 | **통과.** 121페이지, `astro build` 약 4~12초, 전체 파이프라인 약 10~22초 | `npm run poc:fixtures` 후 `GUIDES_DIR=./poc/fixtures/guides npm run build` |
| 2 | 한국어 검색 품질 | **통과(픽스처 기준).** 35개 질의 recall@5 35/35, top-1 34/35, 비공개 토큰 0건. 조사 결합('오차를', '회귀분석은'), 띄어쓰기 없는 질의('이름변경'), 영문 용어, 관련 용어 모두 검색됨 | `node scripts/poc/search-eval.mjs` → `poc/search-eval.json` |
| 2-a | 발견: 가운뎃점(·, ・) 결합어 | Pagefind가 `·` 뒤를 단어 경계로 보지 않아 'CSV·Excel'의 'Excel', '이력서·포트폴리오'의 '포트폴리오'가 **검색되지 않음**. ZWSP 삽입도 효과 없음. 공백·쉼표·슬래시는 정상 | `node scripts/poc/separator-test.mjs` |
| 2-b | 대응 | CLI 대신 `scripts/build-search-index.mjs`(Pagefind Node API)로 인덱싱하며 **인덱싱할 때만** `·` 뒤에 공백 삽입. 화면 표시는 그대로 | 대응 후 '분할', '포트폴리오 관리' 검색 성공 |
| 3 | 비공개 문서 노출 0건 | **통과.** 페이지·사이트맵·검색 인덱스 모두 0건. 음성 테스트(초안 페이지를 dist에 강제 삽입) 시 검사가 **실패로 잡아냄** | `node scripts/verify-build.mjs` |
| 4 | 커스텀 필터 | **통과.** 8종(category, level, tool, support_claude-code, support_codex, hands_on, paid, os). 필터 단독·조합 조회 정상 | search-eval 출력 |
| 4-a | 발견: 인라인 다중 필터 | `data-pagefind-filter="a:x, b:y"`는 하나의 값으로 합쳐짐 → 요소 하나에 필터 하나(중첩 span)로 변경 | `poc/search-eval.json`의 filters |
| 5 | 규모 | 128개 기준 dist 파일 267개(Cloudflare 한도 20,000의 1.3%) | verify 출력 |
| 6 | 스키마 강제 | **통과.** 잘못된 문서 1개로 10개 규칙(ID-분야 불일치, 도구 지원 누락, 예시 URL, `javascript:` URL, passed 증거 없음, 공개 필수 필드 5종) 모두 빌드 실패 | `GUIDES_DIR=./poc/bad npx astro build` |
| 7 | 타입 검사 | `astro check` 0 errors / 0 warnings / 0 hints | `npx astro check` |
| 8 | 반응형·테마 | 360px·1280px × 라이트·다크 모두 가로 넘침 0px | `node scripts/poc/screenshot.mjs` |

**한계:** 검색 측정은 짧은 가짜 문서(인덱스 단어 706개) 기준이다. 실제 문서는 길고 경쟁 결과가 많으므로 STEP 04에서 실제 8개 대표 문서로 다시 측정한다.

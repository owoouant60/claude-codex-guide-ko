# Cloudflare 대시보드 공개 안내

> 작성 2026-11-25 · 결정 근거 `docs/ADR-002-hosting-auth-data-publishing.md` §1-0 (공식 문서 확인일 2026-11-25)
> **이 문서는 준비물이다. 배포·계정 로그인·계정 생성은 사용자가 직접 한다.** 개발 담당은 배포하지 않았다.
> 비밀 키(API 토큰·Supabase 키 등)는 이 과정 어디에도 넣지 않는다. 정적 사이트라 Cloudflare에 넣을 환경 변수도 없다.

## 0. 어떤 방식인가
| | B안 — 직접 업로드 (**지금 가능**) | A안 — Git 연동 (나중) |
|---|---|---|
| 필요한 것 | Cloudflare 계정, 이 PC에서 빌드한 `dist` 폴더 | GitHub **비공개 저장소**(아직 없음, 사용자 승인 필요) |
| 빌드 위치 | 이 PC(Node 26.13.1) — `npm run build:deploy` | Cloudflare 빌드 서버(Node 22·24, 26은 목록에 없음) |
| 한도 | 끌어다 놓기는 **파일 1,000개**·파일당 25 MiB (지금 `dist` 약 65개) | 파일 20,000개, 빌드 월 500회(Pages) 또는 3,000분(Workers Builds) |
| 주의 | 이 방식으로 만든 Pages 프로젝트는 **나중에 Git 연동으로 바꿀 수 없다** → A안으로 갈 때 새 프로젝트를 만들고 도메인을 옮긴다 | 비공개 저장소 연결 가능 여부는 연결 때 확인(문서에서 확인 못 함) |

## 1. B안: 직접 업로드 단계

### 1-1. 프로젝트 이름과 주소 정하기 (먼저)
1. 프로젝트 이름을 정한다(영문 소문자·숫자·하이픈 권장). 기본 주소는 `https://<프로젝트 이름>.pages.dev`가 된다.
2. 이름이 이미 쓰이고 있으면 주소가 달라질 수 있다 → **프로젝트를 만든 뒤 대시보드에 표시된 실제 `*.pages.dev` 주소를 확인**하고, 그 주소로 다시 빌드해 올린다(1-4).
3. 이 주소가 `SITE_URL`이다. 사이트맵·canonical·og:url이 이 주소로 만들어진다. 가짜 도메인은 넣지 않는다.

### 1-2. 빌드 (PowerShell, 저장소 폴더에서)
```powershell
$env:SITE_URL = 'https://<프로젝트 이름>.pages.dev'
```
```powershell
npm run build:deploy
```
- 성공하면 마지막 줄이 `검사 통과`이고, `색인 정책: 공개 전(모든 페이지 noindex)`가 보인다.
- `SITE_URL`이 없거나 http·localhost면 빌드 전에 멈춘다. 비공개(초안·검토 중) 가이드가 페이지·검색·사이트맵에 하나라도 들어가면 실패한다.
- 끝나면 변수 정리:
```powershell
Remove-Item Env:SITE_URL
```

### 1-3. 대시보드에서 올리기
1. https://dash.cloudflare.com/ 에 로그인 → Workers & Pages 메뉴에서 공식 문서의 경로대로 **Create application → Get started → Drag and drop your files**(Pages 직접 업로드). 화면 이름은 바뀔 수 있으니 'Pages'·'직접 업로드(Upload assets)'를 고른다.
2. 프로젝트 이름 입력 → **Create project**.
3. 저장소의 `dist` **폴더 전체**를 끌어다 놓는다(zip도 됨). `dist` 안의 `_headers`(보안 헤더·noindex)와 `404.html`이 함께 올라가야 한다.
4. **Deploy site** → 완료 화면의 주소를 연다.

### 1-4. 올린 뒤 확인
- 주소가 1-1에서 정한 것과 다르면: 그 주소로 `SITE_URL`을 다시 정해 1-2부터 반복하고, 프로젝트의 **Create new deployment**로 새 `dist`를 올린다.
- 브라우저 개발자 도구(네트워크)에서 아무 페이지의 응답 헤더에 `content-security-policy`, `x-robots-tag: noindex`가 있는지 확인.
- 없는 주소(예: `/없는-페이지/`)가 404 안내 페이지로 열리는지 확인.
- `/robots.txt`에 `Sitemap:` 줄이 **없어야** 한다(공개 전).

### 1-5. 미리보기와 검색 노출
- 정식 공개 결정 전에는 우리 빌드가 **본 배포 주소에도** 모든 페이지에 `X-Robots-Tag: noindex`를 붙인다. 주소를 아는 사람은 열 수 있지만 검색엔진 색인에서 빠진다(접근 차단은 아님).
- Cloudflare Pages의 미리보기 배포는 기본으로 `X-Robots-Tag: noindex`가 붙는다(공식 문서). 미리보기는 기본 공개 상태이며, 막으려면 프로젝트 설정의 접근 정책(Cloudflare Access)을 켠다.
- 대시보드 직접 업로드에서 '미리보기(Preview) 환경'으로 올리는 방법은 문서로 확인하지 못했다 — 화면에 선택지가 있으면 사용.

### 1-6. 정식 공개(색인 허용)로 바꿀 때
§3 점검표를 통과하고 사용자가 정식 공개를 승인한 뒤에만:
```powershell
$env:SITE_URL = 'https://<공개 주소>'; $env:SITE_INDEXING = 'on'
```
```powershell
npm run build:deploy
```
→ `noindex`가 빠지고 `robots.txt`에 사이트맵 주소가 들어간다. 올린 뒤 변수 정리(`Remove-Item Env:SITE_URL, Env:SITE_INDEXING`).

### 1-7. 되돌리기
- 가장 확실한 방법: 직전에 올린 `dist`를 zip으로 보관해 두었다가 **Create new deployment**로 다시 올린다.
- 대시보드의 배포 목록에서 이전 배포로 되돌리는 기능(rollback)이 있다고 알려져 있으나, 이번에 공식 문서로 확인하지 않았다 — 사용 전에 화면에서 확인.
- 사이트를 내리려면 프로젝트 설정에서 프로젝트를 삭제한다(되돌릴 수 없음, 사용자 판단).

## 2. 나중에 할 일
- **사용자 도메인 연결:** 도메인 구입은 비용이 드는 별도 승인 사항. 연결 후 `SITE_URL`을 그 도메인으로 바꿔 다시 빌드한다. 색인 허용 빌드에서는 `*.pages.dev` 주소에 자동으로 `noindex`가 붙어 중복 색인을 막는다(`_headers`의 호스트 규칙).
- **A안(Git 연동) 이전:** 비공개 저장소 승인 → 새 프로젝트(Workers 정적 자산 + Workers Builds 우선 검토, 또는 Pages Git 연동) → 빌드 명령 `npm run build:deploy`, 출력 폴더 `dist`, 빌드 변수 `SITE_URL`(필요 시 `SITE_INDEXING`), `NODE_VERSION`은 Node 24로 로컬 시험 후 지정 → 도메인 이전. Workers로 갈 경우 404는 `assets.not_found_handling = "404-page"` 설정이 필요하다.
- **CSP 강화:** 지금 CSP는 코드 실습 iframe과 Astro 인라인 스크립트 때문에 `script-src 'unsafe-inline'`을 허용한다. 해시 기반으로 좁히는 일은 후속 과제.

## 3. 비용
- Cloudflare 무료 플랜 범위: 정적 자산 요청 무료, 이 방식은 Cloudflare 빌드를 쓰지 않는다. 결제 수단은 등록하지 않는다.
- 비용이 생기는 경우: 사용자 도메인 구입, 유료 플랜 전환 — 둘 다 사전 승인. 자세한 내용 `docs/COST_FREE_TIER.md`.

## 4. 공개 전 점검표 — 지금 올리면 무엇이 공개되나

### 4-1. 지금 `dist`에 들어가는 것 (2026-11-25 기준)
| 화면 | 상태 |
|---|---|
| 홈·활용 사례·가이드 목록 | 시제품. **공개 가이드 0개**(실제 8개는 `in_review`라 포함되지 않음). 128개 주제는 '준비 중'으로만 표시 |
| 도구 비교·프롬프트·로드맵·업데이트 | 초안·'검증 필요' 라벨 표시, 페이지에 `noindex`, 사이트맵 제외 |
| 코드 실습 | 동작. 격리 한계(페이지 이동·WebRTC)를 화면에 명시 |
| 질문 도우미 | 공개 문서가 없어 대부분 '모르겠습니다'로 답함('LLM 아님' 표시) |
| 내 공간 | 로컬 모드(이 브라우저에만 저장), 로그인 비활성 |
| 관리자 | **DEMO**(권한 검사 없음, 가짜 문서), `noindex` |

### 4-2. `docs/QUALITY_RELEASE.md` 기준 아직 못 맞춘 것
- [ ] 승인된 공개 가이드 128개 — 현재 0개 (8개 `in_review`)
- [ ] Lighthouse 접근성 ≥ 90·성능 ≥ 85 측정 — 측정 안 함
- [ ] 화면 낭독기·200% 확대 수동 접근성 검사, Firefox·Safari 검사 — 안 함(Chromium 자동 검사만)
- [ ] 회원 로그인·동기화·관리자 서버 권한(RLS 등) — STEP 03 차단, 화면은 데모
- [ ] 주간 업데이트 감지 — STEP 06
- [ ] 저장소·실습 파일 라이선스 결정 — 미정
- [ ] CSP 해시 기반 강화 — 후속(`unsafe-inline` 허용 중)
- [ ] 미리보기 환경에서 URL·검색·SEO·권한·접근성 종합 확인 — 배포 후 해야 함
- [ ] 사용자의 **명시적인 프로덕션 배포 승인**과 배포 증거(URL·배포 ID) 기록
- [x] 비공개 문서 노출 0건·비밀 키 0건 자동 검사, 보안 헤더, 사이트맵 주소 검사, E2E·axe 자동 검사 — `npm run build:deploy`·`npm run test:all`

### 4-3. 사용자가 고를 것
- **① 미리보기로 먼저 공개:** 지금 B안으로 올린다. 모든 페이지 `noindex`, 공개 가이드 0개인 시제품이 `*.pages.dev`에 열린다. 장점: 실제 배포 환경(헤더·404·속도) 확인. 단점: 주소를 아는 사람은 미완성 사이트를 볼 수 있음.
- **② 대기:** 첫 가이드들이 관리자 승인(`published`)을 받을 때까지 올리지 않는다.

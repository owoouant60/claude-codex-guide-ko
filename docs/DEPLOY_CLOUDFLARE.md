# Cloudflare 대시보드 공개 안내

> 작성 2026-11-25 · 결정 근거 `docs/ADR-002-hosting-auth-data-publishing.md` §1-0 (공식 문서 확인일 2026-11-25)
> **실제 공개 방식(2026-11-25 첫 배포): Cloudflare Workers 정적 자산, 사용자가 대시보드에서 `dist`를 직접 업로드.** 주소 `https://claude-codex-guide-ko.owoouant60.workers.dev/` (`docs/STATUS.md` 2026-11-25 (4)).
> 배포·계정 로그인은 사용자가 **자기 브라우저**로 직접 한다(앱 내장 브라우저는 Cloudflare 사람 확인 실패). 개발 담당은 배포하지 않는다.
> 비밀 키(API 토큰·Supabase 키 등)는 이 과정 어디에도 넣지 않는다. 정적 사이트라 Cloudflare에 넣을 환경 변수도 없다.

## 0. 방식 한눈에
| | **현재: Workers 정적 자산 + 대시보드 업로드** | 대안 1: Pages 직접 업로드 | 대안 2: Git 연동 (나중) |
|---|---|---|---|
| 필요한 것 | Cloudflare 계정, 이 PC에서 빌드한 `dist` | 같음 | GitHub **비공개 저장소**(없음, 승인 필요) |
| 기본 주소 | `https://<Worker 이름>.<계정 하위 도메인>.workers.dev` | `https://<프로젝트 이름>.pages.dev` | 선택한 쪽 |
| 업로드 한도 | 버전당 파일 20,000개·파일당 25 MiB(무료). **대시보드 업로드 자체의 한도는 문서에서 확인 못 함** — 첫 배포 65개 성공 | 끌어다 놓기 1,000개·파일당 25 MiB | 파일 20,000개, 빌드 월 500회(Pages) / 월 3,000분(Workers Builds) |
| 요청 한도 | 정적 자산 요청은 **무료·무제한**(Worker 코드가 없으므로 일 10만 회 한도와 무관) | 정적 요청 무료 | 같음 |
| 되돌리기 | 대시보드 Deployments에서 이전 버전으로 Rollback(문서 확인) | 다시 업로드 | Git 되돌리기 |
| 주의 | 같은 Worker에 **새 버전을 대시보드로 올리는 경로는 공식 문서에서 확인 못 함**(§1-4) | 나중에 Git 연동으로 바꿀 수 없음 | Node 26은 빌드 이미지 목록에 없음(22·24) |

## 1. 현재 방식: Workers 정적 자산

### 1-1. 주소와 `SITE_URL` 정하는 순서
1. 주소 형식은 `https://<Worker 이름>.<계정 하위 도메인>.workers.dev`다(공식 문서). 계정 하위 도메인은 Workers & Pages 개요 화면의 'Your subdomain'에 보이고, 그 옆 **Change**로 바꿀 수 있다. 지금 값은 `owoouant60`.
2. Worker 이름 규칙: 63자 이하, 영문·숫자·하이픈, 하이픈으로 시작·끝나지 않음. 지금 이름은 `claude-codex-guide-ko`.
3. 위 둘을 합친 주소가 `SITE_URL`이다. 사이트맵·canonical·og:url이 이 주소로 만들어진다. **빌드 전에 정하고, 업로드한 Worker의 실제 주소와 같은지 확인한다.**
   - 2026-11-25 첫 배포는 Pages 주소로 `SITE_URL`을 정해 빌드했다가 canonical·사이트맵이 존재하지 않는 `*.pages.dev`를 가리켰다 → workers.dev 주소로 다시 빌드(`3345171`)했고, 사용자가 같은 Worker에 다시 올려 반영됐다(총괄 확인: canonical·사이트맵이 workers.dev, 실제 `/`가 로컬 `dist/index.html`과 같음).
4. 이름이나 계정 하위 도메인을 바꾸면 주소가 바뀐다 → 다시 빌드해 올린다. 이름을 바꿀 때 옛 주소가 어떻게 되는지는 문서에 없다(미확인).

### 1-2. 빌드 (PowerShell, 저장소 폴더에서)
```powershell
$env:SITE_URL = 'https://claude-codex-guide-ko.owoouant60.workers.dev'
```
```powershell
npm run build:deploy
```
- 성공하면 마지막 줄이 `검사 통과`이고 `색인 정책: 공개 전(모든 페이지 noindex)`가 보인다.
- `SITE_URL`이 없거나 http·localhost면 빌드 전에 멈춘다. 비공개(초안·검토 중) 가이드가 페이지·검색·사이트맵에 들어가면 실패한다.
- 끝나면 변수 정리:
```powershell
Remove-Item Env:SITE_URL
```

### 1-3. 처음 올리기 (2026-11-25에 사용자가 한 방식)
- 사용자가 대시보드에서 `dist`를 올려 Worker `claude-codex-guide-ko`가 만들어졌다. **공식 문서에는 대시보드로 폴더를 올려 Worker를 만드는 절차가 없다**(문서상 대시보드 시작은 템플릿·Git 연결, 직접 업로드는 API·wrangler용). 실제로는 됐으므로, 화면 경로는 사용자가 쓴 경로를 그대로 따른다.
- `dist` **폴더 전체**를 올린다. `_headers`(보안 헤더·noindex)와 `404.html`이 함께 있어야 한다.

### 1-4. 같은 Worker에 새 버전 올리기 — **실제로 됨(2026-11-25), 공식 문서는 미확인**
- 2026-11-25 사용자가 대시보드에서 같은 Worker(`claude-codex-guide-ko`)에 새 `dist`를 올렸고, 주소는 그대로 새 내용이 반영됐다(STATUS 2026-11-25 (4)). 사용한 메뉴 이름은 아직 기록하지 않았다 — 사용자에게 확인해 여기에 적는다.
- 확인한 문서(직접 업로드·대시보드 시작·버전과 배포)에는 대시보드에서 **기존 Worker의 정적 자산을 새로 올리는 경로가 없다.** 문서에 있는 방법은 Git 연동(푸시하면 새 버전), wrangler, API뿐이다.
- 사용자가 할 일: Worker 화면(Workers & Pages → `claude-codex-guide-ko`)에서 새 자산을 올리는 메뉴(예: 업로드·배포 관련 버튼)가 있는지 확인한다. 있으면 새 `dist`를 올리고, 확인한 실제 경로를 이 문서에 적는다.
- 그런 메뉴가 없으면: ① wrangler로 올리기(사용자 승인 필요) ② Git 연동(비공개 저장소 승인 필요) 중 하나를 정한다. 주소를 유지하려면 기존 Worker(`claude-codex-guide-ko`)에 새 버전을 올려야 한다(주소가 Worker 이름에서 나오므로).

### 1-5. 올린 뒤 확인 (2026-11-25 첫 배포에서 총괄이 확인한 결과)
| 확인 | 기대 | 첫 배포 결과 |
|---|---|---|
| 아무 페이지 응답 헤더 | `content-security-policy`, `x-content-type-options: nosniff`, `x-robots-tag: noindex` 등 | 모두 적용 — Workers 정적 자산이 `_headers`를 읽음(문서와 일치) |
| `/_headers` | 공개되지 않음 | 404 — 문서: "This file will not itself be served as a static asset" |
| 없는 주소 | 404 + 사이트 404 페이지 | 그대로 동작(설정 파일 없이). **문서 대조:** `not_found_handling: "404-page"`일 때의 동작과 같지만, 설정이 없을 때의 기본값은 문서에 적혀 있지 않다 → 업로드 방식이 바뀌면(예: wrangler 설정 파일 사용) 다시 확인하고, 필요하면 `assets.not_found_handling = "404-page"`를 지정 |
| `/_astro/*` | `cache-control: …immutable` | 적용 |
| `/robots.txt` | `Sitemap:` 줄 없음(공개 전) | 그대로 |
| 코드 실습 | 실제 CSP에서 실행 | 동작, 콘솔 오류 0 |
| canonical·사이트맵 주소 | `SITE_URL`(workers.dev) | 첫 배포는 `*.pages.dev`를 가리킴 → 재빌드본으로 새 버전 필요(§1-1) |

### 1-6. 검색 노출
- 정식 공개 결정 전에는 우리 빌드가 모든 페이지에 `X-Robots-Tag: noindex`를 붙인다(실제 적용 확인). 주소를 아는 사람은 열 수 있지만 검색엔진 색인에서 빠진다(접근 차단은 아님).
- Workers는 Pages와 달리 미리보기 주소에 자동 noindex를 붙인다는 문서가 없다. 버전 주소(Version URL)·미리보기 주소도 이 빌드의 `_headers` 때문에 noindex가 붙을 것으로 보이나 실제 확인은 안 했다.
- 공식 문서는 운영에는 workers.dev 대신 경로(route)나 사용자 도메인을 권한다. 주소에 계정 하위 도메인(`owoouant60`)이 드러나는 점도 사용자 도메인을 쓰면 사라진다(별도 결정).

### 1-7. 정식 공개(색인 허용)로 바꿀 때
§4 점검표를 통과하고 사용자가 정식 공개를 승인한 뒤에만:
```powershell
$env:SITE_URL = 'https://claude-codex-guide-ko.owoouant60.workers.dev'; $env:SITE_INDEXING = 'on'
```
```powershell
npm run build:deploy
```
→ `noindex`가 빠지고 `robots.txt`에 사이트맵 주소가 들어간다. 새 버전으로 올린 뒤 변수 정리(`Remove-Item Env:SITE_URL, Env:SITE_INDEXING`).
주의: 사용자 도메인을 붙이고 색인을 허용하면 workers.dev 주소도 같은 내용으로 열려 중복 색인이 될 수 있다. 지금 `_headers`의 호스트 규칙은 `*.pages.dev`만 다룬다 → 그때 workers.dev 주소를 끄거나(Worker 설정) `_headers`에 workers.dev 호스트 noindex 규칙을 추가해야 한다(개발 작업).

### 1-8. 되돌리기 (공식 문서 확인)
- 경로: **Workers & Pages → Worker 선택 → Deployments → 되돌릴 버전의 ⋯ → Rollback.** 선택한 버전으로 트래픽 100%인 새 배포가 만들어진다.
- 최근 **100개 버전**까지 되돌릴 수 있다(버전은 30일 보관, 최근 100개와 배포 중인 버전은 항상 보관).
- 되돌린 직후에도 이미 열려 있던 페이지는 새 버전 자산을 요청할 수 있다(문서의 '버전 차이' 주의).
- 출처: https://developers.cloudflare.com/workers/configuration/versions-and-deployments/rollbacks/ (2026-11-19)
- 예비 수단: 올린 `dist`를 zip으로 보관해 둔다.

## 2. 대안 1: Pages 직접 업로드
처음 계획한 방식. 대시보드 **Create application → Get started → Drag and drop your files**(공식 문서 경로), 기본 주소 `https://<프로젝트 이름>.pages.dev`, 끌어다 놓기 1,000개·파일당 25 MiB, Pages 미리보기는 자동 `X-Robots-Tag: noindex`, 404는 `404.html` 사용. 이 방식으로 만든 Pages 프로젝트는 나중에 Git 연동으로 바꿀 수 없다. 지금은 쓰지 않는다(이미 Workers로 공개됨). 근거: https://developers.cloudflare.com/pages/get-started/direct-upload/

## 3. 나중에 할 일
- **새 버전 올리는 경로 확정**(§1-4) — 첫 재업로드 때 사용자가 화면에서 확인해 기록.
- **사용자 도메인 연결:** 도메인 구입은 비용이 드는 별도 승인 사항. 연결 후 `SITE_URL`을 그 도메인으로 바꿔 다시 빌드, workers.dev 중복 처리(§1-7).
- **Git 연동 이전:** 비공개 저장소 승인 → Workers Builds 연결 → 빌드 명령 `npm run build:deploy`, 빌드 변수 `SITE_URL`(필요 시 `SITE_INDEXING`), `NODE_VERSION`은 Node 24로 로컬 시험 후 지정. 그때 설정 파일(wrangler)을 쓰면 `assets.directory = "./dist"`, `not_found_handling = "404-page"`를 명시.
- **CSP 강화:** 지금 CSP는 코드 실습 iframe과 Astro 인라인 스크립트 때문에 `script-src 'unsafe-inline'`을 허용한다. 해시 기반으로 좁히는 일은 후속 과제.

## 4. 비용
- 무료 플랜: 정적 자산 요청은 **무료·무제한**(Worker 코드 없음). 버전당 파일 20,000개·파일당 25 MiB. 로컬에서 빌드하므로 Cloudflare 빌드 한도를 쓰지 않는다. 결제 수단은 등록하지 않는다.
- 비용이 생기는 경우: 사용자 도메인 구입, 유료 플랜 전환 — 둘 다 사전 승인. 자세한 내용 `docs/COST_FREE_TIER.md`.

## 5. 공개 전 점검표 — 지금 공개된 것과 남은 것

### 5-1. 지금 미리보기 주소에 있는 것 (2026-11-25 첫 배포, 모든 페이지 noindex)
| 화면 | 상태 |
|---|---|
| 홈·활용 사례·가이드 목록 | 시제품. **공개 가이드 0개**(실제 8개는 `in_review`라 포함되지 않음). 128개 주제는 '준비 중'으로만 표시 |
| 도구 비교·프롬프트·로드맵·업데이트 | 초안·'검증 필요' 라벨, 페이지에 `noindex`, 사이트맵 제외 |
| 코드 실습 | 동작. 격리 한계(페이지 이동·WebRTC)를 화면에 명시 |
| 질문 도우미 | 공개 문서가 없어 대부분 '모르겠습니다'('LLM 아님' 표시) |
| 내 공간 | 로컬 모드(이 브라우저에만 저장), 로그인 비활성 |
| 관리자 | **DEMO**(권한 검사 없음, 가짜 문서), `noindex` |

### 5-2. `docs/QUALITY_RELEASE.md` 기준 아직 못 맞춘 것 (정식 공개 전)
- [ ] 승인된 공개 가이드 128개 — 현재 0개 (8개 `in_review`)
- [ ] Lighthouse 접근성 ≥ 90·성능 ≥ 85 측정 — 미측정
- [ ] 화면 낭독기·200% 확대 수동 접근성 검사, Firefox·Safari 검사 — 안 함(Chromium 자동 검사만)
- [ ] 회원 로그인·동기화·관리자 서버 권한(RLS 등) — STEP 03 차단, 화면은 데모
- [ ] 주간 업데이트 감지 — STEP 06
- [ ] 저장소·실습 파일 라이선스 결정 — 미정
- [ ] CSP 해시 기반 강화 — 후속(`unsafe-inline` 허용 중)
- [ ] 미리보기 환경 종합 확인(URL·검색·SEO·권한·접근성) — 헤더·404·주요 화면·실습은 확인함, 나머지 남음
- [ ] canonical·사이트맵 주소를 workers.dev로 고친 새 버전 업로드
- [ ] 정식 공개(색인 허용) 전 사용자의 **명시적인 프로덕션 공개 승인**과 증거(URL·버전 ID) 기록
- [x] 비공개 문서 노출 0건·비밀 키 0건 자동 검사, 보안 헤더(실제 적용 확인), 사이트맵 주소 검사, E2E·axe 자동 검사 — `npm run build:deploy`·`npm run test:all`

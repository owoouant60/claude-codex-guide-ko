# Cloudflare 배포 안내 — 두 경로 (A 정적 / B 서버 포함)

> 작성 2026-11-25, 갱신 2026-11-26(경로 B 추가) · 결정 근거 `docs/ADR-002-hosting-auth-data-publishing.md` §1-00(정적 호스팅), `docs/ADR-003-cloudflare-full-stack.md`(서버·D1·패스키)
> **지금 운영 = 경로 B(서버 포함), 배포는 `npm run deploy` 한 명령만**(2026-11-26 서버 배포부터). 주소 `https://claude-codex-guide-ko.owoouant60.workers.dev/`. 경로 A(정적 업로드)는 예전 기록 — **쓰지 않는다**(§0 아래 주의).
> **공개 게이트를 거치지 않는 배포는 하지 않는다**(관리자 보안 검토 L-6, 2026-11-26): 배포 빌드(`build:worker:deploy`·`build:deploy`)는 `npm run deploy`가 남기는 게이트 통과 기록과 빌드할 공개 글이 같아야 끝난다. 급하면 코드 되돌리기(대시보드 Rollback, `docs/RUNBOOK.md` §3)를 쓴다.
> 배포·계정 로그인은 사용자가 **자기 브라우저·PC**로 직접 한다(앱 내장 브라우저는 Cloudflare 사람 확인 실패). 개발 담당은 배포하지 않는다.
> 비밀 키(API 토큰 등)는 두 경로 어디에도 넣지 않는다. 경로 A는 환경 변수가 없고, 경로 B도 D1 연결(바인딩)만 쓴다(패스키·세션은 DB의 공개키·해시라 비밀 값이 없다).

## 0. 두 경로 한눈에
| | **A. 정적만 (예전 — 쓰지 않음)** | **B. 서버 포함 (지금 운영)** |
|---|---|---|
| 빌드 | `npm run build:deploy` → `dist`(평평한 폴더). 게이트 통과 기록이 없으면 실패 | `npm run deploy`가 게이트 → `build:worker:deploy` → `dist-worker/client`(정적) + `dist-worker/server`(Worker) |
| 올리기 | 대시보드에서 `dist` 업로드 | `npm run deploy` 안의 `wrangler deploy`(사용자가 `wrangler login`) |
| 로그인·동기화 | 없음. 내 공간은 '로그인 (준비 중)' 비활성 + "이 배포에는 서버 기능이 없어…" 안내, 기록은 이 브라우저에만 | 패스키 로그인·로그아웃, 즐겨찾기·학습 진도·내 프롬프트 동기화(로그인 시 로컬과 합치기), 계정 데이터 내보내기·계정 삭제 |
| 필요한 Cloudflare 자원 | Worker 1개(정적 자산) | 같은 Worker + **D1 데이터베이스 1개**(`claude-codex-guide`) |
| 요청 한도 | 정적 자산 요청 무료·무제한 | 정적 자산은 그대로 무료·무제한. `/api/*`만 Worker 실행: 일 100,000회·요청당 CPU 10 ms, D1 일 읽기 500만·쓰기 10만 행 — **넘으면 그날 오류(과금 아님)**, 화면은 로컬 모드로 물러남 |
| 보안 헤더 | `_headers`(정적 자산) | 정적 자산은 `_headers`, API 응답은 코드에서 직접(`src/server/http.ts`) — Worker 응답에는 `_headers`가 적용되지 않음 |
| 되돌리기 | Deployments → Rollback | 같음(코드·자산). D1 데이터는 Time Travel(7일) |
| 검증 | `npm run test:all`(정적 E2E) | `npm run e2e:worker`(로컬 `wrangler dev`, 권한 시험 8종 포함) — `test:all`에 포함 |

화면은 `/api/health`로 서버 유무를 스스로 알아챈다. 같은 소스에서 두 빌드가 나오며, A 빌드에는 서버 코드가 들어가지 않는다.

**A ↔ B 전환 주의:** 둘 다 같은 Worker 이름(`claude-codex-guide-ko`)을 쓰므로 주소가 같다. B로 올린 뒤 대시보드에서 A의 `dist`를 다시 올리면 서버 코드가 빠진 버전이 된다(로그인 칸이 '준비 중'으로 돌아감, D1 데이터는 남음). 섞어 쓰지 말고 한쪽으로 정한다.

## 1. 경로 A — 예전 방식: Workers 정적 자산 (기록용 — 쓰지 않음)
> 2026-11-26부터 서버 포함(경로 B)으로 운영한다. 이 경로로 올리면 서버 코드가 빠지고(로그인 '준비 중') **공개 게이트를 거치지 않는다.** `npm run build:deploy`는 게이트 통과 기록(`npm run publish:gate -- --remote --record`, 1시간)이 없으면 실패한다. 아래는 2026-11-25 기록과 참고용이다.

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

## 2. 경로 A의 대안: Pages 직접 업로드
처음 계획한 방식. 대시보드 **Create application → Get started → Drag and drop your files**(공식 문서 경로), 기본 주소 `https://<프로젝트 이름>.pages.dev`, 끌어다 놓기 1,000개·파일당 25 MiB, Pages 미리보기는 자동 `X-Robots-Tag: noindex`, 404는 `404.html` 사용. 이 방식으로 만든 Pages 프로젝트는 나중에 Git 연동으로 바꿀 수 없다. 지금은 쓰지 않는다(이미 Workers로 공개됨). 근거: https://developers.cloudflare.com/pages/get-started/direct-upload/

## B. 경로 B — 서버 포함 배포 (ADR-003 단계 1, **사용자 승인 후에만**)
로컬에서는 끝났다: Worker 빌드, `wrangler dev`(로컬 workerd + 로컬 D1)에서 패스키 로그인·동기화·권한 시험 8종·보안 검토 재현 시험 자동 통과(`docs/SECURITY_DATA_MODEL.md` §4). 배포 전 보안 검토(`docs/reviews/2026-11-26-auth-security.md`)의 높음 H-1(남용 방지)·중간 M-1~M-3은 코드·설정으로 반영했다(§2-1 상한, `docs/status/dev.md` (6)). 아래는 **실제 Cloudflare 자원을 만들고 배포하는 단계라 모두 사용자 승인 사항**이다. 개발 담당은 실행하지 않는다.

### B-1. 준비 (한 번)
1. 이 PC에서 사용자가 로그인(브라우저가 열림):
```powershell
npx wrangler login
```
2. D1 데이터베이스 만들기 — 출력의 `database_id`를 `wrangler.jsonc`의 자리 표시값(`00000000-0000-4000-8000-000000000000`)과 바꾼다(그 수정은 개발 담당이 커밋):
```powershell
npx wrangler d1 create claude-codex-guide
```
   **완료(2026-11-26)**: D1 `claude-codex-guide` 생성됨(지역 APAC). ID는 `wrangler.jsonc`에 반영, 바인딩 이름은 `DB` 그대로. 로컬 시험(`npm run e2e:worker`)은 `--remote`·원격 바인딩을 거절하고 로컬 D1만 쓴다.
3. 원격 D1에 표 만들기(`migrations/0001_init.sql`, `0002_abuse_limits.sql`, `0003_publications.sql` 차례로 — 이미 적용한 것은 건너뜀. `0003`은 관리자 워크플로용, 2026-11-26 추가):
```powershell
npx wrangler d1 migrations apply DB --remote
```

### B-2. 빌드·배포 (새 버전마다) — `npm run deploy` 한 명령(2026-11-26부터)
```powershell
$env:SITE_URL = 'https://claude-codex-guide-ko.owoouant60.workers.dev'
```
```powershell
npm run deploy
```
```powershell
Remove-Item Env:SITE_URL
```
`scripts/deploy.mjs` 순서(어느 단계든 실패하면 거기서 멈춤):
1. `SITE_URL` 확인, `src/content/guides`에 커밋하지 않은 변경이 없는지(승인·공개는 커밋된 내용 기준).
2. 운영 D1에 적용 안 된 마이그레이션이 없는지 — 있으면 멈춘다. 스키마 변경은 따로 확인하고 `npx wrangler d1 migrations apply DB --remote`.
3. 관리자 화면용 가이드 목록을 운영 D1에 올림(목록만 통째로 바꿈, 승인 기록은 그대로).
4. **공개 게이트**: 공개(published·approved) 상태 글마다 그 내용 판의 유효한 승인 기록이 D1 `publications`에 있어야 한다. 없거나, 승인 취소·반려됐거나, 승인 뒤 내용이 바뀌었으면 멈춘다(§B-8).
5. `build:worker:deploy`(아래 검사 그대로) → 6. `wrangler deploy`.
- `npm run deploy -- --check-only`: 1·2·4만(쓰기·배포 없음). `npm run deploy -- --sync-only`: 1~3만(새 글을 관리자 화면에 올려 검토받을 때).
- `npm run build:worker:deploy` → `npx wrangler deploy`를 따로 하지 않는다 — 공개 게이트를 건너뛴다. 막아 두었다: 배포 빌드는 게이트 통과 기록(`npm run deploy`가 남기고 끝나면 지움)과 빌드할 공개 글(글 ID·내용 판)이 같아야 끝난다(관리자 보안 검토 M-2·L-6).
- **긴급 시만**(예: `npm run deploy`의 목록 올리기·되읽기가 운영 D1 문제로 실패하는데 코드 수정을 올려야 할 때): `npm run publish:gate -- --remote --record`(운영 D1 기준으로 게이트 통과 → 1시간 유효 기록) → `npm run build:worker:deploy` → `npx wrangler deploy` → `Remove-Item .wrangler\publish-gate.json`. 그때도 저장소는 커밋된 상태, `GUIDES_DIR` 없음. 단순 되돌리기는 이것보다 §B-5의 대시보드 Rollback.
- `build:worker:deploy`는 경로 A와 같은 검사(주소·비공개 노출·비밀 키 — Worker 번들 포함)를 통과해야 끝난다. 마지막 줄 `Worker 빌드 완료`.
- `build:worker:deploy`는 Worker 설정도 검사한다: `preview_urls: false`(버전·미리보기 주소 끔 — 옛 버전 코드가 운영 D1을 쓰지 않게, 공식 문서: 버전 URL은 운영 자원으로 실행), `vars.SITE_ORIGIN`이 `SITE_URL`과 같음(패스키 rpID·origin 고정), 정기 정리 Cron 있음. 주소(Worker 이름·계정 하위 도메인)를 바꾸면 `wrangler.jsonc`의 `SITE_ORIGIN`도 같이 바꾼다(개발 담당 커밋).
- `wrangler deploy`는 빌드가 남긴 `.wrangler/deploy/config.json` → `dist-worker/server/wrangler.json`을 따른다. 같은 이름의 기존 Worker에 새 버전으로 올라가 주소는 그대로다.
- Cron Trigger 1개(하루 1번 정리)가 함께 등록된다. 무료 플랜은 계정당 5개.
- 비용: 결제 수단을 등록하지 않으면 한도 초과는 과금 대신 오류다(`docs/COST_FREE_TIER.md`).

### B-3. 올린 뒤 확인
| 확인 | 기대 |
|---|---|
| `/api/health` | `{"ok":true,"server":true,"db":true,"login":true,"turnstile":null,"signingKey":"secret"}`, `cache-control: no-store` |
| 서명 키 출처 | `/api/health`의 `signingKey`가 `secret`(§B-7의 Secret이 쓰임). `d1`이면 Secret이 없는 것, `invalid`면 32자 미만이거나 이전 키만 있는 것 — 이때 가입·로그인은 503으로 멈춘다(조용히 D1 키로 바꾸지 않음). 값은 응답에 나오지 않는다 |
| 첫 요청 CPU | `npx wrangler tail --format json`(사용자·총괄 작업)의 `cpuTime`: 새 격리의 첫 `/api/health`·`/api/me`가 무료 한도 10 ms 안팎. 가입·로그인의 그 격리 첫 요청은 패스키 모듈 평가로 넘을 수 있다(격리마다 한 번, `docs/status/dev.md` (11)). `outcome`이 `exceededCpu`(오류 1102)면 알린다 |
| 버전 URL | Worker 화면 Deployments의 버전 주소가 열리지 않음(`preview_urls: false`) |
| 다른 호스트 | 사용자 도메인을 붙였다면 그 주소의 `/api/auth/login/options` → 400 `wrong-host`(사이트 주소를 그 도메인으로 바꾸기 전까지) |
| IP 헤더 | `CF-Connecting-IP`를 직접 붙여 보낸 가입이 실제 IP와 같은 가명으로 세어지는지(Cloudflare가 덮어쓰는지) — 공식 문서에 명시가 없어 배포 후 확인 |
| 아무 페이지 헤더 | 경로 A와 같음(CSP·nosniff·noindex). `/_headers` 404, 없는 주소 404 + 사이트 404 페이지 |
| `/me/` | 계정 칸에 '패스키로 로그인'·'패스키로 가입'. 실제 기기(휴대폰·PC)로 가입 → 다른 기기 로그인 → 즐겨찾기 동기화 → 로그아웃 → 계정 삭제 |
| 다른 출처 요청 | `curl -X POST https://…/api/sync/merge -H "Origin: https://evil.example" -H "content-type: application/json" -d "{}"` → 403 |

### B-4. 관리자 지정 (DB에서만)
1. 관리자가 될 계정으로 로그인 → 내 공간 '계정 데이터 내보내기' → 파일의 `account.id` 확인.
2. 사용자 PC에서:
```powershell
npx wrangler d1 execute DB --remote --command "UPDATE users SET role='admin' WHERE id='여기에-ID'"
```
3. API로 관리자를 지정하는 경로는 없다(의도). 관리자는 `/admin/`에서 가이드를 검토·승인·반려·승인 취소하고 감사 기록을 본다(§B-8).

### B-5. 되돌리기·장애
- 코드·자산: §1-8과 같은 Rollback. 경로 A 버전으로 되돌리면 로그인 칸이 '준비 중'으로 돌아간다(데이터는 D1에 남음).
- 데이터: D1 Time Travel(7일, 무료·자동)로 특정 시각으로 복원 — 실행 전 사용자 승인. 정기 내보내기(`wrangler d1 export DB --remote`)는 운영 시작 때 정한다.
- 한도 초과(1027·1102·D1 오류)·남용 방지 상한(429): 정적 페이지는 그대로, 로그인·동기화만 그날 멈추고 화면은 '이 브라우저에만 저장'으로 물러난다(초기화: 한국 시간 오전 9시).
- 가입 인원 상한(기본 1,000명)에 봇 계정이 차면 새 가입이 막힌다 → 관리자가 DB에서 정리(감사 기록의 `register` 시각으로 몰린 가입 찾기). 상한 값은 `wrangler.jsonc` vars로 바꿀 수 있다(§2-1 숫자, `src/server/config.ts`).

### B-6. 선택: 남용 방지 강화 (사용자 대시보드 작업, 주소를 널리 알리기 전 **꼭** 권장 — 재확인 R-2)
IP별 하루 가입 상한(기본 5명)은 코드에 있다. 여러 IP를 쓰는 봇은 막지 못하므로 아래 둘을 켠다. 둘 다 무료(Turnstile Free: 위젯 20개, 문서 2026-08-14)지만 계정에서 설정이 필요하다.
1. **WAF 속도 제한 규칙**(무료 플랜 1개): Security → WAF → Rate limiting rules에서 경로가 `/api/auth/`로 시작하는 요청을 IP별 10초 단위로 제한(예: 10초에 20회). 보안 검토 보고서가 공식 문서로 무료 범위를 확인했다. 만든 뒤 규칙 이름·값을 이 문서에 적는다.
2. **Turnstile**(봇 확인) — 서버 검증·화면 위젯 코드는 준비됨(`src/server/turnstile.ts`, `AccountPanel`). 켜는 순서:
   1. 대시보드 Turnstile에서 위젯 만들기(호스트: `claude-codex-guide-ko.owoouant60.workers.dev`) → 사이트 키·비밀 키.
   2. 사이트 키(공개 값)를 `wrangler.jsonc`의 `vars.TURNSTILE_SITE_KEY`에 넣는다(개발 담당 커밋). 빌드가 이 값을 보고 CSP에 `https://challenges.cloudflare.com`(script-src·frame-src)을 허용한다.
   3. 비밀 키는 사용자가 직접:
```powershell
npx wrangler secret put TURNSTILE_SECRET
```
   4. B-2로 다시 빌드·배포. 둘 다 있을 때만 가입 옵션이 토큰을 요구한다(하나만 있으면 꺼짐). 서버는 토큰의 `hostname`이 사이트 주소인지도 확인한다.
   - 로컬 확인(선택, 인터넷 필요): 공식 시험 키 — 사이트 키 `1x00000000000000000000AA`, 비밀 키 `1x0000000000000000000000000000000AA`(항상 통과, 이때만 hostname 검사 생략). 시험 키도 siteverify를 실제로 부른다. 이 저장소의 자동 시험은 가짜 응답으로만 검증한다(`tests/unit/server-security.test.ts`) — 화면 위젯은 자동 시험하지 않았다.
- Workers Rate Limiting 바인딩은 공식 문서(2026-11-12 갱신본)에서 무료 플랜 제공 여부를 확인하지 못해 쓰지 않았다.

### B-7. 챌린지 서명 키 (Workers Secret, 재확인 R-4)
- 배포 전 한 번(사용자 작업): 32자 이상 무작위 값을 Secret으로 넣는다. 없으면 서버가 D1 `app_config`에 키를 만들어 쓴다(동작은 같지만 DB 내보내기·복원본에 키가 들어감).
```powershell
npx wrangler secret put CHALLENGE_KEY
```
- 무작위 값 만들기(이 PC에서, 출력은 붙여 넣은 뒤 지운다):
```powershell
node -e "console.log(require('crypto').randomBytes(32).toString('base64url'))"
```
- **교체**: ① 지금 키를 `CHALLENGE_KEY_PREVIOUS`로 넣기 ② 새 값을 `CHALLENGE_KEY`로 넣기 ③ 5분(챌린지 수명) 이상 지난 뒤 `npx wrangler secret delete CHALLENGE_KEY_PREVIOUS`. 진행 중이던 가입·로그인은 옛 키로도 받으므로 끊기지 않는다. 키가 샌 것 같으면 ③을 기다리지 않고 바로 지운다(진행 중인 가입·로그인만 다시 시작하면 됨 — 세션은 영향 없음).
- 교체하면 **그날의 IP별 가입 수가 새로 시작된다**(IP 하루 가명을 서명 키로 만들기 때문). 하루 전체 가입 상한(30명)은 그대로라 영향은 작다 — 교체는 한국 시간 오전 9시(UTC 0시) 직후가 가장 깔끔하다.
- 교체 뒤 `/api/health`의 `signingKey`가 `secret`인지 확인한다(§B-3).
- 비밀 값을 `vars`에 넣으면 Worker 빌드가 실패한다(검사).

### B-8. 가이드 한 개 공개(관리자 워크플로, ADR-003 §8 단계 3)
원천: **글 내용 = 저장소 MDX, 승인 결정 = D1 `publications`**(관리자 화면에서만 기록). MDX의 `editorial_status: published`·`approved_by: '관리자'`·`approved_at`은 공개 화면용 복사본이고 `publish:apply`가 D1에서 맞춘다(ADR-003 §4(c)). `approved_by`에는 사람 이름을 쓰지 않는다(공개 화면에 보임).
1. 콘텐츠 담당: 글을 `in_review`로 올림 → 검토 담당 확인 → 총괄이 통합 브랜치에 병합.
2. 총괄(이 PC): `npm run deploy -- --sync-only` — 관리자 화면 목록에 그 글과 검토용 원문이 올라온다.
3. 관리자(사용자): `/admin/`에서 원문을 보고 **승인**(그 내용 판에 묶임) 또는 사유와 함께 **반려**. 반려 사유는 콘텐츠 담당에게 전달.
4. 총괄: `npm run publish:apply -- --remote`(그 글의 MDX를 `published`·`관리자`·승인일로) → `git diff` 확인 → 커밋 → `npm run deploy`(게이트 통과 → 공개).
5. 공개 내리기: 관리자가 `/admin/`에서 **승인 취소**(사유 필수) → `npm run publish:apply -- --remote`(그 글을 `in_review`로) → 커밋 → `npm run deploy`.
- 승인 뒤 글을 고치면 내용 판이 바뀌어 게이트가 막는다 → 2부터 다시(다시 승인).
- **처음 한 번 — 승인 이관(`npm run publish:bootstrap`):** 이 방식 전에 공개한 글(그때 `published`인 글 전부, 2026-11-26 기준 12개)은 사용자가 채팅으로 이미 승인했고 `docs/STATUS.md` 승인 기록에 있다. 운영에는 아직 승인 API가 없고 그것을 올리는 배포는 승인 기록을 요구하므로, 그 승인을 그 날짜로 D1에 옮긴다. 순서: `0003` 적용(`npx wrangler d1 migrations apply DB --remote`) → 관리자 지정(§B-4) → `npm run publish:bootstrap -- --remote --admin <계정 ID>`(목록 확인) → 같은 명령에 `--yes`(넣고 되읽어 대조, 게이트·`publish:apply` 변경 없음 확인) → `npm run deploy`. `publications`가 비어 있을 때만 되고(두 번째부터 거절), 검토 중 글은 넣지 않는다. 자세히 `docs/RUNBOOK.md` §2.
- 목록 올리기는 공개 전(`in_review`·`approved`) 글의 원문을 운영 D1에 넣는다 — 관리자 검토용으로 의도한 동작(`docs/RUNBOOK.md` §2 끝).
- `npm run publish:gate -- --remote`: 게이트만 따로 확인(읽기만).

## 3. 나중에 할 일
- **새 버전 올리는 경로 확정**(§1-4) — 첫 재업로드 때 사용자가 화면에서 확인해 기록.
- **사용자 도메인 연결:** 도메인 구입은 비용이 드는 별도 승인 사항. 연결 후 `SITE_URL`을 그 도메인으로 바꿔 다시 빌드, workers.dev 중복 처리(§1-7).
- **Git 연동 이전(보류):** 공개 게이트 없이 빌드하는 경로가 되므로 **게이트를 빌드 환경에 넣기 전에는 하지 않는다**(관리자 보안 검토 L-6). 하려면: 빌드 환경에 D1 읽기 전용 토큰을 두고 빌드 명령 앞에 `npm run publish:gate -- --remote --record`, 빌드는 `npm run build:worker:deploy`(게이트 대조 포함). 그 밖의 조건(비공개 저장소 승인, `SITE_URL`, Node 24 시험)은 그대로.
- **CSP 강화:** 지금 CSP는 코드 실습 iframe과 Astro 인라인 스크립트 때문에 `script-src 'unsafe-inline'`을 허용한다. 해시 기반으로 좁히는 일은 후속 과제.

## 4. 비용
- 경로 B의 Worker·D1 한도는 §0 표와 `docs/COST_FREE_TIER.md`.
- 무료 플랜(경로 A): 정적 자산 요청은 **무료·무제한**(Worker 코드 없음). 버전당 파일 20,000개·파일당 25 MiB. 로컬에서 빌드하므로 Cloudflare 빌드 한도를 쓰지 않는다. 결제 수단은 등록하지 않는다.
- 비용이 생기는 경우: 사용자 도메인 구입, 유료 플랜 전환 — 둘 다 사전 승인. 자세한 내용 `docs/COST_FREE_TIER.md`.

## 5. 공개 전 점검표 — 지금 공개된 것과 남은 것

### 5-1. 지금 미리보기 주소에 있는 것 (2026-11-25 첫 배포, 모든 페이지 noindex)
| 화면 | 상태 |
|---|---|
| 홈·활용 사례·가이드 목록 | 시제품. **공개 가이드 0개**(실제 8개는 `in_review`라 포함되지 않음). 128개 주제는 '준비 중'으로만 표시 |
| 도구 비교·프롬프트·로드맵·업데이트 | 초안·'검증 필요' 라벨, 페이지에 `noindex`, 사이트맵 제외 |
| 코드 실습 | 동작. 격리 한계(페이지 이동·WebRTC)를 화면에 명시 |
| 질문 도우미 | 공개 문서가 없어 대부분 '모르겠습니다'('LLM 아님' 표시) |
| 내 공간 | 로컬 모드(이 브라우저에만 저장), 로그인 비활성 + "이 배포에는 서버 기능이 없어…" 안내(경로 A) |
| 관리자 | **DEMO**(권한 검사 없음, 가짜 문서), `noindex` |

### 5-2. `docs/QUALITY_RELEASE.md` 기준 아직 못 맞춘 것 (정식 공개 전)
- [ ] 승인된 공개 가이드 128개 — 현재 0개 (8개 `in_review`)
- [ ] Lighthouse 접근성 ≥ 90·성능 ≥ 85 측정 — 미측정
- [ ] 화면 낭독기·200% 확대 수동 접근성 검사, Firefox·Safari 검사 — 안 함(Chromium 자동 검사만)
- [ ] 회원 로그인·동기화 — 로컬 구현·권한 시험 8종·보안 검토 재현 시험 통과(`npm run e2e:worker`), 남용 방지 상한(§B·`docs/SECURITY_DATA_MODEL.md` §2-1). 남은 것: 경로 B 배포 승인, 실제 기기 패스키 확인, 선택 장치(WAF 규칙·Turnstile, §B-6). 관리자 콘텐츠 기능은 아직 없음(화면은 DEMO)
- [ ] 주간 업데이트 감지 — STEP 06
- [ ] 저장소·실습 파일 라이선스 결정 — 미정
- [ ] CSP 해시 기반 강화 — 후속(`unsafe-inline` 허용 중)
- [ ] 미리보기 환경 종합 확인(URL·검색·SEO·권한·접근성) — 헤더·404·주요 화면·실습은 확인함, 나머지 남음
- [ ] canonical·사이트맵 주소를 workers.dev로 고친 새 버전 업로드
- [ ] 정식 공개(색인 허용) 전 사용자의 **명시적인 프로덕션 공개 승인**과 증거(URL·버전 ID) 기록
- [x] 비공개 문서 노출 0건·비밀 키 0건 자동 검사, 보안 헤더(실제 적용 확인), 사이트맵 주소 검사, E2E·axe 자동 검사 — `npm run build:deploy`·`npm run test:all`

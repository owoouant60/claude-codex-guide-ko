# ADR-003 운영 기반: Cloudflare 무료 전체 스택

- 상태: **제안 — 사용자 확인 대기.** 본구현·계정 리소스 생성·배포 방식 변경은 확인 후.
- 작성: 2026-11-26 (개발 담당). 공식 문서 확인일: 2026-11-26(Cloudflare 정적 자산·Workers 업로드 관련은 2026-11-25).
- 입력: 사용자 방향(2026-11-26, `docs/STATUS.md`) — ① 대부분의 기능이 **실제로** 동작 ② **지속적으로** 사용 가능(무료 한도 안에서 멈추거나 일시 중지되지 않고 관리가 쉽게) ③ 온라인 공개는 **GitHub 기반이 아닌** Cloudflare 또는 더 나은 무료 범위.
- 대체·영향: `docs/ADR-002`(§2 Supabase, §3 GitHub CI, §4 승인 → GitHub PR 발행), `docs/SECURITY_DATA_MODEL.md`, `docs/COST_FREE_TIER.md`, `docs/DEPLOY_CLOUDFLARE.md`, STEP 03 계획(§8).

## 0. 결론 (한 줄)
**Cloudflare Workers(정적 자산 + Astro 어댑터로 `/api/*`만 서버) + D1 + 패스키 로그인(관리자는 DB 역할 확인, 선택으로 Cloudflare Access 추가) + Workers AI(무료 한도 안에서만, 넘으면 검색 기반으로 전환) + Cron Trigger(주간 출처 확인), 배포는 이 PC에서 `wrangler deploy`(사용자가 `wrangler login`), 콘텐츠 원본은 저장소 MDX 유지.**

이유: Cloudflare 무료 플랜은 한도를 넘으면 **과금이 아니라 그날 오류·차단**(다음 UTC 자정까지)이고, 문서에 **비활성 일시 중지·삭제 규정이 없다**(②). 정적 페이지는 정적 자산이라 **요청이 무료·무제한**이어서 서버 기능이 막혀도 사이트 읽기는 계속된다. 한 회사·한 명령으로 배포하고 GitHub가 필요 없다(③). 로컬 POC에서 핵심 위험(정적+서버 혼합, D1, 패스키, 서버 권한)을 **17/17 통과**로 확인했다(§7).

## 1. 판단 기준
1. 무료 한도와 **초과 시 동작**(과금 / 차단) 2. **일시 중지·삭제 정책** 3. 운영 부담(업체 수, 수동 작업) 4. Windows 개발 5. 보안(인증·권한을 어디서 강제하나) 6. 이 사이트 기능 적합성.

## 2. 후보 비교
| 기준 | **A. Cloudflare 무료 스택** | B. Supabase Free (+ Cloudflare 정적) | C. Neon Free (+ Cloudflare Workers) |
|---|---|---|---|
| DB 무료 한도 | D1: 일 읽기 500만 행·쓰기 10만 행, 계정 저장 5 GB, DB당 500 MB, DB 10개 | DB 500 MB, MAU 50,000, 이그레스 5 GB (`docs/SOURCES.md` 2026-11-23) | 프로젝트당 1 GB(전체 20 GB), 월 100 CU-시간, 자동 일시 정지 후 다음 쿼리에 자동 재개 |
| 초과 시 | **오류(다음 UTC 자정까지), 과금 없음.** 저장 5 GB 초과는 쓰기 차단 | 초과 시 동작 미검증(ADR-002) | 저장 초과 시 쓰기 차단, CU-시간 소진 시 다음 달까지 컴퓨트 정지 |
| **비활성 일시 중지** | 규정 없음(문서에 언급 없음) | **7일 저활동이면 일시 중지**, 대시보드에서 수동 재개(1년 이내) → 방향 ②와 충돌 | 일시 중지 없음("no restore step"), 5분 무활동 시 컴퓨트만 잠들고 자동 재개 |
| 인증 | 직접 구현(패스키 등) — POC로 확인 | 내장 Auth(이메일 발송 포함) | 없음 → 직접 구현 |
| 서버 실행 | Workers(같은 회사) | Edge Functions(별도) | 별도 서버 필요 → Workers + DB 연결 설정(두 업체) |
| 운영 부담 | 업체 1곳, `wrangler` 한 도구 | 업체 2곳, 일시 중지 감시 필요 | 업체 2곳, 연결 설정 |
| 보안 모델 | DB에 행 수준 보안(RLS) 없음 → **모든 권한을 Worker 코드에서 강제**(사용자 ID는 세션에서만) | Postgres RLS | Postgres RLS 가능 |
| Windows 개발 | `wrangler dev` 로컬(workerd+miniflare), 계정 없이 동작 — POC 확인 | Supabase CLI는 Docker 필요(이 PC에 Docker 없음) | 로컬 Postgres 필요 |
| **판단** | **추천** | 일시 중지가 ②와 정면 충돌 | DB만 해결, 서버·인증은 따로 필요 |

## 3. Cloudflare 무료 한도 (확인일 2026-11-26, 각 페이지 수정일)
| 제품 | 무료 범위 | 초과 시 | 쓰임 | 근거 |
|---|---|---|---|---|
| Workers | 일 100,000 요청(UTC 0시 초기화), **요청당 CPU 10 ms**, 메모리 128 MB, 하위 요청 50개, 계정당 Worker 100개 | 1027 오류(과금 없음), CPU 초과는 1102 오류 | `/api/*` | https://developers.cloudflare.com/workers/platform/pricing/ (11-18), https://developers.cloudflare.com/workers/platform/limits/ (11-19) |
| 정적 자산 | **요청 무료·무제한**, 버전당 파일 20,000개, 파일당 25 MiB | - | 모든 페이지 | https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/ (11-12) |
| D1 | 위 §2, 호출당 쿼리 50개, 결과 50 MB, **Time Travel 7일**(무료, 자동) | 오류(일 한도), 쓰기 차단(저장 한도) | 사용자·동기화·관리·감사 | https://developers.cloudflare.com/d1/platform/pricing/ (10-30), …/limits/ (11-20), …/reference/time-travel/ (11-20) |
| KV | 일 읽기 100,000·**쓰기 1,000**, 1 GB | 오류 | 쓰기가 적은 설정 캐시만(사용자 데이터에는 안 씀) | https://developers.cloudflare.com/kv/platform/pricing/ (11-24) |
| Workers AI | **일 10,000 Neurons**(무료·유료 플랜 공통) | 무료 플랜은 오류(UTC 0시까지). 일부 모델은 유료 결제 수단 필요 | 질문 도우미·프롬프트 다듬기 | https://developers.cloudflare.com/workers-ai/platform/pricing/ (11-18) |
| Cron Triggers | **계정당 5개**, 호출당 CPU 10 ms, 최근 100회 기록 | - | 주간 출처 확인 | https://developers.cloudflare.com/workers/configuration/cron-triggers/ (11-18) |
| Turnstile | 무료, 위젯 20개 | - | 가입·AI 요청 봇 차단 | https://developers.cloudflare.com/turnstile/plans/ (08-14) |
| R2 | 월 10 GB 등. **무료 초과분은 과금 예시가 있음**, 결제 수단 필요 여부는 문서에 없음 | 과금 가능 | **쓰지 않음**(백업은 이 PC로 내보내기) | https://developers.cloudflare.com/r2/pricing/ (10-30) |
| Vectorize | 가격 페이지엔 무료 열, Workers 가격 페이지는 "유료 플랜에서만" — **문서 충돌** | - | **쓰지 않음**(검색은 Pagefind·키워드) | https://developers.cloudflare.com/vectorize/platform/pricing/ (10-30) |
| Zero Trust Access | 무료 플랜 존재, **무료 사용자 수는 읽은 페이지에 없음**. 일회용 PIN은 Cloudflare가 메일 발송(비용 언급 없음) | - | 선택: 관리자 화면 앞단 | https://www.cloudflare.com/plans/zero-trust-services/ , https://developers.cloudflare.com/cloudflare-one/identity/one-time-pin/ (08-31) |

## 4. 기능별 설계
### (a) 선택 로그인 — 이메일 발송 비용 없는 방식
| 방식 | 비용·의존 | 장점 | 단점 | 판단 |
|---|---|---|---|---|
| **패스키(WebAuthn)** | 없음(라이브러리 `@simplewebauthn/server` 14.1.0, MIT) | 비밀번호·메일 없음, 피싱 방지, 이름 입력 없이 재로그인 | 기기를 모두 잃으면 복구 수단 없음 | **채택**(POC 통과) |
| OAuth(Google·GitHub) | 앱 등록·클라이언트 비밀값(Worker 비밀) | 익숙함, 계정 복구는 제공자 몫 | 외부 계정 의존, GitHub는 방향 ③ 취지와 어긋날 수 있음 | 후순위(요청 시 추가) |
| 이메일 링크 | 메일 발송 서비스 필요(비용·업체 추가) | 복구 쉬움 | 발송 비용·스팸 관리 | 제외 |
| Cloudflare Access 일회용 PIN | Cloudflare가 발송, 무료 사용자 수 미확인 | 관리자 보호에 적합 | 일반 사용자에 쓰기엔 사용자 수 제한 위험 | 관리자 선택 보강 |
- 세션: 32바이트 난수 토큰, **DB에는 SHA-256 해시만**, 쿠키 `HttpOnly; Secure; SameSite=Lax`, 30일, 로그아웃 시 삭제. 상태 변경 요청은 같은 출처 + JSON만(POC: 다른 출처 403).
- 복구 대책: 기기 2개 이상 등록 권장 화면, 데이터 내보내기(JSON), 로그인 없는 로컬 모드 유지.
- 삭제·내보내기: 계정 삭제 시 사용자 데이터 일괄 삭제, 내보내기 JSON(POC 통과).

### (b) 즐겨찾기·학습 진도·내 프롬프트 동기화
- 로그인 전: 지금처럼 이 브라우저(localStorage). 로그인 시 한 번 **합치기**(합집합) 후 서버(D1)가 기준. 모든 쿼리는 세션에서 얻은 `user_id`로만 범위를 정한다(요청 본문의 사용자 ID를 받지 않음).
- 쓰기 예산: 일 10만 행. 봇 가입 방지에 Turnstile, 사용자당 저장 개수 상한.

### (c) 관리자 — 서버 권한, 초안→검토→승인→공개, 감사 로그
- 권한: **역할은 D1 `users.role`에서만 읽는다**(브라우저 값 무시 — POC에서 쿠키·저장소 조작 후에도 403). 관리자 지정은 `wrangler d1 execute`(사용자 PC) 또는 기존 관리자만 가능. 선택: `/admin`·`/api/admin/*` 앞에 Cloudflare Access + Worker에서 `Cf-Access-Jwt-Assertion` 검증(JWKS `https://<팀>.cloudflareaccess.com/cdn-cgi/access/certs`, `iss`·`aud` 확인, https://developers.cloudflare.com/cloudflare-one/identity/authorization-cookie/validating-json/ 11-17).
- 감사 로그: 추가만 하는 표(`audit_log`), 수정·삭제 API 없음. D1에는 변경 불가 보장이 없으므로 주기적 내보내기로 보존.
- **GitHub PR 없이 공개하는 방법:** 정적 자산은 Worker를 거치지 않고 누구에게나 제공되므로, **승인 전 글은 빌드 산출물에 들어가면 안 된다**(런타임에 숨기는 방식은 불가). 그래서:
  1. 관리자가 웹 화면에서 승인 → D1 `publications`(글 ID·승인자·시각·버전)와 감사 로그에 기록.
  2. 이 PC에서 `npm run deploy`(예정): 원격 D1에서 승인 목록을 가져와 → 승인된 글만 `published`로 빌드(기존 빌드 차단 검사·비공개 노출 검사 그대로) → `wrangler deploy`.
  3. 즉 '승인'은 웹에서, '공개 반영'은 한 명령 재배포. 자동 재빌드는 Cloudflare에 Git 없이 빌드할 곳이 없어 제외.
- **원천 결정(2026-11-26, 단계 3 구현 — `docs/status/dev.md` (13)):**
  - 글 **내용**의 원천은 저장소 MDX(§4(f) 그대로). **승인 결정**(승인·반려·승인 취소, 누가·언제·어느 내용 판)의 원천은 D1 `publications` — 관리자 화면에서만 기록되고(서버가 `users.role` 확인), 추가만 한다.
  - MDX의 `editorial_status: published`·`approved_by`·`approved_at`은 **공개 화면용 복사본**이다. `npm run publish:apply`가 D1 결정에서 맞추고(승인 → `published`·`'관리자'`·승인일, 취소·반려 → `in_review`), `npm run deploy`의 게이트가 '공개 상태인데 같은 내용 판의 유효한 승인 기록이 없음'을 막는다. 두 곳이 어긋나면 D1이 이긴다(게이트가 빌드를 막거나 apply가 MDX를 고침).
  - 승인은 **내용 판 해시**에 묶는다(원문에서 위 세 필드를 뺀 것 + 그 글이 쓰는 저장소 파일 전부 — 본문 이미지·링크·`import`·`media`·실습 증거 파일·`docs/practice/<ID>/` 중 git이 추적하는 파일, 관리자 보안 검토 M-1·재확인 R-1 반영). 승인 뒤 글이나 그 파일이 바뀌면 다시 승인해야 공개된다.
  - 배포 빌드는 게이트를 거친 글 묶음만 만든다: `npm run deploy`가 게이트 통과 기록(공개 글 ID → 내용 판)을 남기고, 배포 빌드가 앞뒤로 대조한다. 다른 글 폴더(`GUIDES_DIR`)·게이트 뒤 변경·게이트를 거치지 않은 빌드는 실패(M-2·L-6).
  - `approved_by`에는 사람 이름 대신 역할 이름(`관리자`)만 — 공개 페이지에 보이고, 표시 이름은 비공개로 약속했기 때문. 실제 결정한 계정·표시 이름은 D1에만(관리자 화면에서만 보임).
  - 관리자 화면 목록·검토용 원문은 배포 때 D1 `guide_manifest`에 올린다. 공개 전 원문은 정적 산출물·Worker 번들에 넣지 않는다(빌드 검사가 Worker 번들까지 비공개 문장을 찾는다).
  - Cloudflare Access는 쓰지 않는다(선택 사항, 사용자 결정 2026-11-26).

### (d) AI 질문 도우미·프롬프트 생성
- Workers AI 일 10,000 Neurons 안에서만. 모델별 Neuron 소모는 구현 때 측정(미확인). **유료 결제가 필요한 모델 제외.**
- 예산 장치: D1에 일별 사용량 기록 → 80% 도달 또는 AI 오류 시 **기존 검색 기반 답변으로 자동 전환**(화면에 표시). 사용자·IP별 요청 제한, Turnstile.
- 프롬프트 주입 대응: 공개 문서 발췌만 근거로 넣고 사용자 질문은 '데이터'로 구분, 도구 호출 없음, 출력은 텍스트로만 표시, 근거 링크 필수, 'AI 생성' 표시. 근거가 없으면 '모르겠습니다'.
- 서버 측 검색: 빌드 때 공개 문서 조각 색인(JSON)을 Worker에 포함하거나 D1 전문 검색 — D1의 FTS5 지원은 **미확인**(구현 때 확인).

### (e) 주간 출처 변경 감지
- Cron Trigger(5개 중 1개) → 출처 목록(빌드 때 생성한 JSON 또는 D1)을 나눠 확인: 상태 코드·최종 URL·ETag/Last-Modified·본문 앞부분 해시 → 바뀐 것만 D1 `source_checks`에 '검토 필요'로 쌓고 관리자 큐에 표시. **외부 내용을 사실로 자동 반영하지 않는다.**
- 제약: 무료 Cron 호출당 **CPU 10 ms·하위 요청 50개** → 한 번에 40개 이하, 매일 나눠 돌려 주 1회 전체를 도는 방식. 해시 계산 CPU가 위험 — 구현 때 측정.

### (f) 콘텐츠 원본: **저장소 MDX 유지**
- 이유: 버전 기록·빌드 차단 검사·렌더 검사·검색 색인(Pagefind)이 이미 MDX 기준, 승인 전 글이 공개 산출물에 섞이지 않게 하는 구조가 정적 빌드에 맞다. DB는 상태·승인·사용자 데이터만.

## 5. 배포·운영
| 항목 | 방법 | 비고·미확인 |
|---|---|---|
| 배포 | 이 PC에서 `wrangler deploy`(Git 불필요). 사용자가 직접 `wrangler login`(브라우저 OAuth, `--device` 가능). API 토큰·비밀을 저장소에 두지 않음 | https://developers.cloudflare.com/workers/wrangler/commands/general/ (09-02). 대시보드 업로드로는 Worker 코드·DB 연결을 올릴 수 없음 |
| 기존 주소 유지 | `wrangler` 설정의 이름을 `claude-codex-guide-ko`로 두고 배포 | **같은 이름 배포가 대시보드로 만든 Worker를 대체하고 주소를 유지하는지 문서에 없음**(미확인) — 첫 배포 때 확인, 안 되면 새 이름 + `SITE_URL` 변경 |
| DB 변경 | `wrangler d1 migrations create/apply --local/--remote`(적용 후 백업 자동 캡처) | https://developers.cloudflare.com/workers/wrangler/commands/d1/ (04-23) |
| 백업·복원 | Time Travel 7일(`wrangler d1 time-travel restore --timestamp`), 주 1회 `wrangler d1 export --remote --output` → 이 PC에 보관 | R2 백업은 과금 위험으로 제외 |
| 비밀 | 패스키는 비밀값 불필요. OAuth·Access를 쓰면 `wrangler secret put`, 로컬은 `.dev.vars`(이미 `.gitignore`) | https://developers.cloudflare.com/workers/configuration/secrets/ (11-21) |
| 무료 한도 감시 | 관리자 화면에 D1 기록 기반 일별 사용량(AI Neuron·쓰기 수), Cloudflare 대시보드 분석, Workers Logs(일 20만 건, 3일 보관) | 결제 수단을 등록하지 않으면 초과 시 과금 대신 오류 |
| 장애 시 물러나기 | 정적 페이지는 그대로(정적 자산 무료·무제한). API 실패(1027·1102·D1 오류) 시 화면은 로컬 모드·검색 기반으로 전환하고 안내. 배포 문제는 대시보드 Rollback(최근 100개 버전), DB는 Time Travel | |
| 보안 헤더 | `_headers`는 **Worker가 만든 응답에 적용되지 않음** → API 응답 헤더는 코드에서 붙임(POC 적용) | https://developers.cloudflare.com/workers/static-assets/headers/ (11-12) |
| 어댑터 주의 | Cloudflare 어댑터가 빌드 설정에 `SESSION`(KV)·`IMAGES` 바인딩을 자동 추가 — 쓰지 않으면 `sessionKVBindingName`·`imageService` 옵션으로 끄거나 맞춤(구현 때 확인) | POC 빌드 결과 `dist/server/wrangler.json` |

## 6. 비용 위험 (최악의 경우)
- **결제 수단을 등록하지 않는 한** 무료 플랜은 초과 시 과금되지 않고 그날 API가 실패한다 → 최악: 서버 기능(로그인·동기화·AI)이 UTC 0시까지 멈춤, 정적 읽기는 정상.
- 과금이 생길 수 있는 경우: 결제 수단 등록·유료 플랜 전환, R2 무료 초과, 유료 전용 AI 모델 — 모두 쓰지 않거나 사전 승인.
- 악용: 봇 가입으로 D1 쓰기 한도 소진 → Turnstile·요청 제한·사용자당 상한.
- CPU 10 ms 초과(1102): 패스키 검증·AI 응답 처리의 실제 CPU 시간은 **미측정**(로컬 `wrangler dev`는 CPU 한도를 재지 않음) — 첫 배포 후 Workers Logs의 CPU 시간으로 확인, 넘으면 처리 분할.

## 7. POC (로컬, 계정 없이) — `experiments/cloudflare-poc/`
운영 빌드와 분리된 작은 Astro 앱(자체 `package.json`): `@astrojs/cloudflare` 14.4.9(MIT, peer astro ^7.4.0), `wrangler` 4.168.0(MIT/Apache-2.0), `@simplewebauthn/server` 14.1.0·`browser` 14.0.0(MIT). 실행: `npm run build && node poc-test.mjs`(Chromium 가상 인증기, 로컬 D1).

| 확인 | 결과 |
|---|---|
| 어댑터 빌드: 정적 페이지 사전 렌더(`dist/client`) + `/api/*` Worker(`dist/server`) | 통과. 빌드 27.6초, 서버 번들 1.16 MB(압축 271 KB) |
| D1 마이그레이션 적용(로컬) | 통과(9.8초) |
| `wrangler dev` 로컬 기동(계정·로그인 없음) | 통과(5.8초) |
| 정적 페이지 200 / 다른 출처 POST 거부 | 통과 / 403 |
| 로그인 전 `/api/me` | 401 |
| 패스키 가입(가상 인증기) → 세션 | 통과, 옵션+검증 왕복 392 ms. SimpleWebAuthn이 workerd에서 `nodejs_compat` 없이 동작 |
| D1 쓰기·읽기(즐겨찾기) | 통과(쓰기 78 ms, 읽기 61 ms) |
| 일반 사용자 → 관리자 API | **403** |
| 브라우저에서 역할 조작(쿠키·저장소 `role=admin`) 후 | 여전히 403 |
| 로그아웃 → 401, 패스키 재로그인(이름 입력 없이) | 통과(169 ms) |
| 내보내기 | 통과 |
| DB에서 역할 부여 후 관리자 승인 + 감사 로그 | 통과 |
| 계정 삭제 → 401, 즐겨찾기 삭제 확인 | 통과 |
| 로컬 지연 `/api/me` 20회 | 중앙값 26 ms, 최대 36 ms |
| **합계** | **17/17 통과** (`docs/evidence/adr-003/poc-result.json`) |

**POC가 증명하지 않은 것:** 실제 Cloudflare에서의 CPU 시간(10 ms 한도), 실제 배포·같은 이름 Worker 대체, 본 사이트 전체(Pagefind·빌드 검사·`_headers`)를 어댑터로 빌드했을 때의 산출물 구조(`dist` → `dist/client`로 바뀜 — 검사 스크립트 경로 수정 필요), Cloudflare Access 실물, Workers AI·Cron.

## 8. 이행 계획 (확인 후)
| 단계 | 내용 | 사용자 확인·작업 |
|---|---|---|
| 0 | 이 ADR 확인 | **사용자: 추천안 확인** |
| 1 | 로컬 본구현: 본 사이트에 어댑터 적용(정적 페이지 유지, 검사 스크립트를 `dist/client` 기준으로), 로그인·동기화 API, E2E를 `wrangler dev`로 | - |
| 2 | 첫 배포 | **사용자: `wrangler login`(자기 브라우저), D1 생성 승인, 첫 `wrangler deploy` 승인** — 기존 Worker 이름·주소 유지 확인 |
| 3 | 관리자 워크플로(승인 → `publications`·감사 로그) + `npm run deploy` 한 명령 — **로컬 구현·시험 끝(2026-11-26)**, 운영 반영은 마이그레이션 `0003`·첫 승인 후 | Access는 쓰지 않음(사용자 결정) |
| 4 | AI 질문 도우미(예산 장치·자동 전환) | **사용자: AI 사용 여부 결정** |
| 5 | 주간 출처 확인(Cron) | - |
| 6 | 운영 장치: 백업 명령, 사용량 화면, 운영 설명서 — **로컬 구현·시험 끝(2026-11-26)**: `npm run backup`(복원 확인·30일 정리), `/admin/` 사용량(80% 경보), `docs/RUNBOOK.md` | 정기 백업 실행(작업 스케줄러)은 사용자 승인 |

**사용자가 직접 할 일:** 추천안 확인, 이 PC에서 `wrangler login`, Cloudflare 리소스(D1 등) 생성·배포 승인, 결제 수단 등록하지 않기(과금 차단), (선택) Access 설정, AI 사용 결정.

**바꿔야 할 기존 문서(확인 후):** `docs/ADR-002`(Supabase·GitHub CI·PR 발행 → 이 ADR로 대체 표시), `docs/SECURITY_DATA_MODEL.md`(Postgres RLS → Worker 코드 권한 + D1 스키마, 권한 시험 8종을 D1·API 기준으로), `docs/COST_FREE_TIER.md`(Supabase·GitHub 행 → Cloudflare D1·AI·Cron), `docs/DEPLOY_CLOUDFLARE.md`(대시보드 업로드 → `wrangler deploy`), STEP 03 계획(`docs/PLAN_STEP01.md` §5·§9, `prompts/03_AUTH_ADMIN_DATA.md` 해석).

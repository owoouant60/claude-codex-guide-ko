# 데이터 모델·권한·위협 모델·개인정보 (ADR-003: Cloudflare Workers + D1)

- 상태: **단계 1 로컬 구현·자동 시험 완료(배포 전).** 스키마는 `migrations/0001_init.sql`, 서버는 `src/server/`, 권한 시험은 `tests/e2e-worker/`(`npm run e2e:worker`).
- 이전 초안(Supabase Postgres + RLS, STEP 01)은 ADR-003으로 **대체**되었다. 그 SQL은 실행한 적이 없고 git 기록에만 남긴다(`docs/ADR-002` 상단 표시 참고).
- 근거: ADR-003 §4·§7(로컬 POC 17/17), Cloudflare D1·Workers 공식 문서(`docs/ADR-003` 확인일 표)

## 1. 공개 경계
| 영역 | 데이터 | 저장 위치 | 접근 |
|---|---|---|---|
| 공개 | `published` 가이드, 검색 인덱스, 사이트맵, 업데이트 이력 | 정적 자산(Workers static assets) | 누구나 |
| 개인 | 표시 이름, 패스키 공개키, 즐겨찾기, 학습 진도, 내 프롬프트 | D1(`users`·`credentials`·`favorites`·`progress`·`prompts`) | 본인 세션만 (`/api/me`·`/api/sync`) |
| 관리 | 감사 로그 | D1 `audit_log` | DB에서 관리자로 지정된 계정만 (`/api/admin/audit`, 읽기 전용) |
| 비밀 | 세션 토큰 원문 | 브라우저 쿠키(`HttpOnly`)에만. DB에는 SHA-256 해시 | 서버만 |

- **로그인 전·정적 배포:** 즐겨찾기·학습 진도·내 프롬프트·화면 설정은 이 브라우저(`localStorage`)에만 저장한다. 정적 배포(대시보드 업로드)에는 서버가 없어 화면이 `/api/health` 실패로 알아채고 '로그인 (준비 중)'을 비활성으로 둔다.
- **로그인 시 합치기:** 처음 로그인할 때 한 번 이 브라우저의 기록과 계정 기록을 합친다(합집합, 같은 프롬프트 ID는 서버 것 유지). 그 뒤로는 서버가 기준이고, 페이지를 열 때 서버 값을 받아 이 브라우저에 쓴다.
- 화면 설정(테마·밀도)은 서버로 보내지 않는다.

## 2. 권한 판단 원칙
- D1에는 행 수준 보안(RLS)이 없다. 그래서 **모든 개인 쿼리는 세션에서 얻은 `user_id`로만 범위를 정한다.** 요청 본문·주소의 사용자 ID는 어디서도 읽지 않는다(`src/server/data.ts`).
- 역할은 항상 DB의 `users.role`에서 읽는다. 가입은 언제나 `role = 'user'`로 만든다. 브라우저가 보낸 역할 값(본문·쿠키·헤더·저장소)은 읽지 않는다.
- **관리자 지정은 소유자가 DB에서 직접 한다**(`wrangler d1 execute DB --remote --command "UPDATE users SET role='admin' WHERE id='…'"`, 사용자 승인 후). API로 관리자를 지정하는 경로는 없다.
- 상태를 바꾸는 요청(POST·PUT·PATCH·DELETE)은 **같은 출처(Origin 헤더 일치) + JSON 본문**만 받는다. 다른 사이트의 폼·이미지·`no-cors` 요청으로는 보낼 수 없다(+ 쿠키 `SameSite=Lax`).
- 세션: 32바이트 난수, 쿠키 `sid`(`HttpOnly; Secure; SameSite=Lax; Path=/`, 30일). 로그아웃·계정 삭제 시 DB에서 지운다. 패스키 챌린지는 5분·한 번만(`chal` 쿠키, `Path=/api/auth; SameSite=Strict`).
- 패스키: SimpleWebAuthn(서버 검증), 발견 가능한 자격 증명(이름 입력 없이 재로그인), 서명 횟수 검사(복제 의심 거부). rpID·origin은 요청 주소에서 정한다.
- API 응답은 모두 `cache-control: no-store`, `nosniff`, `x-robots-tag: noindex`, CSP `default-src 'none'`. 내부 오류 내용은 응답에 넣지 않는다.

## 3. 스키마 (`migrations/0001_init.sql`, D1/SQLite)
| 표 | 열(요약) | 비고 |
|---|---|---|
| `users` | `id`, `display_name`(40자), `role`(`user`·`admin`), `created_at` | 이메일·비밀번호 없음 |
| `credentials` | `id`(자격 증명 ID), `user_id`, `public_key`, `counter`, `transports`, `created_at`, `last_used_at` | 공개키만 저장 |
| `sessions` | `token_hash`(SHA-256), `user_id`, `created_at`, `expires_at` | 토큰 원문 없음 |
| `auth_challenges` | `id`, `challenge`, `purpose`, `user_id`, `display_name`, `expires_at` | 만들 때 만료분 정리 |
| `favorites` | (`user_id`, `guide_id`), `created_at` | 상한 500 |
| `progress` | (`user_id`, `step_id`), `done_at` | 상한 500 |
| `prompts` | (`user_id`, `id`), `title`(80자), `tool`, `text`(20,000자), `created_at` | 상한 100. 키에 `user_id`가 있어 다른 계정과 ID가 겹쳐도 섞이지 않음 |
| `audit_log` | `id`, `actor_id`, `action`(`register`·`login`·`delete-account`), `target`, `detail`, `at` | 추가만. 수정·삭제 API 없음 |

- 입력 검사·상한은 `src/lib/syncData.ts` 한곳에서 정하고 서버가 받은 값을 다시 거른다(브라우저 검사는 편의일 뿐).
- 쓰기는 저장된 값과의 **차이만** 기록한다(D1 무료 일 쓰기 100,000행 절약).
- 계정 삭제: 개인 데이터·패스키·세션을 한 번에 지운다(`DELETE /api/me`). 감사 로그에는 사용자 ID와 '삭제'만 남는다.
- 관리자 콘텐츠 기능(초안·검토·승인 표)은 **아직 없다.** 만들 때 이 문서와 권한 시험을 먼저 늘린다.

## 4. 권한 시험 8종 (자동, `tests/e2e-worker/permissions.spec.ts`, 하나라도 실패하면 출시 차단)
실제 Worker·로컬 D1·가상 인증기(패스키)로 `wrangler dev`에서 돌린다. 공격자처럼 브라우저 밖에서 요청을 직접 만든다.

| # | 시험 | 기대 | 결과 |
|---|---|---|---|
| 1 | 비로그인으로 개인·관리자 API(읽기·합치기·교체·삭제) | 모두 401 `login-required` | 통과 |
| 2 | 다른 계정의 데이터 읽기(주소에 `user_id` 끼우기, 내보내기, 추측 경로) | 내 데이터만 / 404 | 통과 |
| 3 | 다른 계정 데이터 수정·삭제(같은 프롬프트 ID로 덮어쓰기, 본문에 `user_id`, 빈 목록, 계정 삭제에 남의 ID) | 상대 데이터 그대로, 내 것만 바뀜 | 통과 |
| 4 | 일반 사용자의 관리자 API | 403 `forbidden` | 통과 |
| 5 | 브라우저 역할 조작(가입 요청 `role:'admin'`, 쿠키·헤더·저장소) | 역할 `user`, 관리자 API 403 | 통과 |
| 6 | 다른 출처·출처 없음·JSON 아닌 상태 변경(세션 있음), 다른 출처 페이지의 `no-cors` 요청 | 403 `bad-origin` / 415 `json-only`, 데이터 그대로 | 통과 |
| 7 | 위조 세션(임의 값·긴 값·SQL 문자열·DB의 해시 값), 만료 세션 | 401 | 통과 |
| 8 | 로그아웃·계정 삭제 후 같은 토큰 재사용 / DB에서만 관리자 지정 → 감사 로그 | 401 / 지정 후 200, `register`·`login`·`delete-account` 기록, 감사 로그 수정 경로 없음 | 통과 |

결과 기록: `docs/status/dev.md`(실행 명령·통과 수). 흐름 시험(`tests/e2e-worker/account.spec.ts`): 가입·합치기·두 기기 동기화·로그아웃·재로그인·내보내기·계정 삭제·복제 패스키 거부·'이 브라우저 데이터 삭제'가 서버 기록을 지우지 않음.

빌드 검사(모든 빌드, `scripts/verify-build.mjs`): 산출물·Worker 번들에 비밀 키·토큰 패턴 0건, 페이지·검색 인덱스·사이트맵에 비공개 문서 0건, noindex 페이지 사이트맵 제외. 서버 경로 단위 시험: `tests/unit/server-api.test.ts`.

## 5. 위협 모델 (요약)
| 위협 | 대상 | 대응 | 검증 |
|---|---|---|---|
| 타 사용자 데이터 열람·수정 | 개인 표 | 세션 `user_id`로만 범위, 본문·주소 ID 무시, 복합 키(`user_id`, `id`) | §4-2·3 |
| 관리자 권한 상승 | 감사 로그 | 역할은 DB에서만, 가입은 항상 `user`, 지정 API 없음 | §4-4·5·8 |
| CSRF | 상태 변경 API | Origin 일치 + JSON만 + `SameSite=Lax` | §4-6 |
| 세션 탈취·위조 | 쿠키 | `HttpOnly`·`Secure`, DB에는 해시, 30일 만료, 로그아웃·삭제 시 폐기 | §4-7·8 |
| 패스키 복제 | 자격 증명 | 서명 횟수 검사(뒤처지면 거부) | 흐름 시험 |
| 비밀 키 유출 | 토큰·설정 | 비밀 값 없음(패스키·세션은 DB 해시), 빌드 후 키 패턴 검사 | 빌드 검사 |
| 미승인 콘텐츠 노출 | 초안 | `published`만 빌드, 빌드 후 검사 | 빌드 검사 |
| XSS | 내 프롬프트 | 텍스트로만 렌더링(React), 사이트 CSP, API CSP `default-src 'none'` | 기존 E2E |
| 실습 코드의 상위 문서 접근 | 코드 실습 | `sandbox="allow-scripts"`, `srcdoc`+CSP, `postMessage` 출처 검사 | 기존 E2E |
| 공급망 | npm 의존성 | lockfile, 정확한 버전 고정, 의존성 최소(SimpleWebAuthn·Cloudflare 어댑터·wrangler) | `npm audit` |
| 비용 악용 | Workers·D1 | 무료 플랜은 초과 시 과금 대신 오류. 차이만 쓰기, 본문 상한, 화면은 로컬 모드로 물러남 | `docs/COST_FREE_TIER.md` |
| 계정 분실 | 패스키 | 기기 2대 이상 권장 안내, 계정 데이터 내보내기, 로그인 없는 로컬 모드 | 화면 안내 |

알려진 한계: 여러 기기에서 **동시에** 같은 종류(예: 즐겨찾기)를 고치면 마지막에 저장한 기기의 목록이 남는다(종류별 교체). 페이지를 열 때마다 서버 값을 받아 와 대부분 피한다. 요청 횟수 제한(레이트 리밋)은 아직 없다(무료 한도 초과 시 오류로 멈춤).

## 6. 개인정보 최소화
- 수집: 표시 이름(필수, 다른 사람에게 보이지 않음), 패스키 공개키·사용 시각, 즐겨찾기, 학습 진도, 내 프롬프트. 이메일·비밀번호·IP·User-Agent는 저장하지 않는다.
- 사용자 권리: 내 공간에서 계정 데이터 JSON 내보내기와 계정 즉시 삭제. 이 브라우저 기록 내보내기·삭제는 따로 있다.
- 고지: 내 공간 계정 칸과 개인정보 안내 페이지(`/privacy/`)에 저장 항목·위치·삭제 방법·외부 처리자(Cloudflare)를 적는다.

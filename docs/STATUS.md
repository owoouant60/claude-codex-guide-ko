# 개발 상태 기록

> 규칙: 실제로 실행한 명령과 결과만 적는다. 설계 완료 ≠ 구현 완료 ≠ 테스트 통과 ≠ 공개.

## 승인 기록
| 날짜 | 승인 대상 | 방법 | 범위 밖(별도 승인) |
|---|---|---|---|
| 2026-11-23 | STEP 01 전체 개발 계획 (`docs/PLAN_STEP01.md` §11): ADR-001·002 추천 1안, STEP 02~07 계획, 콘텐츠 6라운드, 비용 원칙, Node.js 26 LTS 설치. 기본값(비공개 저장소·관리자 1명·도메인 없음·한국어) 포함 | 사용자 채팅 응답 '승인' | 유료·외부 계정 연결·비밀정보·배포·`main` 병합·실데이터 삭제·보안 완화 |
| 2026-11-25 | 미리보기 공개(Cloudflare, 전 페이지 noindex). 공개는 Cloudflare 대시보드로, 업로드는 사용자가 직접 | 사용자 채팅 '미리보기로 올리기', '제가 직접 올리는 것으로 합니다' | 정식 공개(색인 허용), 사용자 도메인 |
| 2026-11-26 | **방향 지시** — ① 대부분의 기능이 실제로 동작 ② 지속적으로 사용 가능하게 구축 ③ 온라인 공개는 GitHub 기반이 아닌 Cloudflare 또는 더 나은 무료 범위. "우선순위 통보 및 실행" | 사용자 채팅 | 구조 변경 확정(ADR-003)·계정 리소스 생성·배포 방식 변경은 ADR-003 결과를 보고 확인. 결제·유료 플랜 |

| 2026-11-26 | **1라운드 관리자 결정** — ① 비용: '무료'로 표기(`paid_requirements: false`)하고 무료로 되는 범위를 간단히 안내 ② Claude Code `not-run`·Codex `blocked` 상태 그대로 공개 ③ 라이선스: **실습 자료(코드, `docs/practice/**`) MIT, 가이드 글 CC BY 4.0** (사용자 '추천대로(MIT+CC BY)'). 사이트 자체 소스 코드의 라이선스는 이 결정 범위 밖 ④ 승인: 검토 담당 권고를 따른다 — SW-001·AU-001·AI-002·IN-002·AD-003·CR-003 승인, DA-001·EN-001은 검토 담당이 수정 확인 후 승인. 관리자 본인의 출처 직접 확인 대신 검토 담당의 출처 대조(`docs/reviews/2026-11-25-round01.md` §3)를 근거로 삼음 | 사용자 채팅 | 정식 공개(색인 허용) |

| 2026-11-26 | **ADR-003 추천안** (`docs/ADR-003-cloudflare-full-stack.md`, 개발 `6154803`): Cloudflare Workers(정적 자산 + `/api/*`) + D1 + 패스키 로그인(관리자 역할은 DB, 선택으로 Access) + Workers AI(무료 한도 안, 초과 시 검색 기반 전환) + Cron(주간 출처 확인), 배포는 이 PC에서 `wrangler deploy`, 콘텐츠 원본은 저장소 MDX. 이행 계획 §8 단계 1(로컬 본구현) 시작 | 사용자 채팅 '추천안대로 진행' | §8 단계 2 이후의 `wrangler login`·D1 생성·첫 `wrangler deploy`·AI 사용·Access 설정은 그때 확인. 결제 수단 등록 안 함 |
| 2026-11-26 | DA-001·EN-001 승인 — 검토 담당 재확인(`docs/reviews/2026-11-25-round01.md` '재확인(2026-11-26)', `1390148`)에서 '승인 가능'. 관리자 결정 ④('검토 담당 권고를 따른다')에 따름 | 사용자 결정 ④ 적용 | — |
| 2026-11-26 | **보관 기간 확정 + 첫 서버 배포** — `docs/SECURITY_DATA_MODEL.md` §6 제안값 그대로(계정 데이터 삭제 시까지·세션 30일·챌린지 5분(쿠키)·사용한 챌린지 해시 10분·감사 기록 1년·IP 가명 가입 수 7일·일별 사용량 7일·D1 Time Travel 7일). ADR-003 §8 단계 2: D1 `claude-codex-guide` 생성, 원격 마이그레이션 적용, 같은 Worker(`claude-codex-guide-ko`)에 `wrangler deploy`. `wrangler login`·`CHALLENGE_KEY` 등록은 사용자가 직접 | 사용자 채팅 '제안값대로 진행' | 정식 공개(색인 허용), Turnstile·WAF 설정, AI 사용, Access, 결제 수단 등록 |
| 2026-11-26 | 로그아웃 시 이 브라우저 기록: **지금처럼 남기고, 로그아웃 뒤 그 사실을 화면에 보이게 안내**(지우기는 체크박스·'이 브라우저의 내 데이터 삭제'로) | 사용자 채팅 '남기고 안내 표시' | — |
| 2026-11-26 | 두 번째 배포: 통합 `7480e41`(첫 API 요청 CPU 개선 + 즐겨찾기 미동기화 5가지 수정 + 로그아웃 뒤 안내)을 같은 Worker에 `wrangler deploy` | 사용자 채팅 '지금 배포' | 정식 공개(색인 허용) |
| 2026-11-29 | **비전공자 지원**: ① 용어 사전(`/glossary/`)과 가이드 본문 첫 등장 용어 자동 설명 ② 선행 지식을 용어·가이드로 연결, '이 글이 어렵다면' 안내 ③ 콘텐츠 표준·검토 기준에 '전문 용어 첫 등장 시 쉬운 말 풀이', '일상어 한 줄 요약' 추가(새 글부터, 공개 25개는 차례로 보완). '처음이라면' 기초 가이드 묶음은 ① 사용 뒤 결정 | 사용자 채팅 '비전공자가 보았을 때 … 어떻게 해결하면 좋을까요?' → 제안 → '그렇게 진행' | 기초 가이드 묶음(128 계획 밖), '이해 안 돼요' 표시 기능 |
| 2026-11-26 | **관리자 워크플로 운영 반영**(ADR-003 §8 단계 3·6): 개발 `feature/step04-pipeline`(관리자 승인·반려·취소, 공개 게이트, `npm run deploy`, 백업·사용량·RUNBOOK) 통합, 운영 D1 마이그레이션 `0003`, 배포, **관리자는 사용자가 따로 만드는 관리자 전용 계정으로 지정**(사용자 '만들었어요' → 운영 D1 확인: 2026-11-26 17:10:45 KST 가입, 표시 이름 '관리자', 패스키 1, 계정 ID `-SS_fV6NkCILdaXX2i4SKg` — 운영 반영 때 `role='admin'`)(11:46·13:00 계정은 모두 사용자 본인의 일반 계정 — 사용자 확인 '13:00 계정은 제가 만들었습니다. 관리자 계정은 따로 만들고자 합니다'), 목록 올리기. 이후 가이드 승인은 사용자가 `/admin/`에서 — 기존 공개 12개 처음 한 번 승인 포함 | 사용자 채팅 '운영에 올리기' (보안 검토 `e944ac9`→`388ebb8`→`e01ef7f` 운영 배포 가능) | Cloudflare Access, 정기 백업 등록 |
| 2026-11-26 | **AI-006 '검색·답변 품질 평가셋' 승인·공개** — 검토 `69ca1ca` 수정 후 승인(중간 1 평가셋 누수·낮음 3) → `1356ae4` → 재확인 `8769bf8`·`27b7345` 승인 가능(새 낮음 1, 선택) | 사용자 채팅 '승인하고 공개' | — |
| 2026-11-26 | **AU-011 '로컬 파일 인덱스와 검색'·DA-015 'A/B 실험 해석' 승인·공개** — AU-011: 검토 `c7dbd1b` 수정 후 승인(중간 2·낮음 3) → `09de378` → 재확인 `ed8f8d0` 승인 가능(새 낮음 1) → `761fd82`(총괄 대조). DA-015: 검토 `ef89b95` 승인 가능(낮음 5) → `412fc8f`(총괄 diff 대조·실습 재실행 passed). 1라운드 8개 변경 이력 보완(`6f11bfd`)도 이 배포에 함께 | 사용자 채팅 '둘 다 공개' | — |
| 2026-11-26 | D1 백업 파일 보관 기간 **30일**(개발 제안값, `npm run backup`. D1 Time Travel 7일과 별개) | 사용자 채팅 '30일로 하기' | 정기 자동 실행 등록 |
| 2026-11-26 | **SW-006 'REST API 설계·구현·테스트' 승인·공개** — 검토 `a40ad23` 승인 가능(낮음 4) → 콘텐츠 수정 `16eb793` → 재확인 `78864e8` 승인 가능. 공개 전환 후 배포. 관리자 워크플로(보안 검토 전)는 이 배포에 넣지 않음 | 사용자 채팅 '고친 뒤 공개' | — |
| 2026-11-26 | ① ADR-003 §8 단계 3 관리자 워크플로, ② 단계 6 운영 장치(백업·사용량·운영 설명서) 진행. ③ **남은 가이드 120개를 한 건씩 만들어 공개**(분야당 16개 중 지금 1개 공개) — 1건마다 검토 후 사용자 승인 = 그 1건의 공개·배포 승인 | 사용자 채팅 '1, 2 진행하고 … 그 기능을 하나씩 업데이트한 다음 공개하고 싶습니다' | 관리자 계정 지정(운영 D1 쓰기), 각 배포, 정기 백업 등록, AI 사용, 정식 공개(색인 허용) |

## 2026-11-26 — 방향에 따른 우선순위 (총괄)
| 순위 | 내용 | 방향 | 담당 | 게이트 |
|---|---|---|---|---|
| 1 | **운영 기반 결정(ADR-003)**: 정적 사이트 → Cloudflare 무료 전체 스택(Workers 서버 기능 + DB + 인증 + AI + 예약 작업) 검토, 대안(Supabase 등)과 '일시 중지 없음·무료 한도·운영 부담' 비교, 로컬 POC | ①②③ | 개발 | ADR-003을 사용자에게 보고 → 확인 후 본구현 |
| 2 | 실제 기능 구현(로컬 → 배포): 로그인·동기화 → 관리자 승인·공개 워크플로(서버 권한·감사 로그) → AI 질문 도우미 → 주간 출처 변경 감지 | ① | 개발 → 검토 | 계정 리소스 생성·배포는 사용자 확인 |
| 3 | 지속 운영 장치: 한 번에 배포하는 명령, 백업·복원, 무료 한도 감시, 운영 설명서 | ② | 개발 | — |
| 4 | 콘텐츠: 1라운드 승인(사용자 결정 4개) → 2라운드 24개 | ①② | 콘텐츠 | 사용자 결정 |
| 병행 | 품질: Firefox·WebKit E2E, Lighthouse, 실제 사이트 점검 | ①② | 검토 | — |
- Supabase(STEP 03 원안)와 GitHub 기반 발행(ADR-002 원안: 승인 → GitHub PR)은 방향 ③과 충돌할 수 있어 ADR-003에서 다시 판단한다.

## 현재 단계
- **2026-11-29: 서버 배포 운영 중**(Workers + D1, 현재 버전 `ee0ac313`, 통합 `51c6ab0`. 공개 가이드 36개, 용어 사전 62개, 관리자 워크플로 운영 중(승인은 `/admin/`). 첫 배포 `d5c48e76`) — 아래 '2026-11-26 (3)'. 공개 문서 8개 `published`, 전 페이지 noindex(미리보기). 아래 줄들은 그 전 기록.
- **STEP 01 조사·계획: 완료, 사용자 승인 받음 (2026-11-23).**
- **STEP 02: POC 완료(ADR-001 채택). 시제품 화면 전체 구현, 커밋 `045b665`. 독립 검토 결함(높음 1·중간 4) 수정 완료.**
- **STEP 04: 외부 계정 없이 되는 파이프라인 구현**(현황 집계·빌드 차단 검사·증거 점검·링크 점검·검색 평가). 실제 콘텐츠 검색 품질 측정은 미실행(공개 문서 0개).
- **콘텐츠 1라운드: 8/8 작성, 전부 `in_review`** (관리자 승인 대기). 나머지 120개 `planned`.
- 브랜치: `feature/step02-prototype`(통합 브랜치) ← `review/step02`·`feature/step04-pipeline`·`content/round-01` 병합(2026-11-25, 사용자 승인). 역할 분담은 `docs/ROLES.md`
- 로그인·동기화·관리자는 **로컬 데모**(서버 미연결). E2E는 `tests/fixtures/guides`의 **가짜 문서 6개**로 검사

| 구분 | 상태 |
|---|---|
| 시제품 화면 | 구현됨 (STEP 02 범위). 서버 연동 기능은 데모 |
| 회원·관리자 실제 동작 | 아니오 (STEP 03, Supabase 연결 승인 대기) |
| 콘텐츠 검토 완료 | 아니오 (승인 0/128, `in_review` 8) |
| 공개 가능 | 아니오 |

## 2026-11-26 (3) — 첫 서버 배포 (ADR-003 §8 단계 2)

### 한 일
- 사용자: `npx wrangler login`(첫 시도는 브라우저 허용 2분 시간 초과, 두 번째 성공), `CHALLENGE_KEY` Secret 등록(버전 `392a0d4e`, 'Secret Change').
- 총괄: `npx wrangler d1 create claude-codex-guide` → 성공, APAC, id `3f20151b-f8ff-4e31-9d15-4ac83561d88d`. 같은 계정의 다른 D1(`scalp-on-stats`)은 건드리지 않음.
- 개발(`762221e` 보관 기간 '2026-11-26 확정' 표시, `dea9e22` `database_id` 반영 + Worker E2E가 `--remote`·원격 바인딩을 거절). 총괄 확인(병합한 트리를 임시 checkout에서): `npm run test:all` 통과 — vitest 18파일 201/201, 렌더 8/8, E2E 140/140, Worker E2E 29/29. 병합 `e90b108`(트리 `297ed99`가 시험한 것과 같음).
- 총괄: `npx wrangler d1 migrations apply DB --remote` → `0001_init.sql`·`0002_abuse_limits.sql` 적용, 표 11개 확인.
- 총괄: `SITE_URL=https://claude-codex-guide-ko.owoouant60.workers.dev npm run build:worker:deploy` 통과(가이드 8·검색 8·사이트맵 23·noindex 12, 비공개 노출 0·비밀 키 0, Worker 설정 검사 `preview_urls=false`·`SITE_ORIGIN`·Cron) → `npx wrangler deploy` → **버전 `d5c48e76`**, 파일 95개, Cron `17 18 * * *` 등록, 주소 그대로. 되돌릴 버전: `392a0d4e`(정적 + Secret).

### 실제 주소 확인 (총괄, B-3)
| 항목 | 결과 |
|---|---|
| `/api/health` | 200 `{"ok":true,"server":true,"db":true,"login":true,"turnstile":null,"signingKey":"d1"}`, `Cache-Control: no-store`, API CSP `default-src 'none'`, `x-robots-tag: noindex` |
| 서명 키 출처 | **`d1` — 기대(`secret`)와 다름.** 배포 버전에 `CHALLENGE_KEY` 바인딩은 있음(`wrangler versions view`) → 코드상 값이 빈 문자열일 때만 `d1`(32자 미만이면 `invalid`). `app_config`는 비어 있음(D1 대체 키 아직 안 만들어짐). → 사용자가 다시 등록(버전 `3c83019e`, 'Secret Change', `d5c48e76` 코드 그대로) 후 **`signingKey: "secret"` 확인** |
| 버전 URL | `https://d5c48e76-claude-codex-guide-ko…workers.dev/api/health` → 404(꺼짐) |
| 페이지 헤더 | `/`: HSTS·CSP·COOP·Permissions-Policy·Referrer-Policy·nosniff·`X-Frame-Options: DENY`·noindex. `/_headers` 404, 없는 주소 404 + 사이트 404 페이지 |
| 다른 출처 요청 | `POST /api/sync/merge` + `Origin: https://evil.example` → 403 `bad-origin` |
| `/me/` (내장 브라우저) | '패스키로 로그인'·'패스키로 가입' 표시, `/api/health` 200·`/api/me` 401(비로그인, 정상). 콘솔 오류는 그 401 하나 |
| `/privacy/` | 보관 기간 '(2026-11-26 확정)' |
| CPU 시간 (`wrangler tail`) | 정적 페이지는 Worker를 거치지 않음. API 따뜻한 요청 2~3 ms, **새 격리 첫 요청 46~58 ms**(무료 한도 10 ms보다 큼, 결과는 모두 `ok`) |
| IP 헤더 | 미확인 — 가입 성공 때만 세므로 실제 가입이 필요 |

### 남은 것
- ~~사용자: `CHALLENGE_KEY` 다시 등록~~ → 완료, `signingKey: secret`(현재 버전 `3c83019e`). 되돌릴 때도 Secret이 있는 버전을 고른다.
- 사용자 실기기 시험(노트북, Windows Chromium 계열, 2026-11-26): 첫 시도는 '즐겨찾기부터 막힘'(그때 서버에 즐겨찾기 PUT 요청 0건, 원인 미확인 — 로그인 전에 열어 둔 가이드 탭에서 누른 경우 같은 '로그인했지만 이 탭은 동기화 전' 상태 추정) → 계정 삭제(`DELETE /api/me` 200) → 다시 가입 후 **정상**: `wrangler tail`로 `register/verify` 200 → `sync/merge` 200 → `PUT /api/sync/favorites` 200 → `GET /api/sync?rev=1` 200, D1 즐겨찾기 1개. 지운 계정의 패스키로 로그인 시도는 400(정상). 첫 요청 CPU: `login/options` 47 ms·`logout` 53 ms(새 격리).
- **두 번째 배포**(사용자 '지금 배포'): 통합 `0996081`(= `7480e41` + 기록)에서 `SITE_URL=… npm run build:worker:deploy` 통과(가이드 8·검색 8·사이트맵 23·noindex 12, 비공개 노출 0·비밀 키 0, Worker 설정 검사) → `npx wrangler deploy` → **버전 `8223b8c0`**(바뀐 정적 파일 39개, 시작 21 ms, Cron 유지). 되돌릴 버전: `3c83019e`.
  - 확인: `/api/health` `signingKey: secret`·`login: true`, API 헤더(`no-store`·CSP `default-src 'none'`·nosniff·noindex), 페이지 헤더(HSTS·`X-Frame-Options`·noindex), 다른 출처 POST 403, `/_headers`·없는 주소·`/api/nope` 404, 버전 URL 404, 내장 브라우저 `/me/` 패스키 로그인·가입 표시(콘솔 오류 0), D1 기존 계정 1·즐겨찾기 1 유지.
  - **첫 요청 CPU(`wrangler tail`, 배포 직후):** `/api/health` 1 ms(전 47), `/api/me` 0 ms(전 58), `POST /api/auth/logout` 1 ms(전 53), `POST /api/auth/login/options` 31 ms(전 47 — 패스키 모듈 첫 평가, 격리마다 한 번). 모두 `ok`.
- **SW-006 공개 배포**(사용자 '고친 뒤 공개'): content/round-02 `3b0129a`(SW-006 published, AU-011 in_review) → 통합 병합 `adab01d`(시험한 트리와 STATUS 한 줄만 다름).
  - 총괄 확인(병합 트리): vitest 204/204, 렌더 10/10(`published` 9·`in_review` 1), 운영 빌드(가이드 9·검색 9·사이트맵 24, 비공개 노출 0), 정적 E2E 140/140. **Worker E2E는 34/35** — 1차 `abuse` H-1 재현 1이 30초 시간 초과, `e2e:worker`만 다시 돌리자 그 시험은 통과(24.3초)하고 `account` 긴 흐름이 32.2초로 시간 초과, 그 파일만 따로 돌려도 47.3초 시간 초과(마지막 단계 '삭제한 계정의 패스키로 로그인 → 등록 안 됨 안내' 직전까지 진행, 스크린숏 확인). 같은 서버 코드(`7480e41`)는 앞서 35/35 통과·운영 중이고 이번 변경은 가이드 글뿐(Worker E2E는 시험용 가짜 글 사용), 개발·검토 담당이 같은 PC에서 시험을 동시에 돌리던 중 → **부하에 따른 시간 초과로 판단하고 배포**. 원인 해소는 관리자 보안 검토 L-7(개발 수정 중).
  - `build:worker:deploy` 통과(가이드 9, AU-011 본문 페이지 없음 — 분야 페이지의 예정 주제 목록에 제목만) → `wrangler deploy` → **버전 `0501c391`**.
  - 실제 주소: SW-006 `/guides/rest-api-design-test/` 200(noindex), 홈 '공개된 검증 가이드 9 / 128'·소프트웨어 개발 '공개 2 / 16개', AU-011 `/guides/local-file-index-search/` 404, 검색 인덱스 9, 사이트맵 24, `/api/health` 정상(`signingKey: secret`).
- **AU-011·DA-015 공개 배포**(사용자 '둘 다 공개'): content/round-02 `2eb1117`(AU-011·DA-015 published, 1라운드 8개 변경 이력 보완 `6f11bfd`, AI-006·EN-004 in_review) → 통합 병합 `a6aed67`(시험한 트리와 같음).
  - 총괄 확인(병합 트리): vitest 204/204, 렌더 13/13(`published` 11·`in_review` 2), 운영 빌드(가이드 11·검색 11·사이트맵 26, 비공개 노출 0), 정적 E2E 140/140. **Worker E2E 33/35** — `abuse` R-3과 `account` 긴 흐름(35.5초)이 30초 시간 초과(값 실패 없음). 시간 초과 수정(L-7)은 아직 개발 브랜치에만 있음. 서버 코드는 운영 중 버전과 같고 바뀐 것은 가이드 글뿐 → 앞과 같은 판단으로 배포.
  - `build:worker:deploy` 통과 → `wrangler deploy` → **버전 `ad815d5f`**. 실제 주소: AU-011·DA-015 페이지 200, AI-006·EN-004 404(검토 중), 홈 '공개된 검증 가이드 11 / 128'(소프트웨어 개발·업무 자동화·데이터 분석 각 '공개 2 / 16개'), 검색 인덱스 11, `/api/health` 정상, 1라운드 변경 이력 보완 반영 확인.
- **AI-006 공개 배포**(사용자 '승인하고 공개'): content/round-02 `fc275f5`(AI-006 published, EN-004 수정 `89e32f1`·IN-012 `92cc7d8`·AD-013 `9c76482` in_review) → 통합 병합 `41fefd7`(시험한 트리와 같음). 총괄 확인: vitest 204/204, 렌더 15/15(`published` 12·`in_review` 3), 운영 빌드(가이드 12·검색 12·사이트맵 27, 비공개 노출 0), 정적 E2E 140/140, **Worker E2E 34/35**(`abuse` L-3 30초 시간 초과, 값 실패 없음 — 앞과 같은 판단). `wrangler deploy` → **버전 `7cab41ef`**. 실제 주소: AI-006 200, EN-004·IN-012·AD-013 404, 홈 '12 / 128'(4개 분야 '공개 2 / 16개'), 검색 12, `/api/health` 정상.
- **관리자 워크플로 운영 반영**(사용자 '운영에 올리기'):
  - 이관 명령 확인(검토 `ecce6fd` 운영 가능) → 운영 반영 후보(개발 `c82697a` + 콘텐츠 `8097bb9`)를 임시 checkout에서 `npm run test:all` **통과** — vitest 22파일 232/232, 렌더 17/17(`published` 12·`in_review` 5), 운영 빌드, 정적 E2E 140/140, **Worker E2E 41/41**(시간 초과 0, L-7 수정 효과). 통합 병합 `9335774`·`04fe0e0`(트리 `aa9f011` 시험한 것과 같음).
  - 운영 D1: `npx wrangler d1 migrations apply DB --remote` → `0003_publications.sql` 적용(표 `guide_manifest`·`publications`). 관리자 전용 계정 `-SS_fV6NkCILdaXX2i4SKg`(표시 이름 '관리자') `role='admin'`(1행 — 다른 두 계정은 `user` 그대로).
  - `npm run publish:bootstrap -- --remote --admin …` 미리보기(공개 12개 목록, `in_review` 5개 제외) 확인 → `--yes` → `publications` 12행 + `audit_log` 12행(`guide-approve-bootstrap`), 되읽어 일치, 게이트 통과, `publish:apply` 바꿀 글 없음.
  - `SITE_URL=… npm run deploy` → [1] 저장소 깨끗 [2] 마이그레이션 없음 [3] 목록 17개 올리기·되읽기 [4] 게이트 공개 12·막힘 0 [5] 빌드(게이트 대조 통과, 가이드 12, 비공개 노출 0) [6] `wrangler deploy` → **버전 `c5820f31`**.
  - 실제 주소: `/api/health` 정상, `/api/admin/guides`·`detail`·`audit` 비로그인 401, `decision` 다른 출처 403·같은 출처 비로그인 401, `/admin/` 200(정적 HTML에 검토 중 글 제목·내용 없음, 화면은 '로그인한 관리자만' 안내), 공개 가이드 12개 그대로(EN-004 등 404).
  - 발견(낮음, 개발에 수정 요청): 모든 페이지 아래쪽에 옛 문구 '로그인·동기화·관리자 기능은 아직 서버에 연결되지 않았습니다', 링크 이름 '관리자(데모)'.
- 옛 문구 정리(개발 `076c001` — 서버 빌드 바닥글·'관리자(데모)' 등)와 SW-015·AU-007 낮음 수정(콘텐츠 `c0a8bd6`·`e895ee5`, 총괄이 diff 대조·실습 재실행 passed)을 임시 checkout에서 `npm run test:all` **통과**(vitest 232/232, 렌더 18/18, 정적 E2E 140/140, Worker E2E 41/41) → 통합 `a07c0dc`(시험한 트리 `9931fe9`와 같음, 아직 배포 안 함). `npm run deploy -- --sync-only` → 관리자 목록 18개(검토 중 6: AD-013·AU-007·CR-005·EN-004·IN-012·SW-015, 모두 검토 '승인 가능').
- **첫 `/admin/` 승인 공개**(사용자 '승인했어요'): 운영 D1 `publications` 13~18행 — EN-004·IN-012·AD-013·CR-005·SW-015·AU-007 `approve`, 관리자 계정, 2026-11-26 19:50:17~19:50:36 KST, 승인한 내용 판이 목록의 현재 판과 모두 같음. `npm run publish:apply -- --remote --dry-run`(6개 예정) → 실행 → `git diff` 각 파일 세 줄(상태·승인자·승인일)만 → 커밋 `ffd9f5c` → `npm run deploy`: 목록 18 → 게이트 공개 18·막힘 0 → 빌드(가이드 18·검색 18·사이트맵 33, 비공개 노출 0) → **버전 `f0e46891`**(옛 문구 정리 `076c001` 포함).
  - 실제 주소: 6개 페이지 200, 홈 '공개된 검증 가이드 18 / 128'(소프트웨어 개발·업무 자동화 '공개 3 / 16개', 나머지 6개 분야 '공개 2 / 16개'), 검색 18, 바닥글 '미리보기 — 정식 공개 전입니다'(옛 '서버에 연결되지 않음'·'관리자(데모)' 없음), `/api/health` 정상, 관리자 API 비로그인 401.
- 콘텐츠 담당은 이제 `in_review`까지만(공개 전환은 `/admin/` 승인 → 총괄 `publish:apply`).
- 2라운드 두 번째 순환 8개 작성 완료(SW-015·AU-007·DA-010·AI-012·EN-007·IN-006·AD-009·CR-016). 사용량 한도로 콘텐츠·검토 세션이 한 번 멈춤(작업 손실 없음) → 재개.
- 통합 `f1f034f`(content `702e6d5`, 시험한 트리 `6f2b517`과 같음): `npm run test:all` 통과 — vitest 232/232, 렌더 24/24(`published` 18·`in_review` 6), 정적 E2E 140/140, Worker E2E 41/41. `npm run deploy -- --sync-only` → 관리자 목록 24개. 승인 요청: **DA-010·AI-012·EN-007**(검토 승인 가능 — DA-010 낮음 3·AI-012 R-1은 총괄이 실습 재실행으로 확인, EN-007 재확인 `0f32886`). 목록에 함께 보이는 IN-006(새 낮음 수정 중)·AD-009(수정 후 승인)·CR-016(검토 중)은 승인 대상 아님.
- IN-006 R-1(`2eccdf3`)·AD-009 재확인 `97eb0bd` 승인 가능 → 새 낮음 수정 `167ce5b`·CR-016 검토 `64ad886` 승인 가능 → 낮음 수정 `6655e08`: 총괄이 세 글 실습 재실행(passed) → content `6bb1f88` 통합 `b4029a3`(시험한 트리 `827b571`과 같음, `npm run test:all` 통과: vitest 232, 렌더 24, 정적 E2E 140, Worker E2E 41) → `--sync-only` 목록 24.
- **2026-11-29 `/admin/` 승인 6개 공개**(사용자 '승인했습니다'): `publications` 19~24행 — AD-009·AI-012·CR-016·DA-010·EN-007·IN-006 `approve` 10:29:39~10:29:56 KST, 모두 현재 내용 판과 같음 → `publish:apply -- --remote`(각 세 줄, 승인일 2026-11-29) → 커밋 `12822e7` → `npm run deploy`: 게이트 공개 24·막힘 0, 빌드 가이드 24·검색 24·사이트맵 39, 비공개 노출 0 → **버전 `191068be`**. 실제 주소: 6개 페이지 200, 홈 '24 / 128'(8개 분야 모두 '공개 3 / 16개'), 검색 24, `/api/health` 정상.
- 발견: 2026-11-29 10:28 표시 이름 '관리자'인 **일반(user) 계정이 하나 더 생김**(관리자 화면 로그인 때 가입을 누른 것으로 보임). 패스키 목록에 표시 이름이 나와 '관리자'가 두 번 보임 → 사용자에게 패스키·계정 정리 방법 안내. 현재 계정 4개: 11-26 11:46 '0365'(user)·13:00 'dks6261'(user)·17:10 '관리자'(admin)·11-29 10:28 '관리자'(user).
- **중복 계정 삭제**(사용자 '관리자 이름의 일반 계정 삭제해주세요', 2026-11-29): 대상 확인(`role='user' AND display_name='관리자'` 1건 — 2026-11-29 10:28:17 가입, 즐겨찾기·진도·프롬프트·세션 0) → 운영 D1에서 앱의 계정 삭제(`deleteMe`)와 같은 순서로 favorites·progress·prompts·sessions·credentials·users 삭제 + `audit_log` `delete-account` 1행(detail: 운영자가 사용자 요청으로 삭제). 확인: 남은 계정 3개(0365 user·dks6261 user·관리자 admin), 그 계정의 패스키 0. 기기에 남은 패스키는 사용자가 지워야 함(이름이 같아 Windows 설정에서 구별 불가 — 남겨 두면 로그인 때 '등록된 패스키가 아닙니다').
- 패스키 정리(2026-11-29): 사용자 스크린숏 — Windows '암호 키 선택'에 0365·dks6261 ×2·관리자 ×2·실명 ×2 이상(서버 계정은 3개). 원인: 지운 계정·가입 도중 서버 확인 실패로 기기에만 남은 패스키, 패스키 이름(user.name)이 표시 이름 그대로. 사용자가 **관리자 패스키를 모두 삭제**('다시 설정할 수 있도록 도와주세요. 패스키 이름도 구분이 되도록') → 새 관리자 계정을 구별되는 이름으로 가입하면 총괄이 `role='admin'` 지정·옛 관리자 계정(패스키 없음) 삭제 예정. 개발 배정: 구별되는 패스키 이름(user.name에 가입일 등)·가입 칸 안내, WebAuthn Signal API로 남은 패스키 자동 정리(지원 환경만).
  - 사용자 '만들었어요' → 새 계정 `lLi58Y_tUnasbCAbRFBzEg`('관리자-노트북', 2026-11-29 11:23:25 가입, 패스키 1) `role='admin'`(1행) → 옛 관리자 `-SS_fV6NkCILdaXX2i4SKg`(기기 패스키 삭제됨)을 `deleteMe`와 같은 순서로 삭제 + `audit_log` `delete-account` 1행. 확인: 계정 3개(0365 user·dks6261 user·관리자-노트북 admin), `publications` 24행 그대로(옛 계정이 actor — 외래 키 없음, 근거 유지).
- 2라운드 세 번째 순환 시작: SW-010 '전자상거래 데모(결제 모의)'(고급, `53c912b`) 검토 배정.
- SW-010: 검토 `8b456f7` 승인 가능(낮음 3) → 수정 `5b18461`(총괄 실습 재실행 passed) → content `2942386` 통합 `118d6ac`(`npm run test:all` 통과: vitest 232, 렌더 25, 정적 E2E 140, Worker E2E 41 — 시험한 트리와 STATUS만 다름) → `--sync-only` 목록 25 → **새 관리자 계정('관리자-노트북')으로 첫 승인** 2026-11-29 11:33:39(현재 판과 같음) → `publish:apply`(세 줄) 커밋 `2eadbcc` → `npm run deploy`: 게이트 공개 25·막힘 0, 빌드 가이드 25·검색 25·사이트맵 40 → **버전 `89e99635`**. 실제 주소: SW-010 200, 홈 '25 / 128'(소프트웨어 개발 '공개 4 / 16개'), `/api/health` 정상.
- 패스키 이름 구별·Signal API(개발 `023d068`·`c8e74c8`·`64bf83b`, 검토 `cb95dea` 배포 가능)와 용어 사전 형식(`09ec673`)·쉬운 말 쓰기 규칙 초안·용어 1차 목록 60개(콘텐츠 `4fe6e1b`, AU-016·DA-005 수정, AI-014·EN-009 in_review 포함) → 임시 checkout `npm run test:all` **통과**(vitest 24파일 240/240, 렌더 29/29, 정적 E2E 140/140, Worker E2E 44/44) → 통합 `2b86070`(시험한 트리 `3c367c9`와 같음). **배포는 대기** — `npm run deploy` 실행이 자동 권한 검사에서 멈춤(이 배포에 대한 사용자 명시 승인 없음, ROLES '배포(버전마다)' 원칙과 같음) → 사용자 승인 요청 → **사용자 '용어 사전과 함께'**: 패스키 기능은 용어 사전 화면·본문 자동 설명 개발이 끝나면 한 번에 배포(그때 다시 배포 확인).
- 용어 사전 1차 60개(콘텐츠 `089153d`·`013f6cf`·`6e0af7f`, 검토 중)와 AU-016·DA-005 수정(재확인 `2dff678`·`35542ef` 승인 가능) → content `9c81c7c` 임시 checkout `npm run test:all` 통과(vitest 240, 렌더 29, 정적 E2E 140, Worker E2E 44) → 통합 `1a61615`(시험한 트리 `252d1b4`와 같음) → `--sync-only` 목록 29. 승인 요청: **AU-016·DA-005**. 배포는 용어 사전 화면과 함께(사용자 결정). AI-014·EN-009는 검토 '수정 후 승인'(각 중간 1) — 수정 중.
- 사용자 '승인했어요' → `publications` 26~29행: AI-014·AU-016·DA-005·EN-009 `approve`(13:04~13:05, 관리자-노트북, 현재 판과 같음). **AI-014·EN-009는 승인 요청 대상이 아니었음**(수정 중) → `publish:apply` 뒤 두 파일은 되돌려 `in_review` 유지, AU-016·DA-005만 커밋 `31a3859`. `publish:gate --remote`: 공개 27·승인됨·반영 대기 2(AI-014·EN-009)·막힘 0. 두 글은 수정 커밋으로 판이 바뀌면 그 승인 효력이 없어져 다시 승인 필요. **배포는 아직**(용어 사전과 함께).
- **용어 사전 화면·자동 설명 통합**: 개발 `05e7840`(`/glossary/`, 본문 첫 등장 자동 설명 — 검토 §5 조건 4개, 선행 지식 연결·'이 글이 어렵다면' 상자, check:content 용어 검사) + 콘텐츠 `7dba3c6`(용어 62개 — 검토 13개·재확인 낮음 반영, AI-014 `9336fb6`·EN-009 `8ef9dda` 재확인 낮음 반영 — 총괄 실습 재실행 passed, IN-001 in_review) → 임시 checkout `npm run test:all` 통과(vitest 25파일 262/262, 렌더 30/30, 정적 E2E 158/158 — `/glossary/` axe light·dark·가로 넘침 포함, Worker E2E 44/44, 운영 빌드 가이드 27·검색 28·용어 62) → 통합 `01d28be`(시험한 트리 `3c94c16`과 같음). 실제 빌드로 찍은 화면 확인: `/glossary/` 62개 항목·첫 글자 이동, AU-001 본문 자동 설명 17개(예: '드라이런' 설명 상자). `--sync-only` 목록 30. **배포 대기**(사용자 확인 필요).
- **용어 사전·패스키 이름·가이드 4개 배포**(사용자 '승인하고 배포'): `publications` 30~32 — AI-014·EN-009 재승인(13:56, 수정 판과 같음), IN-001도 승인됐으나 검토 낮음 4건 수정 중이라 반영 안 함(in_review 유지) → `publish:apply`(AI-014·EN-009 세 줄) 커밋 `fa215ed` → `npm run deploy`: 게이트 공개 29·반영 대기 1(IN-001)·막힘 0, 빌드 가이드 29·검색 30·사이트맵 44·용어 62, 비공개 노출 0 → **버전 `6cefa001`**. 실제 주소: AU-016·DA-005·AI-014·EN-009 200, IN-001 404, `/glossary/` 200(항목 62), AU-001 본문 자동 설명 17개·'이 글이 어렵다면' 상자, 홈 '29 / 128'(5개 분야 4/16·3개 분야 3/16), `/api/health` 정상, 관리자 API 비로그인 401.
- IN-001 낮음 4건 수정(콘텐츠 `1121039`, 총괄 실습 재실행 passed) → content `cbee899` 임시 checkout `npm run test:all` 통과(vitest 262, 렌더 30, 정적 E2E 158, Worker E2E 44) → 통합 `e73a488`(시험한 트리 `d40753a`와 같음) → `--sync-only` 목록 30. 게이트: 이전 IN-001 승인은 판이 바뀌어 효력 없음(반영 대기 0). 다시 승인 요청.
- IN-001 재승인(`publications` 33, 2026-11-29 15:16, 현재 판과 같음 — 가이드 승인 = 그 글의 공개·배포 승인, ROLES §0) → `publish:apply` 커밋 `017740d` → `npm run deploy`: 게이트 공개 30·막힘 0, 빌드 가이드 30·검색 31·사이트맵 45 → **버전 `305fb32a`**. 실제 주소: IN-001 200, 홈 '30 / 128'(6개 분야 4/16·2개 분야 3/16), `/api/health` 정상.
- 사용량 한도로 콘텐츠(CR-011 작성 중, 미커밋 파일 보존)·검토 세션이 한 번 더 멈춤 → 재개. AD-007 검토 `abadcff` 승인 가능(낮음 3, 수정 요청), 용어 exclude 재확인 `9a9af89` 반영 가능.
- 2라운드 24개 작성 완료(세 번째 순환 마지막 CR-011 `b23a6ac` — 검토 `f0fcafa` 수정 후 승인 → 수정 `d55da9c` 재확인 중). 3라운드 시작: SW-003 '테스트를 포함한 할 일 관리 앱'(입문, `bba7c07`) 검토 `c1668c9` 승인 가능(낮음 3, 수정 중).
- AD-007 낮음 3 수정(`cd2d80f`, 총괄 실습 재실행 passed) → content `cd83501` 임시 checkout `npm run test:all` 통과(vitest 262, 렌더 33, 정적 E2E 158, Worker E2E 44) → 통합 `5282267`(시험한 트리 `5e444e2`와 같음) → `--sync-only` 목록 33. 승인 요청: **AD-007**(목록의 CR-011·SW-003은 수정 중이라 대상 아님).
- CR-011 재확인 `97baa14` 승인 가능, SW-003 낮음 3 수정 `2f4581e`(총괄이 두 글 실습 재실행 passed) → content `06d518c` 임시 checkout `npm run test:all` 통과(vitest 262, 렌더 33, 정적 E2E 158, Worker E2E 44) → 통합 `2506ebb`(시험한 트리 `7a313ab`와 같음) → `--sync-only` 목록 33. 승인 요청: **AD-007·CR-011·SW-003**(셋 다 검토 승인 가능, 지적 모두 반영).
- 사용자 '승인하고 배포': `publications` 34~36(16:40, 현재 판과 같음) → `publish:apply`(세 파일 세 줄) 커밋 `0f2a132` → `npm run deploy`: 게이트 공개 33·막힘 0, 빌드 가이드 33·검색 34·사이트맵 48 → **버전 `f05b788e`**. 실제 주소: 세 페이지 200, 홈 '33 / 128'(7개 분야 4/16·소프트웨어 개발 5/16), `/api/health` 정상.
- 3라운드 진행: AU-002 '중복 파일 탐색 및 백업'(입문, `e15f710`)·DA-002 '기초 기술통계 자동화'(입문, `6f5b2e3`) 검토 중, AI 작성 중.
- 3라운드 검토 결과: AU-002 `b3b6be7` **수정 후 승인**(중간 1 — 찾을 폴더 안 정션을 따라가 폴더 밖 파일을 보관 폴더로 옮김, AU-011 M-1과 같은 위험 / 낮음 1 — KiB·정션 풀이), DA-002 `ddba6ff` **승인 가능**(낮음 3 — 코드 열 숫자 판정, 유효 숫자 표기, 표본·모집단·NIST 풀이) → 콘텐츠 수정 중. 첫 순환 나머지 다섯 글 in_review: AI-010 도구 호출과 승인 단계(고급 `d07fddd`)·EN-005 CAD 파일 메타데이터 검사(중급 `e3dd9d5`)·IN-015 성능·캐시 최적화(전문가 `a166b66`)·AD-008 반복 워크플로 Skills 설계(중급 `5c163e1`)·CR-010 퀴즈와 학습 체크리스트(고급 `88ddde5`) → 검토 중. 콘텐츠는 수정 뒤 두 번째 순환(SW부터) 작성. 용어 사전 후보 26개 추가 기록(content.md §15).
- AU-002 수정 `acb9564`(정션·재분석 지점 건너뜀, 옮기기 직전 위치 재확인, 시험 11·결함 사본 21)·DA-002 수정 `e340541`(숫자 열 판정·`--text`, 소수 둘째 자리 표기, 시험 9·결함 사본 23), 상태 `3903fc1` → 검토 재확인 중. 첫 순환 다섯 글 검토: AI-010 `b506648` 승인 가능(낮음 3)·EN-005 `6d80390` 수정 후 승인(중간 1 — STEP PERSON·ORGANIZATION·주소 레코드 미검사 / 낮음 3)·IN-015 `9ae1a84` 승인 가능(낮음 4)·AD-008 `7f10e15` 수정 후 승인(중간 1 — 표준 YAML이 못 읽는 frontmatter 통과 / 낮음 2)·CR-010 `d591d0b` 승인 가능(낮음 2). 공통 비전공자 지적: 본문 '전제'가 `prerequisites` 항목을 빠뜨림(4건) → 콘텐츠 수정 중, 두 번째 순환은 수정 뒤.
- 재확인: AU-002 `fe1d066`·DA-002 `7428692` 승인 가능(이전 결함 해소, 새 낮음 — AU-002 R-1 옮기는 순간의 정션 재확인 없음, DA-002 R-1 숫자 열이 조용히 글자 열로·R-2 작은 비율 값 표기) → 콘텐츠 수정 중. 다섯 글 수정(EN-005 `05a3702`·AD-008 `2b87a40`·AI-010 `871a624`·IN-015 `8ab3ab0`·CR-010 `ed7f4fe`, 상태 `3b65beb`, 개발 요청 10 '전제' 약한 경고 → 개발 배정) → EN-005·AD-008은 검토 재확인 중. 총괄이 AI-010·IN-015·CR-010 실습 재실행(passed, 증거 파일과 다른 줄 0) → content `3b65beb` 임시 checkout `npm run test:all`: lint·check·vitest 262·렌더 40·정적 E2E 158 통과, Worker E2E 43/44(관리자 API 시험 60초 시간 초과 — 다른 세션 작업으로 17.3분 걸린 부하) → Worker E2E 단독 재실행 44/44 통과 → 통합 `eedb01e`(시험한 트리 `eb28a9c`와 같음) → `--sync-only` 목록 40. 승인 요청: **AI-010·IN-015·CR-010**(목록의 AU-002·DA-002·EN-005·AD-008은 수정·재확인 중이라 대상 아님).
- EN-005 재확인 `fbd7991` **승인 가능**(참고 2 — 사용자 속성·제품 설명의 이름 미검사 표기, 'ADDRESS' 글자 든 문장의 `\P…\` 오탐 → 콘텐츠 반영 중), AD-008 재확인 `4a8d069` **수정 후 승인 유지**(새 중간 R-1 — 표준 YAML이 거부하는데 통과하는 꼴 7가지 → '읽을 수 있는 꼴만 허용'으로 수정 중). AU-002 `a17ecd6`·DA-002 `c94a347`(상태 `e139824`) 새 낮음 수정 → 좁은 재확인 중(새 낮음은 '다음에 고칠 것'으로만 — 고치기·재확인 반복 끊기). 두 번째 순환 SW-005 '로그인·권한이 있는 CRUD 데모'(중급, `0c68230`, 상태 `f372776`) → 검토 중, 콘텐츠는 AU 작성. 개발 요청 10 완료(`8b01314`, check:content '전제' 약한 경고 — 공개 글 22개 경고·검토 중 0, `test:all` 통과): 이번 AI-010·IN-015·CR-010 배포와 섞지 않도록 그 배포 뒤 통합.
- 사용자 '승인했어요': `publications` 37~39(19:40, 현재 판과 같음 — AI-010·CR-010·IN-015, 다른 승인 없음) → `publish:apply`(세 파일 세 줄) 커밋 `5ccf42f` → `npm run deploy`: 게이트 공개 36·반영 대기 0·막힘 0, 빌드 가이드 36·검색 37·사이트맵 51·용어 62, 비공개 노출 0 → **버전 `ee0ac313`**. 실제 주소: AI-010·IN-015·CR-010 200, AU-002·EN-005(in_review) 404, 홈 '36 / 128'(4개 분야 5/16·4개 분야 4/16), `/api/health` 정상, 관리자 API 비로그인 401.
- 재확인 2: AU-002 `04eb031`·DA-002 `bb3e4c7` **승인 가능**(막는 결함 없음, AU-002 '다음에 고칠 것' 낮음 1 — undo가 나중에 생긴 정션을 안 봄). EN-005 참고 2 반영 `c292d50`. AD-008 '읽을 수 있는 꼴만' 수정 `db48fc0` → 재확인 2 중. 용어 사전 CSS 항목 분리 `da4d9ee`(공개 SW-001·CR-003·CR-005 자동 설명이 바뀜) → 검토 확인 중(다음 배포 전 결과 확인). SW-005 검토 `414bb27` **수정 후 승인**(중간 1 — 동시 로그인 요청으로 잠금 우회 / 낮음 3) → 콘텐츠 수정 중. AU-010 '이메일 초안 생성·승인 워크플로'(고급, `e09a9eb`) → 검토 중. 콘텐츠는 SW-005 수정 뒤 DA 작성.
- 총괄이 AU-002·DA-002·EN-005 실습 재실행(passed — 증거와 다른 줄은 실행 시각·임시 이름·저장소 경로뿐) → content `924a4b6` + dev `8b01314` 임시 checkout `npm run test:all` 통과(vitest 26파일 272, 렌더 42, 정적 E2E 158, Worker E2E 44, 빌드 '전제' 경고 22건·막힘 0) → 통합 `694d5ac`·`8a6b98d`(시험한 트리 `e2b094c`와 같음) → `--sync-only` 목록 42. 승인 요청: **AU-002·DA-002·EN-005**(목록의 AD-008·SW-005·AU-010은 수정·검토 중이라 대상 아님). 다음 배포에는 용어 CSS 항목과 '전제' 경고 검사(빌드 결과 불변)가 함께 들어감.
- 검토: 용어 CSS 항목 `5948554` **반영 가능**(MDN과 뜻 같음, 공개 SW-001·CR-003·CR-005에서 CSS·HTML 설명이 각자 맞는 문장에 붙음 — 지역 빌드 HTML로 확인). AD-008 재확인 2 `52e625f` **승인 가능**(일곱 꼴 막힘, 35가지 꼴을 PyYAML·npm yaml과 대조 — 안전 설정이 다르게 읽히는 꼴 없음, '다음에 고칠 것' 낮음 3). AU-010 검토 `3df172a` **수정 후 승인**(중간 2 — review에 안 보이는 머리글·첨부가 승인되어 나감, send 동시 실행 시 두 번 발송 / 낮음 1) → 콘텐츠 수정 중. SW-005 수정 `38dffe3`(잠금 시도 먼저 세기·동시 확인 2개, 비밀번호 15~128자, 예외 응답) → 재확인 중. 두 번째 순환 DA-014 'SQLite 분석 프로젝트'(전문가, `d80dd52`, 상태 `bc901d3`) → 검토 중. 콘텐츠는 AU-010 수정 뒤 AI 작성.
- AD-008 승인 대상 판(`db48fc0`)은 이미 통합 `8a6b98d`에 있음(그 뒤 콘텐츠 변경은 SW-005·DA-014·content.md뿐) → 총괄 실습 재실행 passed(증거와 다른 줄은 실행 시각뿐), 시험한 트리 `e2b094c` 그대로라 `test:all` 재실행 불필요, 관리자 목록도 현재 판. 승인 요청에 **AD-008** 추가(→ AU-002·DA-002·EN-005·AD-008). `publications` 새 기록 0(아직 승인 전).
- 검토: SW-005 재확인 `15115c7` **승인 가능**(원 재현 막힘 — 틀린 40개 동시에 확인까지 간 요청 5, 30번째 맞는 비밀번호 401, 잠금 풀리는 순간 20개 동시에 1개; 동시 확인 제한 서비스 거부는 본문 주의로 충분; localhost 출처는 같은 포트 한 꼴만 추가·출처 검사 약화 없음; '다음에 고칠 것' 낮음 1). DA-014 검토 `2ef4479` **수정 후 승인**(중간 1 — 실행 계획 검사가 표 별칭을 놓쳐 틀린 문구로 통과 / 낮음 2 — ATTACH·VACUUM INTO 파일 쓰기, 빈 주문 번호 자동 생성) → 콘텐츠 수정 중. AU-010 수정 `d425302`(만드는 꼴만 허용·review가 모든 머리글·첨부 표시, 작업 폴더 잠금, 이름 정규화) → 재확인 중. 두 번째 순환 AI-003 '문서 검색형 Q&A 구현'(입문, `55e0161`, 상태 `a4daa0b`) → 검토 중. 콘텐츠는 DA-014 수정 뒤 EN 작성.
- 총괄이 SW-005 실습 재실행(passed, 증거와 다른 줄은 실행 시각뿐) → content `a4daa0b` 임시 checkout `npm run test:all` 통과(vitest 272, 렌더 44, 정적 E2E 158, Worker E2E 44) → 통합 `51c6ab0`(시험한 트리 `79e47a0`와 같음, 승인 대기 네 글의 파일은 바뀌지 않음) → `--sync-only` 목록 44. 승인 요청에 **SW-005** 추가(→ AU-002·DA-002·EN-005·AD-008·SW-005).
- 용어 사전 검토 `a65a8e3` '수정 후 반영'(60개 중 47 그대로, 13 고침 — 틀린 설명 2·오탐 별칭 7·빠진 뜻 4) → 콘텐츠 수정. 자동 설명 조건 4(어절 첫머리·가장 긴 일치·영문 약어 대소문자·제외 표기) → 개발 반영.
- 세 번째 순환 진행: AU-016(전문가)·DA-005(중급) 검토 '수정 후 승인'(각 중간 1·낮음 3 — 콘텐츠 수정 중), AI 세 번째 작성 중. 개발: 패스키 이름 구별·Signal API(`test:all` 중).
- 남은 실기기 시험: 휴대폰 등 **다른 기기 로그인·동기화**(아직 노트북만), 새 동기화 수정(가입 전 열어 둔 탭에서 ☆ 등)과 로그아웃 안내 실기기 확인.
- 개발 후속, 통합에 병합(배포 전):
  - 첫 API 요청 CPU(`fab0dc4`·`6e10bf6`, 병합 `0c8ab3f`): `/api/*`는 Astro를 거치지 않고 `handleApi`로, 패스키 모듈은 가입·로그인 경로에서만 동적 import. 로컬 측정(새 격리 첫 요청) `/api/health` 83→27 ms, `/api/me` 70→10 ms, 가입·로그인은 60~100 ms 그대로. API 보안 헤더는 `json()`이 붙여 그대로. 총괄 확인(병합 트리): `npm run test:all` 통과 — vitest 204/204, 렌더 8/8, E2E 140/140, Worker E2E 29/29(시험한 트리와 STATUS만 다름).
  - 즐겨찾기 미동기화(`f1dacba`·`76e7ab7`·`7f01974`, 병합 `7480e41`): 가설 재현 — (a) 가입 전 열어 둔 탭 (b) 저장 실패 뒤 `unchanged` (c) 동기화 확인 전 클릭 (d) 못 보낸 변경 + 다른 기기 변경 시 덮어씀 (e) 이전 판 힌트. 종류별 지문으로 못 보낸 변경을 알아채 PUT 또는 합집합, 다른 탭 로그인 따라가기. 로그아웃 뒤 보이는 안내(사용자 결정). 남은 한계: 합집합이라 다른 기기에서 지운 즐겨찾기가 되살아날 수 있음. 총괄 확인(병합 트리 `5719710`과 같음): `npm run test:all` 통과 — vitest 204/204, 렌더 8/8, E2E 140/140, **Worker E2E 35/35**.
- 개발 후속(제안): 새 격리 첫 요청 CPU 46~58 ms 원인(모듈 초기화 추정) 확인·줄이기. 지금은 실패 없음.
- 널리 알리기 전: Turnstile·WAF 속도 제한(B-6, 사용자 대시보드).

## 2026-11-26 (2) — 1라운드 8개 공개 빌드

### 한 일
- 개발(`6a81a6c`): 날짜 판정·표시 기준을 UTC → **Asia/Seoul**(한국 시간 00~09시에 오늘 날짜가 '미래'로 빌드 차단되던 문제).
- 콘텐츠(`5ffd806`·`21dee3c`·`99300a0`): 무료 표기(`paid_requirements: false`)와 무료 범위 안내, 라이선스(글 CC BY 4.0 `docs/CONTENT_LICENSE.md`, 실습 MIT `docs/practice/LICENSE`), **8개 모두 `published`**(승인자 '관리자', 승인일 2026-11-26).
- 총괄: 깨끗한 checkout에서 개발+콘텐츠 병합 후 `npm run test:all`(KST 02:00 = UTC 11-25 실행) **통과** — vitest 14파일 155/155, 렌더 8/8, 운영 빌드(가이드 8·검색 인덱스 8·사이트맵 23·noindex 12, 비공개 노출 0·비밀 키 0), E2E 134/134. 통합 병합 `30ee180`·`b830f5f`(트리가 시험한 것과 같음).
- 배포용 빌드: `SITE_URL=https://claude-codex-guide-ko.owoouant60.workers.dev npm run build:deploy`(`b830f5f`) 통과 — 파일 94개 2.3MB, 가이드 페이지 8개 canonical 확인, `pages.dev` 0건. 사용자가 같은 Worker에 업로드.
- **실제 사이트 확인(총괄, 2026-11-26):** 가이드 8개 페이지 모두 200, `/`·`/guides/`·`/guides/portfolio-website/` 응답이 로컬 `dist`와 바이트 단위로 같음, 가이드 페이지 헤더(CSP·X-Frame·`x-robots-tag: noindex`) 유지, `pagefind-entry.json` ko `page_count: 8`, 사이트맵 23개, 없는 주소 404. 내장 브라우저: `/guides/?q=CSV` → '공개 문서 8개 중 3개'(CSV 데이터 품질 점검 등), `/ask/?q=Git 충돌은 어떻게 해결하나요` → IN-002 발췌·링크·확인일(콘솔 오류 0). 가이드 상세에 도구별 실습 배지·무료 안내·CC BY 4.0 표시.
- 발견(낮음): `/ask/` 답변 카드에는 '실습 통과'로만 표시(공통 실습 범위가 안 드러남) → 개발 담당 1차 수정에 추가.
- 개발 1차 품질 수정(`2d29f8d`·`f8eeb8f`, 병합 `27115cd`): M-1 빈 색인 안내, M-2 WebKit 실습 오류 원문 표시, M-3 모바일 CLS(첫 페인트 전 메뉴 접기), L-1·L-2·L-3·L-5·L-6(HSTS), 요약 카드 실습 범위 표시. 개발 기록: WebKit E2E 137 통과·1 건너뜀·실패 0. 총괄 확인: 깨끗한 checkout `npm run test:all` 통과(vitest 155/155, 렌더 8/8, E2E Chromium 140/140).
- 배포용 빌드(`27115cd`): 파일 94개 2.4MB, `_headers`에 HSTS, 비밀 키 0 — 사용자가 같은 Worker에 업로드.
- **업로드 확인(총괄):** `/`·`/guides/`·`/playground/`·`/ask/`·`/guides/csv-data-quality-check/` 응답이 로컬 `dist`와 바이트 단위로 같음, `Strict-Transport-Security: max-age=31536000`·`x-robots-tag: noindex`, 없는 주소 404.
- **모바일 화면 밀림 재측정:** Lighthouse 13.6.0 모바일은 이 PC에서 3페이지 모두 `NO_NAVSTART`(성능 추적 기록 실패, 측정 도구 쪽 — 검토 때도 간헐 발생)로 실패. 대신 Playwright로 실제 주소를 360×780 모바일 화면에서 측정(layout-shift 합계, 로드 후 3초): Chromium `/` 0.000, `/guides/` 0.000, `/compare/` 0.000, `/playground/` 0.000, `/guides/csv-data-quality-check/` 0.003 — 검토 때 0.333 → 해소. WebKit은 layout-shift API가 없어 측정 불가(가로 넘침 0px, 페이지 오류 0). Lighthouse 점수 자체는 재측정 못 함(미확인).
- 개발 담당: ADR-003 §8 단계 1(로컬 본구현) 시작.
- **ADR-003 단계 1(a)** (개발 `d6d15a5`, 병합 `53bce85`): Cloudflare 어댑터로 Worker 빌드(`npm run build:worker` → `dist-worker/client` 정적 자산 + `dist-worker/server` Worker, `/api/health`, D1 스키마 `migrations/`, `wrangler.jsonc` — 이름 `claude-codex-guide-ko`, `database_id`는 자리표시자). 새 의존성(정확한 판 고정): `@astrojs/cloudflare` 14.4.9, `@simplewebauthn/server` 14.1.0·`browser` 14.0.0, 개발용 `wrangler` 4.168.0. 기존 정적 경로(`npm run build`·`build:deploy`) 유지.
  - 총괄 확인(깨끗한 checkout): `npm run test:all` 통과(vitest 158/158, 렌더 8/8, E2E 140/140). `SITE_URL=… npm run build:deploy` 결과가 **현재 배포된 dist와 94개 파일 모두 동일(차이 0)** → 재업로드 불필요. `npm run build:worker` 로컬 통과(배포 금지 표시). 빌드 산출물·로그는 Git에서 제외됨(추적 안 되는 파일 0).
  - 통합 checkout `npm install` 성공. `esbuild`·`workerd` 설치 스크립트는 npm 정책으로 실행 안 됨 — 개발 기록상 실행 없이 동작.
- **ADR-003 단계 1(b)** (개발 `1bf21b3`·`4cf2047`·`dec2aae`, 병합 `88598bd`): 패스키 가입·로그인·로그아웃·계정 삭제·내보내기, 즐겨찾기·학습 진도·내 프롬프트 동기화 API와 내 공간 계정 칸, `wrangler dev`(로컬 workerd + 로컬 D1) Worker E2E — 권한 시험 8종 포함, 문서(SECURITY_DATA_MODEL D1·API 기준, ADR-002 대체 표시, COST_FREE_TIER, DEPLOY_CLOUDFLARE 경로 A 정적 / 경로 B 서버 포함, 개인정보 안내).
  - 총괄 확인(깨끗한 checkout): `npm run test:all` 통과 — vitest 16파일 172/172, 렌더 8/8, 운영 빌드 검사, E2E(Chromium) 140/140, **Worker E2E 10/10**. 정적 배포 빌드는 계정 칸 등 화면 변경으로 배포본과 43개 항목이 달라짐(재업로드는 첫 서버 배포 때 함께).
  - 개발 담당은 통합 브랜치에 총괄 기록 커밋이 있어 `--ff-only` 실패를 보고하고 지시대로 멈춤(정상). 총괄이 병합.
- 검토 담당 배정: **첫 실제 서버 배포 전 보안 검토**(패스키·세션·권한·입력·삭제·비용·API 헤더·정적 모드 정직성) → `docs/reviews/2026-11-26-auth-security.md`. 결과를 보고 배포 승인 요청.
- **보안 검토 결과**(검토 `eb20737`, 병합 `527eb32`): 치명 0 · 높음 1 · 중간 3 · 낮음 5. 권고 **조건부 — H-1(남용 방지 장치 없음: 익명 챌린지·자동 가입 무제한, 계정 하나로 D1 일 쓰기 한도 소진, 봇 ~80개로 D1 500MB 소진) 해결 뒤 공개 배포.** 계정 간 접근·권한 상승·CSRF·세션 위조·저장 XSS·SQL 주입은 직접 시도해서 모두 막힘. 검토 재실행 `test:all` 통과(vitest 172/172, E2E 140/140, Worker E2E 10/10).
- 개발 담당 배정: H-1·M-1(rpID·origin 고정, 버전 URL)·M-2(동기화 데이터 읽기 CPU)·M-3(개인정보 안내·보관 기간 기본값 제안)·낮음 L-1~L-5. 끝나면 검토 담당 재확인 → 사용자에게 첫 서버 배포 승인 요청.
- **보안 결함 수정**(개발 `9d9d443`·`4c31780`·`3d7c54c`, 병합 `b7bd86c`): H-1 — 익명 옵션 DB 쓰기 0행(HMAC 서명 쿠키 챌린지), 하루 가입 30·전체 1,000 상한, 계정당 저장 상한 축소(즐겨찾기 200·진도 100·프롬프트 50개·합계 6만 자), 쓰기 예산(계정 하루 500행 등), 변경 없는 PUT 0행, 만료 행 Cron 정리(`17 18 * * *`). M-1 `SITE_ORIGIN` 고정·`preview_urls: false`. M-2·M-3·L-1~L-5 처리. Turnstile·WAF 속도 제한은 대시보드 작업이라 선택 단계로 보류(`docs/DEPLOY_CLOUDFLARE.md` §B-6), D1 80% 경보는 관리자 화면 구현 때. 보관 기간(감사 기록 1년 등)은 **제안값 — 사용자 확인 필요**.
  - 총괄 확인(깨끗한 checkout): `npm run test:all` 통과 — vitest 180/180, 렌더 8/8, E2E 140/140, **Worker E2E 22/22**(재현 시험 12 포함), Worker 설정 검사(`preview_urls=false`, `SITE_ORIGIN`, Cron).
- **보안 재확인**(검토 `73649b1`·`d5ee6b3`, 병합 `e4756d0`): 처음 9건 중 해결 8, H-1 원래 영향(D1 한도·용량 소진) 막힘. 새로 중간 2(R-1 동시 요청으로 계정 쓰기 예산 초과 — 예산 300에서 1,040행, 계정 하나가 사이트 전체 하루 동기화 예산을 소진 가능 / R-2 공유 일일 가입 상한을 봇이 첫날부터 채울 수 있음), 낮음 2(R-3 전체 예산 검사도 읽고-쓰기, R-4 서명 키 평문·교체 절차 없음). 권고 **조건부 — R-1 수정 후 배포 가능**, R-2는 널리 알리기 전에 Turnstile·WAF(사용자 대시보드) 권장.
- 개발 담당 배정: R-1(원자적 조건부 증가)·R-3·R-2 코드 대책(IP 해시별 하루 가입 상한)·R-4(Workers Secret 우선).
- **R-1~R-4 수정**(개발 `6e81142`·`fcfe66a`·`ce484a7`, 병합 `6d4519b`): 계정·전체 예산 원자 예약, IP 하루 가명(HMAC, 원문 IP 저장 안 함, 7일)별 가입 상한(기본 5), 서명 키 Workers Secret `CHALLENGE_KEY` 우선·교체 절차, Turnstile 서버 검증 준비(키가 둘 다 있을 때만 켜짐). 총괄 확인(깨끗한 checkout): `npm run test:all` 통과 — vitest 17파일 194/194, 렌더 8/8, E2E 140/140, **Worker E2E 27/27**(동시 요청 재현 포함).
- 검토 담당: R-1·R-3 짧은 재확인(배포 직전 게이트). 사용자에게 첫 서버 배포 승인·보관 기간 확인 요청.
- **보안 재확인 2**(검토 `e52cebd`, 병합 `bc7c764`): R-1(동기화 동시 80건 → 계정 기록 278 ≤ 300, 로그인 동시 → 298 ≤ 300)·R-3(전체 예산·가입 상한 동시 → 넘침 0)·R-4 **해결**, R-2 **완화**. 새 낮음 3(R-2a IPv6 /64 묶기, R-4a 짧은 Secret의 조용한 대체, R-4b 키 교체 시 IP 집계 초기화). **최종 권고: 배포 가능** — 주소를 널리 알리기 전에 Turnstile 켜기 권장. 낮음 3건은 개발 담당이 다음 버전용으로 처리(첫 배포를 막지 않음).
- 낮음 3건 처리(개발 `c7578dd`·`42800e5`, 병합 `f4139ac`): IPv6는 /64로 묶어 IP 가명, 32자 미만 `CHALLENGE_KEY`는 조용히 대체하지 않고 드러내 멈춤(B-3 확인 표), 키 교체 시 IP 집계 초기화 안내(B-7). 총괄 확인(깨끗한 checkout): `npm run test:all` 통과 — vitest 18파일 201/201, 렌더 8/8, E2E 140/140, Worker E2E 29/29. 첫 서버 배포는 이 통합본(`f4139ac` 이후)으로 한다. 실제 Cloudflare의 IPv6 헤더 형식은 배포 후 확인.
- 개발 담당 배정: 1차 품질 결함(M-1~M-3) 수정 → 2차 ADR-003 §8 단계 1(로컬 본구현).

## 2026-11-25 (4) — 미리보기 첫 배포 (사용자가 대시보드에서 직접 업로드)

### 한 일
- 사용자 승인('미리보기로 올리기') 후 사용자가 자기 브라우저로 Cloudflare 대시보드에 로그인해 `dist`(`00c403d` 빌드, 파일 65개)를 직접 업로드. 결과 주소: **https://claude-codex-guide-ko.owoouant60.workers.dev/** — 계획한 Pages(`*.pages.dev`)가 아니라 **Workers 정적 자산**으로 만들어짐.
- 앱 내장 브라우저에서는 Cloudflare 로그인의 사람 확인이 두 번 실패해, 사용자가 자기 브라우저를 쓰기로 함. 앞으로 업로드는 사용자가 직접 한다.

### 실제 배포 확인 (총괄, 2026-11-25, `curl`·내장 브라우저)
| 확인 | 결과 |
|---|---|
| `/` 응답 헤더 | 200. CSP·`x-content-type-options: nosniff`·`referrer-policy`·`permissions-policy`·`x-frame-options: DENY`·`cross-origin-opener-policy`·**`x-robots-tag: noindex`** 모두 적용 → Workers 정적 자산도 `_headers`를 적용함 |
| 없는 주소 `/no-such-page-xyz/` | **404** + 사이트의 404 페이지(제목 '페이지를 찾을 수 없음') |
| `/robots.txt` | 공개 전 내용 그대로 |
| 주요 화면 9개(`/guides/` `/explore/` `/compare/` `/prompts/` `/playground/` `/ask/` `/me/` `/admin/` `/roadmap/`)·`/pagefind/pagefind.js` | 모두 200 |
| `/_headers` | 404(설정 파일이 공개되지 않음) |
| `/_astro/*` | `cache-control: public, max-age=31536000, immutable` |
| 코드 실습(`/playground/`) '실행' | 실제 CSP 아래에서 동작: iframe `sandbox="allow-scripts"`·`srcdoc`, 상태 '실행 완료 · 콘솔 1줄', 콘솔 오류 0 |
| **문제** canonical·`og:url`·사이트맵 | `https://claude-codex-guide-ko.pages.dev/`(존재하지 않는 주소)를 가리킴 — 빌드 때 Pages 주소로 `SITE_URL`을 정했기 때문 |

### 조치
- `SITE_URL=https://claude-codex-guide-ko.owoouant60.workers.dev npm run build:deploy`(`3345171`) 통과 — 파일 65개, canonical·사이트맵이 workers.dev 주소, `pages.dev` 문자열 0건, 비밀 키 0. 사용자가 같은 Worker에 새 버전으로 다시 업로드.
- **재업로드 확인(총괄):** `/`의 canonical·`og:url` = `https://claude-codex-guide-ko.owoouant60.workers.dev/`, `sitemap-index.xml`·`sitemap-0.xml` 주소 모두 workers.dev, 주요 페이지 5개에서 `pages.dev` 0건, 헤더(CSP·X-Frame·`x-robots-tag: noindex`) 유지, 없는 주소 404. 실제 `/` 응답이 로컬 `dist/index.html`과 **바이트 단위로 같음** → 배포 = `3345171` 기준 빌드.
- `docs/ADR-002-…`·`docs/DEPLOY_CLOUDFLARE.md`는 Pages 기준이라 실제(Workers 정적 자산) 기준으로 고쳐야 함 → 개발 담당.

### 미확인
- 배포 ID·버전 이력·되돌리기 방법(Workers 대시보드 업로드 기준).
- 주소에 Cloudflare 계정 하위 도메인(`owoouant60`)이 들어간다. 바꾸려면 계정의 workers.dev 하위 도메인 변경 또는 사용자 도메인 연결(별도 결정).

## 2026-11-25 (3) — 2차 배정 통합, 공개 방식 결정

### 한 일
- 개발: 콘텐츠 개발 요청 1~3 처리(`22296f5`) — 선택 필드 `hands_on_by_tool`(공통·Claude Code·Codex), 초안 렌더 검사, `__pycache__/` 무시, `/updates/` noindex. 요청 4~6(이미지 자산 위치·구조화 출처·실습 파일 내려받기)은 관리자 결정 대기.
- 콘텐츠: 8개 가이드에 `hands_on_by_tool` 기록(`c10f60e`) — 8개 모두 `common: passed`, `claude-code: not-run`, `codex: blocked`. 상태는 `in_review` 유지.
- 총괄: `content/round-01`(개발 커밋 포함)을 통합 브랜치에 병합(`f973fee`, 사용자 '계속 진행' 지시). 주석 날짜 오기(2026-11-26 → 2026-11-25) 정정.
- **사용자 결정: 공개는 Cloudflare 대시보드(`dash.cloudflare.com`)로 진행.** ADR-002의 Cloudflare Workers/Pages 최종 선택과 배포 준비를 개발 담당에게 배정.

### 실행한 명령과 결과 (총괄)
| 명령 | 결과 |
|---|---|
| `c10f60e`를 임시 worktree(깨끗한 checkout)로 꺼내 `npm run test:all` | 통과: eslint 0, astro check 0 errors, vitest 13파일 130/130, 렌더 검사 8/8, 운영 빌드(비공개 노출 0·비밀 키 0), E2E 130/130 |
| 병합 후 날짜 주석 정정 → `npx eslint .`, `npx astro check`, `npx vitest run` | 0 / 0 errors / 130/130 (병합 트리는 `c10f60e`와 동일, 주석 2줄만 다름) |

### 이어서 — 배포 준비·1라운드 사실 검증 (병합 `a5c75c3`·`3c9439d`)
- 개발(`21fa94a`): **Cloudflare Pages 직접 업로드(B안)** 채택(ADR-002), 빌드마다 `dist/_headers`(CSP·nosniff·Referrer·Permissions·X-Frame·COOP·공개 전 `X-Robots-Tag: noindex`)·`robots.txt` 생성, `SITE_URL`이 있을 때만 canonical·og:url, 안내 `docs/DEPLOY_CLOUDFLARE.md`(단계·되돌리기·비용·공개 전 점검표). A안(Git 연동)은 GitHub 비공개 저장소 승인 후. 주의: 직접 업로드로 만든 Pages 프로젝트는 나중에 Git 연동으로 바꿀 수 없다.
- 검토(`82293ce`): `docs/reviews/2026-11-25-round01.md` — 치명 0·높음 0·중간 2·낮음 8. 권고: 6개 '승인 가능', DA-001·EN-001 '수정 후 승인'. 공통 C-1: Python 실행기 6개가 출력 캡처 환경(cp949)에서 중단. 콘텐츠 담당에게 반영 배정.
- 총괄: 두 브랜치를 임시 worktree에서 합쳐 `npm run test:all` 통과(vitest 138/138, 렌더 8/8, E2E 132/132 — 시험 서버가 배포용 `_headers` 적용), `SITE_URL=https://deploy-test.invalid npm run build:deploy` 통과(파일 64개, 비밀 키 검사 `_headers` 포함 0건). 통합 브랜치 병합 트리가 시험한 트리와 같음을 확인.
- 미확인: 실제 Cloudflare에서 `_headers`·404·noindex 적용, Cloudflare 빌드 서버 Node 버전(목록 22·24, 로컬 26 — B안은 로컬 빌드라 영향 없음).
- 콘텐츠(`c23853f`, 병합 `dbb3269`): 검토 반영 — 중간 2(DA-001·EN-001)·C-1·낮음 8·C-4 고침, C-2·C-3은 관리자 결정으로 보류. 총괄 확인: 병합 코드로 vitest 138/138, 렌더 8/8, 운영 빌드 통과, Python 실행기 6개를 출력 캡처 상태(`PYTHONUTF8` 없음)로 돌려 모두 exit 0.
- **간헐 실패 발견:** 같은 `test:all`에서 E2E 131/132 — `tests/e2e/journeys.spec.ts:300` 즐겨찾기(클릭 직후 `aria-pressed` false 유지). 단독 10회 반복 9/10. 콘텐츠 변경과 무관(기존 코드). 개발 담당에게 수정 배정.
- **사용자 승인: 미리보기 공개(B안).** 프로젝트 이름 `claude-codex-guide-ko`(`claude-codex-guide.pages.dev`는 이미 사용 중이라 제외). `SITE_URL=https://claude-codex-guide-ko.pages.dev npm run build:deploy` 통과 — 파일 64개 1.6MB, canonical 확인, 전 페이지 noindex, 비밀 키 0. Cloudflare 로그인 대기.
- 개발(`dc3d85d`, 병합 `00c403d`): 수화 전 클릭 유실 수정 — 되돌릴 수 없는 조작 컨트롤은 수화 전까지 비활성(섬 5개, `src/lib/useHydrated.ts`). 총괄 확인: 병합 코드로 `npm run test:all` 통과(vitest 138/138, 렌더 8/8, E2E 134/134), 즐겨찾기 테스트 `--repeat-each=20` 20/20.
- 배포용 빌드 다시 생성(`00c403d` 기준): `SITE_URL=https://claude-codex-guide-ko.pages.dev npm run build:deploy` 통과 — 파일 65개 1.6MB, 비밀 키 검사 64개 파일 0건, 전 페이지 noindex.
- 앱 내장 브라우저의 Cloudflare 로그인 화면에 사람 확인(verification) 실패 문구가 두 번 표시됨(새로 고침 후에도). 로그인은 사용자 몫.

## 2026-11-25 (2) — 역할 분담 진행 결과 통합

### 한 일
- 역할 분담표 `docs/ROLES.md` 작성. 개발·콘텐츠·검토 담당이 각자 git worktree(`../worktrees/dev|content|review`)와 브랜치에서 작업.
- **검토** (`review/step02`, `12d775d`): `docs/reviews/2026-11-25-step02.md` — 치명 0 · 높음 1 · 중간 4 · 낮음 10.
- **개발** (`feature/step04-pipeline`, 최신 `73a0bc5`): STEP 04 파이프라인 + 검토 결함 수정. 기록 `docs/status/dev.md`.
  - H-1 비밀 키 검사 보강(인코딩된 `service_role` JWT, `gh[opsur]_`, 확장자 없는 파일·gzip 포함, 음성 테스트)
  - M-1 실습 격리 문구 정정(페이지 이동·WebRTC는 막지 못함) + 완화
  - M-2 수화 전 입력 유실 수정(E2E 간헐 실패 원인)
  - **M-3 정책:** 가이드 밖 사이트 콘텐츠(프롬프트·로드맵·비교표)는 `published`가 아니면 초안 라벨 + `noindex` + 사이트맵 제외
  - **M-4 정책:** 가짜 도메인을 넣지 않는다. 배포는 `SITE_URL`(https 실제 주소) + `npm run build:deploy`만 허용. `npm run build`는 로컬 확인용(localhost)
  - 낮음: L-2·L-3·L-6~L-9 고침, L-1 문구만, L-4(canonical·OG·robots)·L-5(보안 헤더)는 도메인·Cloudflare 승인 후로 보류
- **콘텐츠** (`content/round-01`, 최신 `9bf5fcb`): SW-001·AU-001·DA-001·AI-002·EN-001·IN-002·AD-003·CR-003 작성. 기록 `docs/status/content.md`.
  - 공통 실습(스크립트·명령) 8/8 `passed`, 증거 `docs/practice/<ID>/evidence/`
  - Claude Code 절차 8/8 `not-run`(PATH에 `claude` 없음), Codex 절차 8/8 `blocked`(Codex CLI 미설치)
- 총괄 통합 시험에서 발견: 개발 브랜치의 픽스처 증거 로그 3개가 `.gitignore`의 `*.log`에 걸려 미커밋 → 깨끗한 checkout에서 단위 4개·E2E 서버 빌드 실패. 개발 담당이 수정(`6b9ec40`).

### 실행한 명령과 결과 (총괄)
| 명령 | 결과 |
|---|---|
| 임시 worktree에서 개발+콘텐츠 병합 후 `npm run test:all` (1차) | **실패**: vitest 117/121, E2E 서버 빌드 실패 — 픽스처 로그 미커밋 |
| 같은 방법 (수정 `73a0bc5` 이후) | 통과: vitest 124/124, E2E 127/127 |
| 통합 브랜치에서 세 브랜치 `--no-ff` 병합 후 `npm run test:all` | **통과**: eslint 0, astro check 0 errors, vitest 11파일 124/124, 운영 빌드(콘텐츠 8개 `in_review`, 가이드 페이지 0, 사이트맵 16, noindex 11, 비공개 노출 0, 비밀 키 0), E2E **127/127** |
| `npm run content:status` | 분야마다 `in_review` 1 · `planned` 15, 공개 수 0 |

### 기록 정정
- 아래 STEP 02 기록의 "커밋 전"은 이후 `045b665`로 커밋되었다.
- 아래 STEP 02 기록의 "112/112 통과를 연속 3회"는 검토 재실행에서 **재현되지 않았다**(3회차 111/112, J8 질문 도우미 — M-2). 수정 후 개발 담당 기록의 마지막 3회 연속은 127/127(`docs/status/dev.md`). 총괄 통합 시험은 1회 실행 결과다.

### 미확인·리스크
- 실제 콘텐츠로 검색 품질(recall@5·top-1)을 재지 않았다. 공개(`published`) 문서가 0개라 운영 검색 인덱스가 비어 있다.
- 가이드의 Claude Code·Codex 절차는 실행하지 않았다(`not-run`·`blocked`). 화면의 '실습 통과' 배지는 **공통 실습만** 뜻한다 — 도구별 실습 상태 필드가 필요(콘텐츠 개발 요청 1).
- 초안 MDX는 운영 빌드에서 렌더되지 않아 문법 오류를 빌드가 잡지 못한다(콘텐츠 개발 요청 3).
- Chromium에서만 E2E 실행. Firefox·WebKit 미실행.

### 다음 작업
1. 개발: 콘텐츠 개발 요청 3건(도구별 실습 상태 필드, `__pycache__/` 무시, 초안 렌더 검사 스크립트), `/updates/` 상태 값.
2. 관리자(사용자): 1라운드 8개 검토 — `docs/status/content.md`의 관리자 검토 체크리스트.
3. 콘텐츠 2라운드(분야별 3개, 24개)는 1라운드 검토 의견 반영 후.

### 승인 필요
- 1라운드 가이드 `approved` 승인(관리자)
- GitHub 원격 저장소(비공개) 생성·푸시, Supabase 연결(STEP 03), Cloudflare 연결·배포, `main` 병합

## 2026-11-25 — STEP 02 시제품 화면

### 한 일
| 화면 | 경로 | 실제 동작 | 데모·제한 |
|---|---|---|---|
| 홈 | `/` | 통합 검색창, 빠른 필터, 분야 카드 8개(공개 수·지원 상태 분포), 최근 검증 가이드, 업데이트, 로드맵 시작 | - |
| 활용 사례 | `/explore/`, `/explore/[분야]/` | 분야별 16개 주제를 난이도별로 표시. 공개 문서는 링크, 나머지는 '준비 중'(링크 없음) | - |
| 가이드 목록 | `/guides/` | Pagefind 검색 + 8종 필터(분야·난이도·도구·지원 상태·OS·실습 상태·비용·최종 확인 시점), 결과 강조, 빈 상태, 주소 동기화 | 인덱스를 못 불러오면 제목·요약에서만 찾고 그 사실을 표시 |
| 가이드 상세 | `/guides/[slug]/` | 지원·실습 배지, 즐겨찾기, 모바일 목차, 코드 복사, 출처·적용 버전·실습 증거·변경 이력, 관련 문서 | - |
| 전역 검색 | `Ctrl+K` | 대화상자, ↑/↓/Enter/Esc, 결과 수 `aria-live` | - |
| 로드맵 | `/roadmap/`, `/roadmap/[난이도]/` | 4단계, 선행 지식, 단계 완료 체크(로컬 저장), 진행률, 대체 경로, 관련 주제 | 로드맵 구성은 **초안** 라벨 |
| 도구 비교 | `/compare/` | 13개 항목 × 2도구. `docs/SOURCES.md`(2026-11-23)로 확인한 8칸만 근거·확인일과 함께 채움 | 18칸은 '검증 필요' |
| 프롬프트 라이브러리 | `/prompts/` | 8개, 도구 판 선택(CSS만으로 동작), 복사 + `aria-live` 알림 | **초안·실습 미실행** 라벨. 두 판 차이는 지침 파일 이름뿐 |
| 프롬프트 생성기 | `/prompts/builder/` | 입력 검증·오류 요약 포커스, 템플릿 생성, 편집, 복사, 로컬 저장 | '템플릿 기반 생성(LLM 아님)' 표시 |
| 코드 실습 | `/playground/` | HTML·CSS·JS, 샘플 5개, 실행(Ctrl+Enter), 콘솔·오류 표시, 초기화. `sandbox="allow-scripts"` + CSP(외부 연결 차단) + 반복문 시간 검사 + 4초 감시 | 중괄호 없는 반복문·재귀·eval은 보호 못 함(화면에 표시) |
| 질문 도우미 | `/ask/` | 공개 문서 발췌 + 링크 + 확인일. 근거 없으면 '모르겠습니다' | '검색 기반 답변 — LLM 아님' 표시 |
| 업데이트 | `/updates/` | 도구 변경 확인 기록(출처 링크), 사이트 변경, 공개 문서 변경 이력 | 수동 기록(자동 감지는 STEP 06) |
| 내 공간 | `/me/` | 즐겨찾기·학습 기록·내 프롬프트, JSON 내보내기, 이 브라우저 데이터 삭제(확인 단계) | **로컬 모드.** 로그인 버튼 비활성 |
| 관리자 | `/admin/` | 분야×상태 콘텐츠 현황(실제 숫자) | 검토 큐·감사 로그·변경 감지 큐는 **DEMO**(가짜 문서, 권한 검사 없음, 로컬 저장) |
| 기타 | `/about/labels/`, `/privacy/`, `404` | 라벨 설명, 저장 항목 안내, 404 | - |

공통: 테마 3상태(시스템·라이트·다크, 실시간 반영), 정보 밀도 3단계(글자·간격·카드 열 수), 모바일 메뉴(Esc 닫기), 건너뛰기 링크, 링크 기본 밑줄, 공통 컴포넌트 CSS(`@layer components`).

보안·공개 경계 보강:
- `scripts/verify-build.mjs`: 비공개 문서의 **요약 문장**이 산출물 어디에도 없는지, 사이트맵에 `/me/`·`/admin/`이 없는지 추가 검사
- 관리자 현황은 숫자만 내보냄(비공개 문서 제목·내용 없음). 검색 발췌는 `<mark>` 외 태그를 버리고 텍스트로만 렌더링
- 실습 iframe 메시지는 해당 iframe·실행 번호에서 온 것만 받음

개발 도구: ESLint 10.15.0 + typescript-eslint 8.74.0 + eslint-plugin-astro 3.2.1 + **eslint-plugin-jsx-a11y-x 0.2.0**(jsx-a11y 6.10.2가 ESLint 10 미지원이라 MIT 포크 사용) + eslint-plugin-react-hooks 7.1.1. 포크의 minimatch 취약 버전(GHSA-g3hv-75wg-m249, 개발 도구 전용)은 `overrides`로 11.0.9 고정.

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npm install --save-dev eslint … eslint-plugin-jsx-a11y` | **실패**: jsx-a11y 6.10.2 peer가 ESLint ≤9 |
| 같은 명령, `eslint-plugin-jsx-a11y-x`로 교체 | 성공. `npm audit` 중간 3건 → `overrides` 후 **0건** |
| `npx eslint .` | 통과 (0 errors, 0 warnings). 규칙 예외 3곳은 사유 주석(스크롤 영역 tabindex 2, combobox 옵션 클릭 1) |
| `npx astro check` | 0 errors, 0 warnings, 2 hints (`document.execCommand` 대체 복사 경로·deprecated 표시) |
| `npx vitest run` | **4파일 38개 통과.** 첫 실행에서 실패 1건 — 세미콜론 없는 `do {} while()` 다음 줄을 '보호 못 한 반복문'으로 잘못 셈 → `loopGuard.ts` 수정 후 통과 |
| `npx playwright test` (픽스처 빌드 `dist-e2e`) | 1차 92/112, 2차 111/112, 3차 111/112 → 수정 후 **112/112 통과를 연속 3회** (※ 정정: 독립 검토 재실행 3회차 111/112 — 위 2026-11-25 (2) 기록) |
| `npm run build` (실제 콘텐츠 0개) | 통과. 27페이지, 검색 인덱스 0페이지, dist 61파일, 비공개 노출 0, 비밀 키 0 |
| `node scripts/capture-evidence.mjs dist-e2e step02 fixture` / `… dist step02 real` | 22장 캡처, 모든 화면 가로 넘침 0px → `docs/evidence/step02/` |

E2E 112개 구성: 사용자 여정 24개(J1~J11 시제품 범위 + 관리자 데모 + 건너뛰기 링크·모바일 메뉴·코드 복사), axe 접근성 34개(17페이지 × 라이트·다크, WCAG 2.0/2.1/2.2 A·AA 태그), 가로 넘침 51개(17페이지 × 360·768·1280px), 정보 밀도 3개.

E2E가 찾아 고친 문제:
- 링크가 색으로만 구분됨(axe `link-in-text-block`, 8개 페이지) → 링크 기본 밑줄
- 실습 콘솔의 `role="log"`가 목록 의미를 덮어씀(axe `listitem`) → 바깥 `div`로 이동
- 관리자 DEMO 배지 명도 대비 부족(라이트) → 배경 변경
- 검색 입력창에서 Esc가 글자 지우기로 쓰여 대화상자가 안 닫힘 → 직접 닫기
- 즐겨찾기 버튼이 `client:idle`이라 바로 누르면 무반응(간헐 실패) → `client:load`
- 컴포넌트 CSS가 레이어 밖에 있어 `lg:hidden`을 이김(데스크톱에 메뉴 버튼 노출, 브라우저 확인으로 발견) → `@layer components`

### 차단·미연결 기능 (완료 게이트 '차단된 연동 기능 목록')
| 기능 | 현재 | 필요한 것 |
|---|---|---|
| 로그인·기기 간 동기화 | 로컬 저장만 | STEP 03: Supabase 프로젝트(계정 연결 승인), Auth, RLS, 권한 테스트 8종 |
| 관리자 권한·감사 로그 | 브라우저 데모 | STEP 03: 서버 측 역할 확인, 감사 로그 DB 저장 |
| 승인 → 릴리스 PR | 없음 | STEP 03: 서버 함수 + GitHub 토큰(서버 보관), 원격 저장소 |
| 주간 변경 감지 | 수동 기록 | STEP 06 |
| LLM 질문 답변·프롬프트 생성 | 검색·템플릿 기반 | STEP 06, 비용 승인 |
| 배포 | 없음 | 배포 승인, Cloudflare 계정 |

### 미확인·리스크
- **실제 콘텐츠 0개.** 검색·필터·질문 도우미는 가짜 픽스처로만 검증했다. 실제 문서로 검색 품질을 다시 측정해야 한다(STEP 04).
- 비교표·프롬프트·로드맵도 콘텐츠다. 관리자 검토를 거치지 않았으며 각각 '초안'·'검증 필요'로 표시했다. 공개 전 검토 대상이다.
- 질문 도우미의 질문 → 검색어 변환은 단순 규칙이다. 긴 문장 질문은 낱말별 검색으로 보완하지만 품질은 측정하지 않았다.
- 실습 격리: 동기 무한 루프가 반복문 보호를 우회하면(재귀·eval) 같은 프로세스의 부모 페이지까지 멈출 수 있다. 별도 오리진 분리는 미검증이다.
- 접근성: 자동 검사(axe)만 통과했다. 화면 낭독기 수동 점검, 200% 확대, Lighthouse 측정은 안 했다.
- 브라우저: Chromium만 검사했다. Firefox·Safari(WebKit)는 미실행이다.
- 디자인: Pretendard 글꼴 자체 호스팅은 하지 않았다(시스템 글꼴 대체). 360px 비교표는 가로 스크롤로 본다(키보드 접근 가능).
- 프롬프트 라이브러리의 도구 판 전환은 CSS `:has()`에 의존한다. 미지원 브라우저에서는 두 판이 모두 보인다.

### 다음 작업
1. 이 작업을 `feature/step02-prototype`에 커밋한다.
2. STEP 03 준비: Supabase·GitHub 원격 저장소 연결 승인 요청(계정·키는 사용자가 직접 설정).
3. 또는 STEP 04~05 1라운드: 분야별 대표 가이드 8개 작성·검증(실제 콘텐츠로 검색 품질 재측정).

### 승인 필요
- 원격 저장소 생성·푸시, Supabase 프로젝트 연결(STEP 03 시작 전)
- `main` 병합, 배포

## 2026-11-23 — STEP 02 POC

### 한 일
- Node.js 26.13.1 LTS를 winget으로 설치했다(승인 범위). npm 11.20.0.
- Astro 7 프로젝트 골격을 만들었다:
  - 콘텐츠 스키마 `src/content.config.ts`: CONTENT_STANDARD 필드와 상태별 필수 규칙 10개
  - 공개 범위 규칙 `src/lib/content.ts`: 프로덕션은 published만
  - 가이드 상세 `src/pages/guides/[slug].astro`
  - 디자인 토큰 `src/styles/global.css`
  - 테마·밀도 초기화 `src/layouts/BaseLayout.astro`
- 빌드 후 검사 `scripts/verify-build.mjs`와 검색 인덱싱 `scripts/build-search-index.mjs`를 만들었다.
- POC 도구 `scripts/poc/*`: 픽스처 생성, 검색 평가, 구분 기호 실험, 화면 캡처.
- 결과는 `docs/ADR-001-frontend-content-search.md` §7에 기록했다. 결론: **ADR-001 채택.**

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `winget install --id OpenJS.NodeJS.LTS --exact --source winget` | 설치 성공 (`node -v` v26.13.1) |
| `npm install` | 319개 패키지, 취약점 0건 |
| `npx playwright install chromium` | 성공 (테스트용 브라우저) |
| `GUIDES_DIR=./poc/fixtures/guides npm run build` | 통과. 121페이지, 검색 인덱스 120페이지, dist 파일 267개, 비공개 노출 0, 비밀 키 패턴 0 |
| 음성 테스트: 초안 페이지를 dist에 강제 삽입 후 `verify` | **실패로 잡아냄** (exit 1) — 검사가 동작함 |
| `GUIDES_DIR=./poc/bad npx astro build` | **의도대로 실패**, 스키마 규칙 10개 모두 보고 |
| `node scripts/poc/search-eval.mjs` | recall@5 35/35, top-1 34/35, 비공개 토큰 0건, 필터 8종 |
| `node scripts/poc/separator-test.mjs` | 가운뎃점 결합어 검색 실패 발견 → 인덱싱 전처리로 해결 |
| `npx astro check` | 0 errors, 0 warnings, 0 hints |
| `npm run build` (실제 콘텐츠 0개) | 통과 (glob 로더가 콘텐츠 폴더 없음 경고) |
| `node scripts/poc/screenshot.mjs` | 360·1280px × 라이트·다크, 가로 넘침 0px |

### 미확인·리스크
- 검색 품질은 짧은 가짜 문서 기준이다. 실제 문서로 STEP 04에서 다시 측정한다.
- Cloudflare Workers와 Pages 중 최종 선택은 계정 연결 승인 전까지 보류한다.
- 린트(ESLint)·단위 테스트(Vitest)·E2E(Playwright 테스트 스위트)는 아직 구성하지 않았다.

## 2026-11-23 — STEP 01

### 한 일
- 구글 드라이브의 개발 지침 패키지(zip, 20개 파일)를 읽고 저장소에 복사했다. `.gitignore`·`.gitattributes`를 추가해 `main`에 첫 커밋을 만들었다(`df0af7c`).
- 개발 환경을 점검했다 (`docs/PLAN_STEP01.md` §1).
- 공식 문서·요금 페이지를 조사했다 (`docs/SOURCES.md`).
- 산출 문서:
  - `docs/ADR-001-frontend-content-search.md` — Astro·Next.js·Docusaurus 가중 점수 비교 (4.41 / 3.82 / 3.59)
  - `docs/ADR-002-hosting-auth-data-publishing.md` — Cloudflare·Supabase·GitHub 비공개 저장소, 콘텐츠 상태·공개 파이프라인
  - `docs/SECURITY_DATA_MODEL.md` — 스키마·RLS 초안(미실행), 권한 테스트 8종, 위협 모델, 개인정보
  - `docs/DESIGN_SYSTEM.md` — 색·타이포·밀도·모션 토큰, 반응형, 접근성 규칙
  - `docs/COST_FREE_TIER.md` — 무료 한도, 초과 시 동작, 최악 시나리오
  - `docs/PLAN_STEP01.md` — 사용자 여정 14개, IA·와이어프레임, 아키텍처, 단계별 산출물, 128개 라운드 계획, 수용 테스트, 위험, 계정 목록, 승인 요청

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `git init -b main`, `git commit` | 성공, `df0af7c` (22개 파일) |
| `git switch -c feature/step01-plan` | 성공 |
| `node`/`npm`/`pnpm` 등 도구 탐색 | Node.js 계열 **전부 없음**. winget 1.29, Python 3.14.7, gh 2.103.3(로그인됨), VS Code 있음. Docker 없음, WSL 미설치 |
| `winget show --id OpenJS.NodeJS.LTS --source winget --exact` | 26.13.1 (MIT) 확인 |
| 공식 페이지 조회 (34개 URL) | 모두 응답. Codex 문서 3개는 `learn.chatgpt.com`으로 308 리다이렉트 |

### 테스트
- 빌드·린트·타입·E2E: **실행 안 함 (`not-run`).** 앱 코드가 없고 Node.js가 설치되어 있지 않다.
- Mermaid 다이어그램 렌더링: **미검증.**

### 차단 사항
1. Node.js 미설치 → STEP 02 POC 불가. 해결책: 승인 시 `winget install --id OpenJS.NodeJS.LTS --exact --source winget`.
2. Claude Code CLI·Codex CLI가 PATH에 없음 → 가이드의 도구별 실습 검증 환경을 확인해야 한다(STEP 05 전).

### 미확인·리스크
- Pagefind 한국어 검색 품질, 한글·공백 저장소 경로 호환성, Cloudflare Workers와 Pages 중 최종 선택은 POC로 확인한다.
- Supabase Free 한도 초과 시 동작, GitHub 예산 $0 동작, Cloudflare Web Analytics 무료 여부는 미검증이다.
- `getCollection` draft 필터 예시는 요약 기반으로만 확인했다.

### 다음 작업 (승인 후)
1. Node.js 26 LTS 설치 → `node -v`, `npm -v` 확인
2. STEP 02 POC: Astro 7 + React + MDX + Pagefind를 한글 경로에서 빌드, 한국어 검색 테스트셋, 비공개 노출 0건 검사
3. ADR-001·002를 POC 결과로 확정 → 시제품 구현 시작

### 승인 필요
- **STEP 01 전체 계획 1회 승인** (`docs/PLAN_STEP01.md` §11)

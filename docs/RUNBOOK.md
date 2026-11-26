# 운영 설명서 (RUNBOOK)

- 대상: 운영자(총괄·사용자). 이 PC(Windows PowerShell), 저장소 폴더에서 실행한다.
- `--remote`가 붙은 명령과 `npm run deploy`는 **운영 자원(Cloudflare·운영 D1)에 닿는다** — `npx wrangler login`(사용자 본인 브라우저) 뒤에만. 개발 담당은 로컬로만 시험한다.
- 처음 작성 2026-11-26(개발 담당, ADR-003 §8 단계 6). 공식 문서 확인일 2026-11-26(각 링크 옆 날짜는 페이지 수정일).
- 자세한 설정·근거: `docs/DEPLOY_CLOUDFLARE.md`(경로 B), `docs/SECURITY_DATA_MODEL.md`, `docs/ADR-003-cloudflare-full-stack.md`.

## 0. 명령 한눈에
| 할 일 | 명령 | 닿는 곳 |
|---|---|---|
| 배포(게이트 포함) | `$env:SITE_URL='https://claude-codex-guide-ko.owoouant60.workers.dev'; npm run deploy` | 운영 |
| 배포 전 확인만 | `npm run deploy -- --check-only` | 운영(읽기) |
| 새 글을 관리자 화면에 올리기만 | `npm run deploy -- --sync-only` | 운영(목록 쓰기) |
| 승인 결정을 MDX에 반영 | `npm run publish:apply -- --remote`(먼저 `-- --remote --dry-run`으로 보기) | 운영(읽기) + 이 PC 파일 |
| **처음 한 번만**: 예전에 공개한 글의 승인 이관 | `npm run publish:bootstrap -- --remote --admin <계정 ID>`(목록) → 같은 명령 `--yes`(§2) | 운영(쓰기 — `publications`가 비어 있을 때만) |
| 공개 게이트만 | `npm run publish:gate -- --remote`(긴급 따로 빌드할 때만 `--record`, §3) | 운영(읽기) |
| D1 백업 | `npm run backup -- --remote` | 운영(읽기, **내보내는 동안 다른 요청 막힘**) + 이 PC |
| 백업 파일 복원 확인 | `npm run backup:verify -- --file <파일.sql>` | 이 PC(임시 로컬 D1) |
| 지난 백업 정리만(주 1회) | `npm run backup -- --prune-only` | 이 PC(백업 폴더만) |
| 실시간 로그 | `npx wrangler tail --format json` | 운영(읽기) |
| 사용량 | `/admin/` → '사용량'(관리자 로그인) | 운영(읽기) |

## 1. 배포
1. 통합 브랜치를 받은 저장소 폴더에서 **커밋하지 않은 변경이 하나도 없게** 한다(가이드뿐 아니라 `public/`·`docs/practice/` 포함 — 내용 판에 들어가므로). `GUIDES_DIR`·`OUT_DIR` 환경 변수가 남아 있으면 지운다(`Remove-Item Env:GUIDES_DIR -ErrorAction SilentlyContinue`) — 남아 있으면 배포가 1단계에서 멈춘다.
2. 위 표의 배포 명령. 순서와 멈추는 조건은 `docs/DEPLOY_CLOUDFLARE.md` §B-2: 환경·커밋 확인 → **운영 D1에 적용 안 된 마이그레이션이 있으면 멈춤**(스키마 변경은 따로 확인 후 `npx wrangler d1 migrations apply DB --remote`) → 관리자 화면 목록 올리기 + **되읽어 같은지 확인** → **공개 게이트**(통과하면 게이트 통과 기록) → Worker 빌드(빌드 앞뒤로 기록과 대조) → **빌드 직후 다시 계산해 게이트 때와 같은지·저장소 변경 없는지** → `wrangler deploy` → 기록 지움.
   - 배포가 도는 동안(1~2분) 이 폴더의 파일을 고치지 않는다. 고치면 빌드 뒤 대조에서 멈춘다(안전한 쪽).
3. 끝나면 `Remove-Item Env:SITE_URL`, §B-3 확인 표대로 확인(`/api/health`, 헤더, 버전 URL 404, 첫 요청 CPU).
4. 배포한 버전 ID(출력의 `Current Version ID`)를 `docs/STATUS.md`에 적어 둔다 — 되돌릴 때 쓴다.

## 2. 가이드 한 개 공개 (관리자 워크플로)
원천: 글 **내용** = 저장소 MDX, **승인 결정** = 운영 D1 `publications`(관리자 화면에서만). MDX의 `published`·`approved_by: '관리자'`·`approved_at`은 복사본이고 `publish:apply`가 맞춘다(다르면 게이트가 막음). 승인은 **그때 본 내용 판(해시)**에 묶인다 — 승인 뒤 글을 고치면 다시 승인해야 공개된다.

**내용 판에 드는 것**(관리자 보안 검토 M-1, `src/lib/pipeline/publish.ts` `hashedFiles`): ① MDX 원문(상태·승인자·승인일 세 줄만 뺌) ② 본문이 쓰는 로컬 이미지(`media`에 없는 모식도 포함)·링크한 파일·MDX `import` 대상 — 가이드 옆 상대 경로와 `public/`(`/…`) 경로 모두 ③ `media[].src` ④ 실습 증거에 적은 파일 ⑤ **`docs/practice/<글 ID>/` 아래 파일**(본문이 코드 표기로만 가리켜도). **git이 추적하는 파일만** 넣는다(관리자 보안 재확인 R-1) — 실습을 돌려 생긴 `__pycache__` 같은 무시·미추적 파일은 판을 바꾸지 않고 게이트·배포 출력에 경고로만 나온다. 링크·디렉터리 연결은 따라가지 않는다. 이 중 하나라도 바뀌면 판이 바뀌어 다시 승인해야 한다. 검토 중 이상 글이 가리키는 파일이 없거나 저장소 밖이면 목록 만들기가 오류로 멈춘다(콘텐츠 검사도 막음). 관리자 화면의 '검토용 원문·결정 이력'에 이 파일 목록이 보인다 — 그림·실습 파일은 저장소에서 확인하고 승인한다. 미리보기가 잘린 글은 카드와 승인 확인에 '미리보기 n%'가 나온다.

1. 콘텐츠 담당이 글을 `in_review`로 올리고 검토 담당이 확인 → 총괄이 통합 브랜치에 병합.
2. `npm run deploy -- --sync-only` → 관리자 화면에 그 글과 **검토용 원문**이 올라온다.
3. 관리자(사용자)가 `/admin/`에서 원문을 보고 **승인**(확인 단계 있음) 또는 사유와 함께 **반려**. 반려 사유는 콘텐츠 담당에게 전한다.
4. `npm run publish:apply -- --remote` → `git diff`로 그 글의 세 줄(상태·승인자·승인일)만 바뀌었는지 확인 → 커밋 → `npm run deploy`.
5. 공개 내리기: `/admin/`에서 **승인 취소**(사유 필수) → `npm run publish:apply -- --remote`(그 글을 `in_review`로) → 커밋 → `npm run deploy`. 급하면 §3의 코드 되돌리기를 먼저(그 글이 없던 버전으로).

**처음 한 번(관리자 워크플로를 운영에 처음 올릴 때) — 승인 이관:** 운영에는 아직 `/admin/`(승인 API)이 없고, 그것을 올리는 배포는 공개 게이트(공개 글마다 승인 기록)를 요구한다 — 서로를 기다린다. 이 방식 전에 공개한 글(**그때 `published`인 글 전부**, 2026-11-26 기준 12개: 1라운드 8 + SW-006 + AU-011 + DA-015 + AI-006)은 **이미 사용자가 채팅으로 승인했고 `docs/STATUS.md` 승인 기록에 있다.** 그래서 `/admin/`에서 다시 누르지 않고 그 승인을 D1로 옮긴다(`npm run publish:bootstrap`). 순서:
1. 마이그레이션 `0003` 적용: `npx wrangler d1 migrations list DB --remote`로 '적용 안 됨' 확인 → `npx wrangler d1 migrations apply DB --remote`.
2. 관리자 지정(§5, `docs/DEPLOY_CLOUDFLARE.md` §B-4) — 이관 기록의 결정자가 될 계정.
3. `npm run publish:bootstrap -- --remote --admin <그 계정 ID>` → 보여 주는 목록(공개 글·내용 판·승인일, 넣지 않을 검토 중 글)을 확인 → 같은 명령에 `--yes`.
   - 넣는 것: 저장소에서 `published`인 글마다 지금 내용 판으로 '승인' 1행(결정 시각 = 그 글 `approved_at` 날 12:00 한국 시간 — 채팅 승인 날, 사유 '관리자 워크플로 이전 사용자 채팅 승인 이관 — docs/STATUS.md 승인 기록') + 감사 기록 `guide-approve-bootstrap`. `in_review`·`approved` 글은 넣지 않는다(그 글은 이관 뒤 `/admin/`에서).
   - 거절하는 경우: `0003` 미적용, **`publications`에 이미 행이 있음(두 번째부터 — 처음 한 번만)**, 그 계정이 관리자가 아님, 공개 글의 승인 표시가 `'관리자'`·승인일이 아님(먼저 MDX를 맞춰 커밋).
   - 넣은 뒤 되읽어 대조하고, 게이트 통과와 '`publish:apply`가 바꿀 글 없음'(승인일 그대로)을 확인한다.
4. `npm run deploy` — 목록 올리기 → 게이트 통과 → `/admin/`이 든 버전 배포.
5. 그 뒤 새 글은 위 1~4(검토 중 → `--sync-only` → `/admin/` 승인 → `publish:apply` → 배포).

**공개 전 원문이 운영 D1에 올라가는 것은 의도된 동작이다.** `--sync-only`·배포의 목록 올리기는 `in_review`·`approved` 글의 MDX 원문(60 KB까지)을 운영 D1 `guide_manifest.body`에 넣는다. 관리자가 사이트에서 검토하고 승인할 내용 판을 보게 하려는 것이다.
- 나가는 길은 관리자 API(`/api/admin/guides/detail`, 서버가 관리자 역할 확인)뿐이다. 정적 페이지·검색 색인·사이트맵·Worker 번들에는 넣지 않는다(빌드 검사가 Worker 번들까지 비공개 문장을 찾아 막는다).
- 다음 목록 올리기 때 통째로 바뀌고, 공개된 글의 원문은 두지 않는다. 초안(`draft`)은 원문을 올리지 않는다(목록에 제목·상태만).
- 운영 D1 백업(§6)과 Time Travel(7일)에도 들어간다 — 백업 파일을 나누지 않는 이유 중 하나.
- 공개 전 글을 운영 D1에 두고 싶지 않은 경우가 생기면: 그 글을 `draft`로 두거나, 관리자 검토를 로컬 미리보기로 하고 `--sync-only`를 하지 않는다(그러면 그 글은 승인할 수 없어 공개도 안 된다).

## 3. 되돌리기
| 무엇을 | 방법 | 주의 |
|---|---|---|
| **긴급 코드 수정 배포**(목록 올리기 단계가 운영 D1 문제로 안 될 때만) | `npm run publish:gate -- --remote --record` → `npm run build:worker:deploy` → `npx wrangler deploy` → `Remove-Item .wrangler\publish-gate.json` | 게이트는 그대로 거친다(기록 1시간 유효). 저장소는 커밋된 상태, `GUIDES_DIR` 없음. 되돌리기만이면 아래 Rollback이 먼저 |
| **코드·정적 페이지**(직전 배포가 문제) | 대시보드 Workers & Pages → `claude-codex-guide-ko` → Deployments → 이전 버전 Rollback, 또는 `npx wrangler rollback <버전 ID> -m "이유"`(`npx wrangler deployments list`로 최근 10개 확인) | 최근 100개 버전까지, 30일 넘은 버전은 지워질 수 있음. **D1 데이터·비밀 값·바인딩은 돌아가지 않는다** — 스키마를 바꾼 뒤 옛 코드로 돌리면 실패할 수 있음(공식: https://developers.cloudflare.com/workers/configuration/versions-and-deployments/rollbacks/ 11-19) |
| **데이터**(잘못된 쓰기·삭제, 7일 이내) | `npx wrangler d1 time-travel info claude-codex-guide --timestamp=<RFC3339>`로 확인 → `npx wrangler d1 time-travel restore claude-codex-guide --timestamp=<RFC3339>` | **DB를 그 자리에서 덮어쓴다**(진행 중 쿼리 취소). 출력에 나오는 '이전 bookmark'를 적어 두면 `--bookmark=<그 값>`으로 되돌릴 수 있다. 무료는 7일, 10분에 10번까지, 추가 비용 없음(https://developers.cloudflare.com/d1/reference/time-travel/ 11-20). **사용자 승인 후** |
| 데이터(7일 넘음) | §6-3 백업 파일로 복원 | 사용자 승인 후 |
| **콘텐츠 하나** | §2의 5(승인 취소 → apply → 배포) | |

## 4. 서명 키 교체
`docs/DEPLOY_CLOUDFLARE.md` §B-7 그대로: ① 지금 키를 `CHALLENGE_KEY_PREVIOUS`로 ② 새 값(32자 이상)을 `CHALLENGE_KEY`로(`npx wrangler secret put …`) ③ 5분 뒤 `npx wrangler secret delete CHALLENGE_KEY_PREVIOUS`. 교체하면 그날 IP별 가입 수가 새로 시작된다 — 한국 시간 오전 9시 직후가 깔끔. 교체 뒤 `/api/health`의 `signingKey`가 `secret`인지 확인. 키가 샌 것 같으면 ③을 바로.

## 5. 관리자 지정·해제
- 지정: `docs/DEPLOY_CLOUDFLARE.md` §B-4(내 공간 '계정 데이터 내보내기'로 ID 확인 → `npx wrangler d1 execute DB --remote --command "UPDATE users SET role='admin' WHERE id='…'"`).
- 해제: 같은 명령에 `role='user'`. 그 계정의 지난 결정 기록(`publications`)은 남는다(공개 근거).
- API·화면으로는 지정·해제할 수 없다(의도).

## 6. 백업·복원
### 6-1. 백업 만들기
```powershell
npm run backup -- --remote
```
- `wrangler d1 export`로 운영 D1 전체(표 구조 + 데이터)를 내보내고 → **빈 임시 로컬 D1에 넣어 보는 복원 확인** → 표별 행 수·sha256을 적은 설명 파일(`.json`) → 보관 기간이 지난 백업 삭제.
- 저장 위치: 기본 `사용자 폴더\claude-codex-guide-backups\d1-remote-YYYYMMDD-HHmmss.sql`(**저장소 밖**). 바꾸려면 `--dir <폴더>` 또는 환경 변수 `CXG_BACKUP_DIR`. 저장소 안 폴더는 `.gitignore`에 있을 때만 허용(`/backups/`는 무시 목록에 있음).
- **개인 데이터가 들어 있다**(표시 이름, 패스키 공개키, 즐겨찾기·진도·내 프롬프트, 감사 기록, 관리자 승인 기록, 공개 전 글 원문). 메일·메신저·클라우드 공유 폴더로 옮기지 않는다.
- 보관: **30일(2026-11-26 사용자 확정)**. 그보다 오래된 이 도구의 백업은 **백업할 때와 주 1회 점검(§8)의 `npm run backup -- --prune-only`**로 지운다(`--keep-days`로 바꿈). 정리 사이에는 30일을 며칠 넘겨 남을 수 있다(주 1회면 최대 약 37일). 계정을 삭제한 사용자의 데이터도 백업에는 최대 이 기간 남는다(`docs/SECURITY_DATA_MODEL.md` §6, `/privacy/`).
- **내보내는 동안 운영 D1의 다른 요청이 막힌다**(공식: https://developers.cloudflare.com/d1/best-practices/import-export-data/ 11-20). 사용이 적은 시각(한국 새벽, 정리 Cron 03:17은 피해서)에.
- 읽기 한도: 내보내기는 모든 행을 읽는다(무료 하루 500만 행 중). 지금 규모에서는 작다.

### 6-2. 백업 확인
```powershell
npm run backup:verify -- --file "$env:USERPROFILE\claude-codex-guide-backups\d1-remote-…sql"
```
빈 임시 로컬 D1에 넣어 보고 표별 행 수를 보여 준다. 필수 표(사용자·패스키·세션·동기화·감사·승인·목록)가 없으면 실패.

### 6-3. 복원(실제) — 사용자 승인 후
1. **7일 이내면 Time Travel이 먼저**(§3) — 파일보다 빠르고 정확하다.
2. 그보다 오래됐거나 DB가 통째로 망가졌으면 **새 D1에 넣고 바꿔 끼운다**(지금 DB를 덮어쓰지 않아 되돌릴 수 있음):
   1. `npm run backup:verify -- --file <파일>`로 그 파일 확인
   2. `npx wrangler d1 create claude-codex-guide-restore`
   3. `npx wrangler d1 execute claude-codex-guide-restore --remote --file <파일> --yes`(한 문장 100 KB, 파일 5 GiB까지)
   4. 행 수 확인(`npx wrangler d1 execute claude-codex-guide-restore --remote --command "SELECT COUNT(*) FROM users"`)
   5. 개발 담당이 `wrangler.jsonc`의 `database_id`를 새 DB로 바꿔 커밋 → `npm run deploy`
   6. 확인이 끝난 뒤 옛 DB를 지울지는 따로 결정(무료 계정은 DB 10개까지)
- 백업 시각 이후의 가입·동기화는 사라진다. 그동안 로그인한 사람은 다시 로그인해야 할 수 있다.

### 6-4. 정기 실행(제안 — 사용자 승인 사항, 설정하지 않았음)
주 1회 일요일 04:30(한국)에 Windows 작업 스케줄러로:
```powershell
schtasks /Create /TN "claude-codex-guide D1 backup" /SC WEEKLY /D SUN /ST 04:30 /TR "powershell -NoProfile -Command \"Set-Location '<저장소 폴더>'; npm run backup -- --remote *> '$env:USERPROFILE\claude-codex-guide-backups\last-run.log'\""
```
- 그 시각에 PC가 켜져 있고 `wrangler login`이 유효해야 한다(로그인이 풀리면 실패 — `last-run.log` 확인).
- 백업을 매주 돌리면 그때 지난 것도 지워진다. 백업 작업 대신 정리만 걸려면 같은 형식으로 `npm run backup -- --prune-only`(내보내기 없음, D1에 닿지 않음).
- 30일 보관이면 백업 4~5개가 남는다. Time Travel(7일)과 겹쳐 최근 일주일은 두 겹.

## 7. 한도 초과·장애 대응
무료 플랜은 결제 수단을 등록하지 않으면 **한도를 넘어도 과금되지 않고 그날 오류**가 난다(UTC 0시 = 한국 오전 9시에 초기화). 정적 페이지 읽기는 계속된다.

| 증상 | 원인 | 확인 | 조치 |
|---|---|---|---|
| 모든 API가 실패, 화면은 '로컬 모드' | Workers 하루 요청 10만 초과(1027) 또는 배포 문제 | 대시보드 Workers 지표, `npx wrangler tail` | 요청 한도면 오전 9시까지 기다림(정적 읽기는 정상). 배포 문제면 §3 되돌리기 |
| 일부 요청이 1102 | 요청당 CPU 10 ms 초과 | `wrangler tail`의 `outcome: exceededCpu`·`cpuTime` | 가끔(격리 첫 요청)은 정상 범위(`docs/status/dev.md` (11)). 계속되면 개발 담당에게(경로·시각 전달) |
| 동기화·로그인이 500 `server-error` | D1 하루 읽기 500만·쓰기 10만 초과, 또는 D1 장애 | 대시보드 D1 지표, `/admin/` 사용량 | 오전 9시까지 기다림. 봇 의심이면 §B-6(Turnstile·WAF) 켜기 |
| 가입 429 `signup-limit` / `signup-ip-limit` | 하루 가입 30명 / 같은 곳 5명 상한(앱) | `/admin/` 사용량 | 정상 동작. 봇이 채우면 §B-6. 값 조정은 `wrangler.jsonc` vars(개발 담당) |
| 저장 429 `user-write-budget` / `daily-write-budget` | 계정 하루 500행 / 사이트 하루 쓰기 예산(앱) | `/admin/` 사용량(80% 경보) | 오전 9시 초기화. 반복되면 봇 계정 확인(감사 기록) |
| 가입 403 `signup-closed` | 전체 1,000명 상한 | `/admin/` 사용량 '전체 계정' | 봇 계정 정리(DB) 또는 상한 조정(개발 담당) |
| 가입·로그인 503 `challenge-key-invalid` | `CHALLENGE_KEY`가 32자 미만이거나 이전 키만 있음 | `/api/health`의 `signingKey: invalid` | §4로 올바른 키 등록 |
| 쓰기가 모두 실패, 읽기는 됨 | D1 500 MB 초과 | `/admin/` 사용량 'D1 크기' | 오래된 기록 정리·상한 조정(개발 담당). 유료 전환은 사용자 결정 |
| `/admin/` 승인이 409 `stale-content` | 그 사이 목록이 다시 올라옴 | 화면 새로 고침 | 새 내용 판을 다시 보고 결정 |
| 배포가 게이트에서 멈춤 | 공개 글의 승인 기록 없음·취소됨·승인 뒤 내용 바뀜 | 출력의 ✕ 줄, `/admin/` '배포 막힘' | §2(승인 또는 apply로 내리기) |
| 배포가 '적용 안 된 마이그레이션'에서 멈춤 | 새 스키마 | 출력 표 | 내용 확인 후 `npx wrangler d1 migrations apply DB --remote` |
| 배포가 '환경 변수 GUIDES_DIR(OUT_DIR)가 있습니다'에서 멈춤 | 예전 시험용 설정이 셸에 남음 | 메시지 | `Remove-Item Env:GUIDES_DIR` 뒤 다시 |
| '커밋하지 않은 변경이 있습니다' / '빌드하는 동안 … 바뀌었습니다' | 작업 중인 파일, 다른 세션의 편집 | `git status` | 커밋하거나 되돌린 뒤, 배포 중에는 폴더를 건드리지 않고 다시 |
| '올린 목록이 보낸 값과 다릅니다' | 운영 D1 가져오기가 원문을 바꿈(예: 트랜잭션 낱말) | 출력의 글 ID | 개발 담당에게(그 글 ID 전달). 그동안 그 글은 승인하지 않음 |
| 빌드가 '공개 게이트 대조 실패'에서 멈춤 | 게이트를 거치지 않은 배포 빌드, 다른 글 폴더, 게이트 뒤 변경 | 출력 줄 | `npm run deploy`로 다시. 긴급 경로는 §3 첫 줄 |
| 목록 만들기가 '내용 판에 넣을 파일이 없습니다'에서 멈춤 | 검토 이상 글이 없는 그림·파일을 가리킴 | 출력의 경로 | 콘텐츠 담당이 파일 추가·경로 수정(콘텐츠 검사도 같은 오류) |

- 이상한 가입·로그인이 몰리면: `/admin/` 감사 기록 → 필요하면 대시보드 WAF 속도 제한·Turnstile(§B-6, 사용자 작업).
- 데이터가 이상하면 먼저 **쓰기를 멈추고**(필요하면 §3 코드 되돌리기) Time Travel 시각을 정한다 — 늦을수록 잃는 데이터가 늘어난다.

## 8. 정기 점검(주 1회 제안)
1. 백업(§6) — 설명 파일의 `verified: true`와 행 수가 지난주와 비슷한지. 이번 주에 백업하지 않으면 **`npm run backup -- --prune-only`**로 30일 지난 백업만 지운다(보관 약속).
2. `/admin/` 사용량: 80% 경보 없음, 최근 7일 추세.
3. `/admin/` 감사 기록: 모르는 관리자 결정·몰린 가입이 없는지.
4. 대시보드: Workers 요청 수, D1 읽기·쓰기 행(앱이 세지 못하는 값).
5. `/api/health`: `db: true`, `login: true`, `signingKey: secret`.

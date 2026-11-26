# 작업 분담표 (역할 배정)

> 기준일 2026-11-26 · 기준 커밋 `984dae8` (`feature/step02-prototype`) · 운영 Worker 버전 `8223b8c0`

## 0. 현재 배정 (2026-11-26, 사용자 지시 '1, 2 진행' + '가이드를 하나씩 업데이트한 다음 공개')

| 역할 | 브랜치 | 지금 할 일 |
|---|---|---|
| 개발 | `feature/step04-pipeline` | ADR-003 §8 단계 3 관리자 워크플로(실제 `/admin/` 승인·반려·공개 내리기, `publications`·감사 기록, `npm run deploy` 승인 대조 게이트) → 단계 6 운영 장치(D1 백업·복원, 사용량 화면, `docs/RUNBOOK.md`) |
| 콘텐츠 | `content/round-02`(새로) | 2라운드 가이드를 **한 건씩**: 분야 순환 SW → AU → DA → AI → EN → IN → AD → CR, 이 PC 무료 환경에서 실습 검증 가능한 주제, 분야별 3건·난이도 섞기. 1건마다 `in_review` 보고 |
| 검토 | `review/step02` | 콘텐츠 1건이 올라올 때마다 1라운드와 같은 기준(출처 대조·실습 재실행)으로 검토. 관리자 워크플로 완료 뒤 보안 검토 |
| 총괄 | `feature/step02-prototype` | 1건마다: 검토 결과 → 사용자에게 '승인하고 공개(배포)할까요?' → 승인 시 콘텐츠가 `published`로 전환 → 총괄이 검사·병합·배포·실제 주소 확인 |

**가이드 1건 공개 절차:** 콘텐츠 작성(`in_review`) → 검토 담당 확인(수정 요청 시 콘텐츠 반영) → 사용자 승인(이 승인이 그 1건의 공개·배포 승인) → 콘텐츠 `published` 전환 → 총괄 `test:all`·병합 → `build:worker:deploy`·`wrangler deploy` → 실제 주소 확인 → `docs/STATUS.md` 기록.
> 규칙의 원천은 `docs/AGENT_CORE.md`다. 이 문서는 **누가 무엇을 어디서 하는지**만 정한다.
> Claude Code든 Codex든, 이 표와 `docs/status/<역할>.md`를 읽으면 같은 역할을 이어받을 수 있다.

## 1. 현재 상황

| 구분 | 상태 | 근거 |
|---|---|---|
| STEP 01 조사·계획 | 완료, 사용자 승인 (2026-11-23) | `docs/PLAN_STEP01.md`, `docs/STATUS.md` |
| STEP 02 시제품 | 전 화면 구현(`045b665`), 독립 검토 결함 높음·중간 수정 완료 | `docs/reviews/2026-11-25-step02.md`, `docs/status/dev.md` |
| STEP 03 회원·관리자 | **차단** — Supabase 프로젝트·GitHub 원격 저장소 연결 승인 필요 | `docs/STATUS.md` 차단 목록 |
| STEP 04 콘텐츠 파이프라인 | 외부 계정 없이 되는 부분 구현(현황 집계·빌드 차단·증거·링크·검색 평가) | `docs/status/dev.md` |
| 콘텐츠 128개 | 1라운드 8개 `in_review`(관리자 승인 대기), 나머지 120개 `planned` | `docs/status/content.md` |

> 1차 배정(2026-11-25)은 끝나 통합 브랜치에 병합됨. 다음 배정은 `docs/STATUS.md` 2026-11-25 (2) '다음 작업'.
| 원격 저장소·배포 | 없음 (로컬 Git만) | `git remote -v` 빈 값 |

같은 폴더의 다른 결과물: `../ai-campus-guide.html`(대학생 AI 활용 자료 통합본, 2026-11-22 완료), `../ai-workbook.html`, `../me-campus-guide.html`, `../me-quest.html`. 이 사이트 작업과는 별개이며 진행 중인 작업 없음. `../코덱스 제작 지침서/`는 빈 폴더.

## 2. 역할

| 역할 | 브랜치 | 맡은 일 | 고치는 곳 | 고치지 않는 곳 |
|---|---|---|---|---|
| **총괄** | `feature/step02-prototype` (통합) | 상황 정리, 역할 배정, 사용자 승인 전달, 브랜치 통합(사용자 확인 후), `docs/STATUS.md` 통합 기록 | `docs/STATUS.md`, `docs/ROLES.md` | 각 역할 브랜치의 작업물 |
| **개발** | `feature/step04-pipeline` | STEP 04 콘텐츠 파이프라인(외부 계정 없이 가능한 부분), 검토 담당이 찾은 코드 결함 수정 | `scripts/`, `src/lib/`, `src/pages/`, `src/components/`, `src/content.config.ts`, `tests/` | `src/content/guides/` (콘텐츠 담당 영역) |
| **콘텐츠** | `content/round-01` | 1라운드 대표 가이드 8개(분야별 1개) 작성·출처 확인·실습 기록 | `src/content/guides/`, 가이드 실습 자료 | 코드·스키마·설정 파일 |
| **검토** | `review/step02` | `prompts/CROSS_REVIEW.md`에 따른 STEP 02 독립 검토, 테스트 재실행 | `docs/reviews/` | 코드·콘텐츠 (발견만 하고 고치지 않음) |

**작업 폴더** (각자 별도 git worktree, 저장소 밖 형제 폴더): 총괄 `claude-codex-guide/` · 개발 `../worktrees/dev/` · 콘텐츠 `../worktrees/content/` · 검토 `../worktrees/review/`. 각 폴더에서 `npm install`을 따로 한다.

### 1라운드 대표 가이드 (`docs/PLAN_STEP01.md` §6)
SW-001 포트폴리오 웹사이트 · AU-001 파일 일괄 이름 변경과 드라이런 · DA-001 CSV 데이터 품질 점검 · AI-002 프롬프트 템플릿 라이브러리 · EN-001 단위 변환·공학 계산 도구 · IN-002 Git 기본과 충돌 해결 · AD-003 CLAUDE.md 프로젝트 지침 설계 · CR-003 마크다운에서 PDF 보고서 제작

## 3. 협업 규칙

1. 각 역할은 **자기 브랜치에서만** 커밋한다. 원격 푸시·`main` 병합·배포·외부 계정 연결은 하지 않는다(사용자 승인 사항).
2. 진행 기록은 `docs/status/<역할>.md`(`dev.md`, `content.md`, `review.md`)에 적는다. `docs/STATUS.md`는 총괄이 통합할 때만 고친다(병합 충돌 방지).
3. 콘텐츠 스키마(`src/content.config.ts`)는 개발 담당만 바꾼다. **필드 추가만** 하고 삭제·이름 변경은 하지 않는다. 바꾸면 `docs/status/dev.md`에 적는다.
4. 콘텐츠 담당이 코드 수정이 필요하면 고치지 말고 `docs/status/content.md`의 '개발 요청'에 적는다. 검토 담당도 마찬가지로 `docs/reviews/`에만 적는다.
5. 가이드는 `draft` 또는 `in_review`까지만. `approved`·`published`는 관리자(사용자) 승인 후에만.
6. 실습을 실제로 돌리지 못한 절차(예: Codex CLI 없음)는 `not-run`·`blocked`로 적고 꾸며내지 않는다.
7. 끝낼 때 보고 형식은 `docs/AGENT_CORE.md` '응답 형식'(구현·변경 파일·실행한 테스트·미확인·다음 작업·승인 필요)을 따른다.

## 4. 통합 순서

1. 검토 담당 결과(`docs/reviews/`)에서 치명·높음 항목 → 총괄이 개발 담당에게 전달 → 개발 담당 수정.
2. 개발·콘텐츠 브랜치가 끝나면 총괄이 사용자에게 확인을 받고 `feature/step02-prototype`(통합 브랜치)에 합친다.
3. 합친 뒤 `npm run test:all`을 총괄이 다시 돌리고 `docs/STATUS.md`에 기록한다.
4. 실제 콘텐츠 8개로 검색 품질을 다시 잰다(개발 담당 평가 스크립트 사용).

## 5. 사용자 승인이 필요한 일 (대기 중)

| 항목 | 막는 단계 |
|---|---|
| ~~운영 기반(ADR-003) 확인~~ — 2026-11-26 승인, 첫 서버 배포 완료 | — |
| 배포(버전마다) | 관리자 워크플로·운영 장치·가이드 1건 공개 |
| 내 계정을 관리자로 지정(운영 D1 쓰기, `DEPLOY_CLOUDFLARE.md` B-4) | 실제 `/admin/` 사용 |
| AI 질문 도우미 사용 여부(ADR-003 §8 단계 4) | AI 기능 |
| 정기 백업 실행 등록(작업 스케줄러 등) | 자동 백업 |
| Turnstile·WAF(대시보드) | 주소를 널리 알리기 |
| (원안, ADR-003에서 재판단) GitHub 원격 저장소·Supabase 연결 | — |
| `main` 병합 | 정식 기준선 |
| 가이드 `approved` 승인 | 공개 |

## 6. 다른 AI에게 역할을 줄 때 쓰는 시작 문구

> 너는 이 저장소의 **[역할] 담당**이다. `docs/AGENT_CORE.md` → `docs/ROLES.md` → `docs/status/[역할].md` 순서로 읽고, ROLES.md §2의 네 역할 중 네 몫만 네 브랜치에서 진행하라. 다른 역할의 파일은 고치지 말고, 결과와 실행한 명령은 `docs/status/[역할].md`에 적어라.

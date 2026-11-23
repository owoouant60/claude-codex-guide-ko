# 데이터 모델·권한(RBAC+RLS)·위협 모델·개인정보 (STEP 01 초안)

- 상태: **설계 초안.** 아래 SQL은 실행하지 않았다. STEP 03에서 마이그레이션 파일과 자동 테스트로 확정한다.
- 근거: Supabase RLS 문서 (`docs/SOURCES.md`, 확인일 2026-11-23)

## 1. 공개 경계
| 영역 | 데이터 | 저장 위치 | 접근 |
|---|---|---|---|
| 공개 | `published` 가이드, 검색 인덱스, 사이트맵, 업데이트 이력 | 정적 빌드(Cloudflare) | 누구나 |
| 개인 | 프로필, 즐겨찾기, 내 프롬프트, 학습 진행, 설정 | Supabase `public` 스키마 + RLS | 본인만 |
| 관리 | 초안 사본, 검토·승인 감사 로그, 출처 감시·변경 큐, 통계 집계 | Supabase + RLS(관리자 함수) | 관리자만 |
| 비밀 | Supabase secret 키, GitHub 토큰, (추후) LLM 키 | 서버 함수·CI 비밀 변수 | 서버만 |

**비로그인 사용자:** 테마·밀도·로컬 즐겨찾기·로컬 학습 진행은 `localStorage`에만 저장한다. 로그인하면 서버로 병합할지 묻는다.

## 2. 역할 판단 원칙
- 관리자 여부는 `user_roles` 테이블과 `security definer` 함수로 판단한다.
- JWT의 `user_metadata`는 사용자가 직접 바꿀 수 있으므로 **권한 판단에 쓰지 않는다.**
- 브라우저의 역할 문자열은 화면 표시용이다. 모든 관리 동작은 DB 정책과 서버 함수에서 다시 검사한다.
- 관리자 지정은 소유자가 Supabase SQL 콘솔에서 직접 한다. API로 관리자를 지정하는 경로는 만들지 않는다.

## 3. 스키마·정책 초안 (미실행)
```sql
-- 공통: 모든 테이블 RLS 활성화, anon 권한 회수 후 필요한 권한만 부여
create table public.user_roles (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  role       text not null check (role in ('admin')),
  granted_at timestamptz not null default now()
);
alter table public.user_roles enable row level security;   -- 정책 없음 = API 접근 불가

create function public.is_admin() returns boolean
language sql stable security definer set search_path = ''
as $$
  select exists (select 1 from public.user_roles
                 where user_id = (select auth.uid()) and role = 'admin');
$$;

create table public.profiles (
  user_id      uuid primary key references auth.users(id) on delete cascade,
  display_name text check (char_length(display_name) <= 40),
  preferences  jsonb not null default '{}'::jsonb,   -- theme, density
  created_at   timestamptz not null default now()
);
create table public.bookmarks (
  user_id     uuid not null references auth.users(id) on delete cascade,
  document_id text not null,                          -- 예: 'SW-001'
  created_at  timestamptz not null default now(),
  primary key (user_id, document_id)
);
create table public.user_prompts (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references auth.users(id) on delete cascade,
  title      text not null check (char_length(title) <= 120),
  body       text not null check (char_length(body) <= 20000),
  tool       text not null check (tool in ('claude-code','codex','both')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create table public.learning_progress (
  user_id      uuid not null references auth.users(id) on delete cascade,
  document_id  text not null,
  stage        text not null,
  completed_at timestamptz not null default now(),
  primary key (user_id, document_id, stage)
);

-- 본인 행 정책 (bookmarks·user_prompts·learning_progress·profiles 동일 패턴)
alter table public.bookmarks enable row level security;
create policy bookmarks_select_own on public.bookmarks for select to authenticated
  using ((select auth.uid()) = user_id);
create policy bookmarks_insert_own on public.bookmarks for insert to authenticated
  with check ((select auth.uid()) = user_id);
create policy bookmarks_delete_own on public.bookmarks for delete to authenticated
  using ((select auth.uid()) = user_id);
revoke all on public.bookmarks from anon;

-- 관리자 전용
create table public.content_drafts (
  id          uuid primary key default gen_random_uuid(),
  guide_id    text not null,
  slug        text not null unique,
  body        text not null,
  metadata    jsonb not null,
  state       text not null check (state in ('draft','in_review','approved','rejected','archived')),
  git_ref     text,                                   -- 원본 브랜치/커밋
  author_id   uuid references auth.users(id),
  reviewer_id uuid references auth.users(id),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
alter table public.content_drafts enable row level security;
create policy drafts_admin_all on public.content_drafts for all to authenticated
  using ((select public.is_admin())) with check ((select public.is_admin()));

create table public.approval_audit (
  id         bigint generated always as identity primary key,
  draft_id   uuid not null references public.content_drafts(id),
  actor_id   uuid not null references auth.users(id),
  from_state text not null,
  to_state   text not null,
  note       text,
  created_at timestamptz not null default now()
);
alter table public.approval_audit enable row level security;
create policy audit_admin_read on public.approval_audit for select to authenticated
  using ((select public.is_admin()));
create policy audit_admin_insert on public.approval_audit for insert to authenticated
  with check ((select public.is_admin()) and actor_id = (select auth.uid()));
-- update/delete 정책 없음 + 모든 역할에 대해 수정·삭제를 막는 트리거(변경 불가 로그)

-- source_watch, source_changes: 관리자 읽기/검토 상태 변경. 감지 기록 쓰기는 CI(서버 비밀키)만
-- analytics_aggregate(day, page_group, count): 클라이언트 직접 접근 없음. 서버 함수에서만 증가
```
- 뷰를 만들 때는 `security_invoker = true`를 쓴다(없으면 RLS를 우회한다).
- 계정 삭제는 서버 함수가 secret 키로 `auth.users`를 삭제하고, 개인 데이터는 `on delete cascade`로 지운다. 감사 로그의 `actor_id`는 삭제 대신 익명화 정책을 STEP 03에서 정한다.

## 4. 권한 테스트 (STEP 03 필수, 하나라도 실패하면 출시 차단)
1. 비로그인(anon) 상태에서 개인·관리 테이블 select·insert는 모두 0행 또는 오류여야 한다.
2. 사용자 A가 B의 즐겨찾기·프롬프트·진행 기록을 조회·수정·삭제할 수 없어야 한다.
3. A가 `user_id = B`로 insert하면 거부되어야 한다.
4. 비관리자가 `content_drafts`·`approval_audit`·`source_*`에 접근할 수 없어야 한다.
5. 관리자를 포함한 모든 역할이 `approval_audit`를 update·delete할 수 없어야 한다.
6. 비관리자 토큰으로 승인·발행 서버 함수를 호출하면 403이어야 한다.
7. 빌드 산출물(`dist`)과 클라이언트 번들에 secret 키·토큰 패턴이 0건이어야 한다.
8. 프로덕션 빌드의 페이지·검색 인덱스·사이트맵에 비공개 상태 문서가 0건이어야 한다.

## 5. 위협 모델 (요약)
| 위협 | 대상 | 대응 | 검증 |
|---|---|---|---|
| 타 사용자 데이터 열람·수정 | 개인 테이블 | 본인 행 RLS, `with check`, anon 권한 회수 | §4-1~3 |
| 관리자 권한 상승 | 관리 기능 | `user_roles` + `security definer`, 서버 함수 재검증, `user_metadata` 미사용 | §4-4, 6 |
| 비밀 키 유출 | secret 키·GitHub 토큰 | 서버 비밀 변수만 사용, `.env` 커밋 차단, 빌드 후 키 패턴 검사, CI 비밀 스캔 | §4-7 |
| 미승인 콘텐츠 노출 | 초안·검토 문서 | 빌드 포함 규칙(`published`만), 빌드 후 검사 | §4-8 |
| XSS | 사용자 프롬프트, 관리자 미리보기 | 사용자 입력은 텍스트로만 렌더링, 마크다운 미리보기는 sanitize, CSP | 페이로드 테스트 |
| 실습 코드의 상위 문서 접근 | 코드 실습 | `sandbox="allow-scripts"`(same-origin 없음), `srcdoc`+CSP, `postMessage` 출처 검사, 무한 루프 보호 | 탈출 시도 테스트 목록 |
| 공급망 | npm 의존성 | lockfile, `npm audit`, 의존성 최소화, 라이선스 검토 | CI |
| 약관 위반 수집 | 변경 감지 | 등록된 공식 출처만, robots.txt 준수, 주 1회, 일반 User-Agent | 감지 로그 |
| 비용 악용 | Workers·Edge Function·(추후) LLM | 무료 한도 초과 시 차단되는 구조 유지, 레이트 리밋, LLM 미연결 | 사용량 대시보드 |
| 계정 탈취 | 관리자 계정 | 관리자 MFA(지원 범위는 STEP 03에서 확인), 세션 만료, 관리자 동작 감사 로그 | 수동 점검 |

## 6. 개인정보 최소화
- 수집: 이메일(인증용), 선택 표시 이름, 즐겨찾기, 내 프롬프트, 학습 진행, 화면 설정. 그 외 프로필 정보는 받지 않는다.
- 통계: 쿠키 없는 일 단위 페이지 그룹 집계만 한다. IP·User-Agent 원문은 저장하지 않는다.
- 사용자 권리: 내 데이터 JSON 내보내기와 계정 삭제(즉시 삭제)를 '내 영역'에서 제공한다.
- 고지: 로그인 화면과 개인정보 안내 페이지에 수집 항목, 목적, 보관 기간, 삭제 방법, 외부 처리자(Supabase·Cloudflare)를 적는다. Supabase Free의 로그 보존은 1일이다.

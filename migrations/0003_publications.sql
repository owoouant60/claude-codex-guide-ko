-- 관리자 워크플로(ADR-003 §8 단계 3): 공개 승인 기록과, 관리자 화면이 보는 가이드 목록.
-- 적용: wrangler d1 migrations apply DB --local (운영은 --remote, 총괄·사용자 작업)

-- 저장소 MDX의 가이드 목록 — npm run deploy가 배포할 때(그리고 시험 서버가 시작할 때) 통째로 바꿔 올린다.
-- 콘텐츠 원본은 저장소 MDX(ADR-003 §4(f))이고, 이 표는 관리자 화면이 '무엇을 승인하는지' 보여 주는 복사본이다.
-- body: 공개 전(검토 중·승인됨) 글의 원문 — 관리자 API로만 나간다(정적 산출물·Worker 번들에는 넣지 않음, verify-build 검사).
-- hashed_files: 내용 판 해시에 든 파일 목록 JSON(본문 이미지·링크·import·media·실습 증거·docs/practice/<ID>/). preview_bytes/source_bytes: 미리보기가 원문의 몇 %인지.
-- (2026-11-26 관리자 보안 검토 M-1·L-2 반영 — 이 마이그레이션은 아직 운영 D1에 적용 전이라 열을 여기서 더함)
CREATE TABLE guide_manifest (
  guide_id TEXT PRIMARY KEY,
  slug TEXT NOT NULL,
  title TEXT NOT NULL,
  category TEXT NOT NULL,
  editorial_status TEXT NOT NULL,
  hands_on_test_status TEXT NOT NULL,
  source_checked_at TEXT,
  content_updated_at TEXT,
  approved_by TEXT,
  approved_at TEXT,
  content_hash TEXT NOT NULL,
  hashed_files TEXT NOT NULL DEFAULT '[]',
  body TEXT,
  preview_bytes INTEGER,
  source_bytes INTEGER NOT NULL DEFAULT 0,
  synced_at INTEGER NOT NULL
);

-- 공개 승인 기록(추가만 — 고치거나 지우는 API 없음). 글의 현재 결정 = 그 글의 마지막 행.
-- 승인 결정의 원천은 이 표다(MDX의 approved_by·approved_at은 공개 화면용 복사본, npm run publish:apply가 맞춘다).
-- actor_id에 외래 키를 걸지 않는다: 관리자 계정을 지워도 '누가 승인했는지' 기록은 남아야 한다(docs/SECURITY_DATA_MODEL.md §6).
CREATE TABLE publications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  guide_id TEXT NOT NULL,
  action TEXT NOT NULL CHECK (action IN ('approve', 'reject', 'revoke')),
  content_hash TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  actor_name TEXT NOT NULL,
  reason TEXT,
  at INTEGER NOT NULL
);
CREATE INDEX publications_guide ON publications (guide_id, id);

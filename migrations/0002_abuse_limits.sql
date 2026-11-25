-- 보안 검토(docs/reviews/2026-11-26-auth-security.md) H-1·M-2·M-3·L-1·L-3 대응.
-- 1) 챌린지를 DB에 저장하지 않는다: 서명한 쿠키로 주고받는다(익명 요청은 DB에 한 행도 쓰지 않음, 가입 중단 시 이름이 남지 않음).
--    한 번만 쓰기는 '성공한 확인'의 챌린지 해시를 기본 키로 기록해 지킨다(같은 응답을 다시 보내면 키 충돌로 거부 → 원자적).
DROP TABLE auth_challenges;
CREATE TABLE used_challenges (
  challenge_hash TEXT PRIMARY KEY,
  used_at INTEGER NOT NULL
);
-- 서버 설정값(챌린지 서명 키 등). 처음 필요할 때 한 번 만든다.
CREATE TABLE app_config (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
-- 일별 사용량(UTC 날짜 기준, D1 무료 한도와 같은 기준): kind = signup·data_writes·auth_writes. 개인정보 없음, 7일 보관
CREATE TABLE usage_daily (
  day TEXT NOT NULL,
  kind TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, kind)
);
-- 계정별 하루 쓰기 예산(행 수)과 동기화 판(바뀌었을 때만 전체를 받기 위한 번호)
ALTER TABLE users ADD COLUMN quota_day TEXT NOT NULL DEFAULT '';
ALTER TABLE users ADD COLUMN quota_writes INTEGER NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN sync_rev INTEGER NOT NULL DEFAULT 0;
-- 정기 정리(Cron)용
CREATE INDEX sessions_expires ON sessions(expires_at);
CREATE INDEX audit_at ON audit_log(at);

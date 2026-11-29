// 패스키 이름(2026-11-29 사용자 요청 '패스키 이름도 구분이 되도록'): 기기의 '암호 키 선택' 창에 보이는 user.name·user.displayName.
// 서버(가입 옵션)와 브라우저(내 공간 안내, Signal API로 이름 맞추기)가 같은 규칙을 쓴다. 다른 모듈을 가져오지 않는다.
//
// 형식: '<표시 이름> (#<계정 ID 앞 4자>)' — 예: '관리자-노트북 (#Ab3x)'
// 가입 날짜 대신 계정 ID 조각을 붙인 이유:
//  - 같은 날 같은 이름으로 여러 번 가입한 경우(이번 사고: 지운 계정·가입 도중 실패한 패스키)도 구별된다 — 날짜는 같다.
//  - 계정 ID는 무작위 값(16바이트)이고 로그인 수단이 아니다. 앞 4자는 사람·기기에 대해 아무것도 알려 주지 않는다.
//    가입 날짜는 비밀번호 관리자(클라우드 동기화될 수 있음)에 남는 개인 활동 정보라 넣지 않는다.
//  - 내 공간에 같은 표시가 보여, 기기 목록의 어느 패스키가 지금 계정인지 맞춰 볼 수 있다.
// 길이: WebAuthn은 인증기가 user.name·displayName을 64바이트까지 자를 수 있다고 한다(W3C WebAuthn Level 3 §5.4.1·§5.4.3).
//       잘려도 구별 표시가 남도록 표시 이름 쪽을 줄여 전체를 64바이트 안에 맞춘다.

export const PASSKEY_NAME_MAX_BYTES = 64;
const enc = new TextEncoder();
const bytes = (s: string) => enc.encode(s).length;

/** 계정 ID 앞 4자 — 기기 목록에서 계정을 구별하는 표시 */
export const accountTag = (userId: string) => `#${userId.slice(0, 4)}`;

/** 기기 목록에 보이는 패스키 이름 */
export function passkeyName(displayName: string, userId: string): string {
  const suffix = ` (${accountTag(userId)})`;
  const name = displayName.trim() || '계정';
  if (bytes(name) + bytes(suffix) <= PASSKEY_NAME_MAX_BYTES) return name + suffix;
  let cut = [...name];
  while (cut.length && bytes(cut.join('') + '…') + bytes(suffix) > PASSKEY_NAME_MAX_BYTES) cut = cut.slice(0, -1);
  return `${cut.join('')}…${suffix}`;
}

/** WebAuthn user handle(가입 때 user.id = 계정 ID의 UTF-8 바이트)의 base64url — Signal API의 userId */
export function passkeyUserHandle(userId: string): string {
  let bin = '';
  for (const b of enc.encode(userId)) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

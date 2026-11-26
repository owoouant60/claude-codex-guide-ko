// 콘텐츠 상태 전환 규칙(ADR-002 §4). 예전 관리자 데모 화면용 — 지금 관리자 승인 규칙은 publishRules.ts. 단위 테스트만 쓴다.
// 실제 서비스에서는 이 규칙을 서버(Edge Function)와 DB 정책에서 다시 검사해야 한다 — 브라우저 검사는 편의일 뿐이다.

export type Status = 'draft' | 'in_review' | 'approved' | 'published' | 'archived';

export interface ReviewItem {
  id: string;
  title: string;
  status: Status;
  sourcesChecked: number;
  sourcesTotal: number;
  testStatus: 'not-run' | 'passed' | 'failed' | 'blocked';
}

export interface Transition {
  to: Status;
  action: string;
  needsNote?: boolean;
}

export const TRANSITIONS: Record<Status, Transition[]> = {
  draft: [{ to: 'in_review', action: '검토 요청' }],
  in_review: [
    { to: 'approved', action: '승인' },
    { to: 'draft', action: '반려', needsNote: true },
  ],
  approved: [{ to: 'published', action: '공개 처리(데모)' }],
  published: [{ to: 'archived', action: '보관', needsNote: true }],
  archived: [{ to: 'draft', action: '다시 작성' }],
};

/** 전환을 막는 이유 목록. 비어 있으면 허용. */
export function blockers(item: ReviewItem, to: Status, note = ''): string[] {
  const t = TRANSITIONS[item.status].find((x) => x.to === to);
  if (!t) return [`${item.status} → ${to} 전환은 허용되지 않습니다.`];
  const out: string[] = [];
  if (t.needsNote && !note.trim()) out.push(`${t.action}에는 사유가 필요합니다.`);
  if (to === 'approved') {
    if (item.sourcesTotal === 0) out.push('출처가 없습니다.');
    else if (item.sourcesChecked < item.sourcesTotal) out.push(`출처 확인이 끝나지 않았습니다(${item.sourcesChecked}/${item.sourcesTotal}).`);
    if (item.testStatus === 'failed') out.push('실습이 실패한 상태로는 승인할 수 없습니다.');
  }
  return out;
}

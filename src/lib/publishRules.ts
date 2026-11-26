// 공개 승인 규칙(ADR-003 §8 단계 3). Worker(관리자 API)와 Node 스크립트(npm run deploy의 게이트·publish:apply)가 함께 쓴다.
// 주의: Node가 이 파일을 타입 제거 방식으로 직접 실행한다 — 지울 수 있는 TS 문법만 쓰고, 상대 import에는 .ts를 붙인다.
//
// 원천(누가 무엇을 정하나):
// - 글 내용: 저장소 MDX(ADR-003 §4(f)).
// - 승인 결정(승인·반려·승인 취소, 누가·언제·어느 내용 판): D1 publications(관리자 화면에서만 기록, 서버가 역할 확인).
// - MDX의 editorial_status(published)·approved_by·approved_at: 공개 화면에 보이는 복사본. npm run publish:apply가 D1에서 맞추고,
//   npm run deploy의 게이트가 'published인데 그 내용 판의 승인 기록이 없음'을 막는다.
// - approved_by에는 사람 이름을 쓰지 않고 역할 이름(ADMIN_LABEL)만 — 공개 화면에 보이므로(표시 이름은 비공개 약속).

import { projectDate } from './projectDate.ts';

export const ADMIN_LABEL = '관리자';

export type Decision = 'approve' | 'reject' | 'revoke';
export const DECISIONS: readonly Decision[] = ['approve', 'reject', 'revoke'];

export interface LastDecision {
  action: Decision;
  hash: string;
  at: number;
}

/** 승인할 수 있는 MDX 상태(검토를 거친 글). 공개 중인 글도 승인 기록이 없으면(이전 방식으로 공개됨) 승인해 기록을 남길 수 있다 */
export const APPROVABLE = new Set(['in_review', 'approved', 'published']);
/** 반려할 수 있는 상태(공개 중인 글은 반려 대신 승인 취소) */
export const REJECTABLE = new Set(['in_review', 'approved']);
/** 공개 빌드에 들어가는 상태 — 이 상태면 그 내용 판의 유효한 승인 기록이 있어야 한다 */
export const NEEDS_APPROVAL = new Set(['approved', 'published']);

export type GateState = 'ok' | 'blocked' | 'approved-pending' | 'rejected' | 'changed' | 'review' | 'not-ready';

/** MDX의 공개 화면용 복사본(승인자·승인일). 공개 화면에 보이므로 승인 기록과 다르면 막는다(관리자 보안 검토 L-3) */
export interface ApprovalCopy {
  approvedBy: string | null;
  approvedAt: string | null;
}
/** 승인 기록에서 나와야 할 복사본 값: 역할 이름 + 승인한 날(프로젝트 시간대) */
export const expectedCopy = (last: LastDecision, timeZone?: string): ApprovalCopy => ({ approvedBy: ADMIN_LABEL, approvedAt: projectDate(last.at, timeZone) });

export interface Gate {
  state: GateState;
  /** 사람이 읽는 설명(관리자 화면·배포 게이트 메시지) */
  label: string;
}

/**
 * 한 글의 공개 판정. status = 저장소 MDX의 editorial_status, hash = 지금 내용의 해시, last = 그 글의 마지막 결정,
 * copy = MDX의 approved_by·approved_at(주면 공개 상태 글의 복사본도 확인). blocked면 npm run deploy가 빌드를 막는다.
 */
export function guideGate(status: string, hash: string, last: LastDecision | null, copy?: ApprovalCopy, timeZone?: string): Gate {
  const same = !!last && last.hash === hash;
  if (NEEDS_APPROVAL.has(status)) {
    if (!last) return { state: 'blocked', label: '공개 상태인데 승인 기록이 없음 — 관리자 승인 필요' };
    if (last.action === 'revoke') return { state: 'blocked', label: '승인 취소됨 — 공개에서 내려야 함(npm run publish:apply)' };
    if (last.action === 'reject') return { state: 'blocked', label: '반려됨 — 공개에서 내려야 함(npm run publish:apply)' };
    if (!same) return { state: 'blocked', label: '승인한 뒤 내용이 바뀜 — 다시 승인 필요' };
    if (copy) {
      const want = expectedCopy(last, timeZone);
      if (copy.approvedBy !== want.approvedBy || copy.approvedAt !== want.approvedAt)
        return { state: 'blocked', label: `공개 화면의 승인 표시(${copy.approvedBy ?? '없음'}, ${copy.approvedAt ?? '없음'})가 승인 기록(${want.approvedBy}, ${want.approvedAt})과 다름 — npm run publish:apply` };
    }
    return { state: 'ok', label: '승인된 내용 그대로 공개' };
  }
  if (status === 'in_review') {
    if (last?.action === 'approve' && same) return { state: 'approved-pending', label: '승인됨 — 공개 반영 대기(npm run publish:apply → npm run deploy)' };
    if (last?.action === 'reject' && same) return { state: 'rejected', label: '반려됨 — 수정 뒤 다시 검토' };
    if (last && !same) return { state: 'changed', label: '마지막 결정 뒤 내용이 바뀜 — 다시 검토' };
    return { state: 'review', label: '검토 대기' };
  }
  return { state: 'not-ready', label: '아직 검토 단계가 아님' };
}

/** 이 결정을 지금 내릴 수 있는가. 안 되면 오류 코드 */
export function decisionError(action: Decision, status: string, hash: string, last: LastDecision | null): string | null {
  if (action === 'approve') {
    if (!APPROVABLE.has(status)) return 'not-reviewable';
    if (last?.action === 'approve' && last.hash === hash) return 'already-approved';
    return null;
  }
  if (action === 'reject') return REJECTABLE.has(status) ? null : 'not-rejectable';
  return last?.action === 'approve' ? null : 'not-approved';
}

/** 반려·승인 취소 사유(필수, 500자까지) */
export const REASON_MAX = 500;

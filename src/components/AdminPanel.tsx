// 관리자 화면(ADR-003 §8 단계 3): 가이드 검토 큐·승인/반려/승인 취소·감사 로그.
// 권한은 서버가 정한다(세션 → users.role = 'admin'). 이 화면은 서버 응답(401·403·200)을 보여 줄 뿐 브라우저 값으로 권한을 판단하지 않는다.
// 승인은 '지금 보고 있는 내용 판(해시)'에 묶인다. 공개 반영은 운영자 PC의 npm run publish:apply → 커밋 → npm run deploy(게이트가 이 기록과 대조).
import { useCallback, useEffect, useState } from 'react';
import { api, serverState } from '@/lib/account';
import AdminUsage from './AdminUsage';
import { announce } from '@/lib/announce';
import { projectDateTime } from '@/lib/projectDate';
import { APPROVABLE, REASON_MAX, REJECTABLE, type Decision, type GateState } from '@/lib/publishRules';
import { CATEGORIES, EDITORIAL_NAME, testMeta, type EditorialStatus } from '@/lib/taxonomy';

interface DecisionOut {
  action: Decision;
  hash: string;
  by: string;
  reason: string | null;
  at: number;
}
interface GuideOut {
  id: string;
  slug: string;
  title: string;
  category: string;
  status: string;
  handsOn: string;
  sourceCheckedAt: string | null;
  contentUpdatedAt: string | null;
  hash: string;
  hasPreview: boolean;
  /** 검토용 원문이 원문의 몇 %인지(100 미만이면 잘림). 미리보기가 없으면 null */
  previewPercent: number | null;
  last: DecisionOut | null;
  gate: { state: GateState; label: string };
}
interface AuditRow {
  id: number;
  actor_id: string | null;
  action: string;
  target: string | null;
  at: number;
}

type View = 'checking' | 'no-server' | 'signed-out' | 'forbidden' | 'error' | 'ready';

const ACTION_NAME: Record<Decision, string> = { approve: '승인', reject: '반려', revoke: '승인 취소' };
const ERROR_TEXT: Record<string, string> = {
  'stale-content': '그 사이 저장소 내용이 바뀌어 목록이 새로 올라왔습니다. 새로 고친 내용을 다시 보고 결정하세요.',
  'already-approved': '이 내용 판은 이미 승인했습니다.',
  'not-reviewable': '검토 단계(검토 중·승인됨·공개)가 아닌 글은 승인할 수 없습니다.',
  'not-rejectable': '이 상태의 글은 반려할 수 없습니다(공개 중이면 승인 취소).',
  'not-approved': '승인된 글만 승인을 취소할 수 있습니다.',
  'reason-required': '사유를 적어 주세요.',
  'reason-too-long': `사유는 ${REASON_MAX}자까지입니다.`,
  'login-required': '로그인이 만료되었습니다. 내 공간에서 다시 로그인하세요.',
  forbidden: '관리자 권한이 없습니다.',
  'daily-write-budget': '오늘 사이트 전체의 서버 저장 한도에 도달했습니다(한국 시간 오전 9시에 초기화).',
};
const errText = (code: string | undefined) => (code && ERROR_TEXT[code]) || '처리하지 못했습니다. 잠시 뒤 다시 시도하세요.';
const catName = (k: string) => CATEGORIES.find((c) => c.key === k)?.name ?? k;
const statusName = (s: string) => EDITORIAL_NAME[s as EditorialStatus] ?? s;
const when = (t: number) => projectDateTime(t);
const ACTIONABLE = new Set<GateState>(['review', 'changed', 'blocked', 'approved-pending', 'rejected']);
const GATE_TONE: Partial<Record<GateState, string>> = { blocked: 'notice-danger', 'approved-pending': '', review: 'notice-warning', changed: 'notice-warning' };

function GuideCard({ g, onDone }: { g: GuideOut; onDone: () => Promise<void> }) {
  const [mode, setMode] = useState<Decision | null>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [detail, setDetail] = useState<{ body: string | null; files: { path: string; sha: string }[]; history: DecisionOut[] } | null>(null);

  const approvedNow = g.last?.action === 'approve' && g.last.hash === g.hash;
  const can: Record<Decision, boolean> = {
    approve: APPROVABLE.has(g.status) && !approvedNow,
    reject: REJECTABLE.has(g.status),
    revoke: g.last?.action === 'approve',
  };

  const loadDetail = async () => {
    if (detail) return;
    const r = await api<{ body: string | null; files: { path: string; sha: string }[]; history: DecisionOut[] }>('GET', `/api/admin/guides/detail?id=${encodeURIComponent(g.id)}`).catch(
      () => null,
    );
    if (r?.status === 200 && r.data) setDetail(r.data);
    else setError(errText((r?.data as { error?: string } | null)?.error));
  };

  const submit = async (action: Decision) => {
    setBusy(true);
    setError('');
    const r = await api<{ error?: string }>('POST', '/api/admin/guides/decision', { guideId: g.id, action, hash: g.hash, reason: action === 'approve' ? undefined : reason }).catch(
      () => null,
    );
    setBusy(false);
    if (r?.status === 200) {
      announce(`${g.id}을(를) ${ACTION_NAME[action]}했습니다.`);
      setMode(null);
      setReason('');
      setDetail(null);
      await onDone();
    } else setError(errText(r?.data?.error));
  };

  return (
    <li className="card" data-guide={g.id}>
      <h3 className="font-semibold">
        <span className="font-mono">{g.id}</span> {g.title}
      </h3>
      <p className="text-xs text-muted mt-1">
        {catName(g.category)} · 상태 <strong data-testid={`status-${g.id}`}>{statusName(g.status)}</strong> · {testMeta(g.handsOn)?.name ?? g.handsOn} · 출처 확인{' '}
        {g.sourceCheckedAt ?? '없음'} · 내용 갱신 {g.contentUpdatedAt ?? '없음'} · 내용 판 <code title={g.hash}>{g.hash.slice(0, 12)}</code>
        {g.previewPercent !== null && (
          <span data-testid={`preview-percent-${g.id}`}>
            {' '}
            · 미리보기 {g.previewPercent}%{g.previewPercent < 100 && ' — 나머지는 저장소 파일에서 확인'}
          </span>
        )}
      </p>
      <p className={`notice ${GATE_TONE[g.gate.state] ?? ''} mt-2 text-sm`} data-testid={`gate-${g.id}`} data-gate={g.gate.state}>
        {g.gate.label}
      </p>
      {g.last && (
        <p className="text-sm mt-2" data-testid={`last-${g.id}`}>
          마지막 결정: <strong>{ACTION_NAME[g.last.action]}</strong> · {g.last.by} · {when(g.last.at)}
          {g.last.hash !== g.hash && ' (그 뒤 내용이 바뀜)'}
          {g.last.reason && <> · 사유: {g.last.reason}</>}
        </p>
      )}

      <details className="mt-2" onToggle={(e) => (e.currentTarget as HTMLDetailsElement).open && void loadDetail()}>
        <summary className="text-sm cursor-pointer">{g.hasPreview ? '검토용 원문·결정 이력' : '결정 이력'}</summary>
        {detail && (
          <div className="mt-2 space-y-2">
            {detail.body !== null && (
              // 스크롤되는 영역은 키보드로도 스크롤할 수 있게 초점을 받는다(WCAG 2.1.1)
              <pre
                className="text-xs whitespace-pre-wrap break-words max-h-96 overflow-auto border rounded p-2"
                data-testid={`preview-${g.id}`}
                // eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex
                tabIndex={0}
                role="region"
                aria-label={`${g.id} 검토용 원문`}
              >
                {detail.body}
              </pre>
            )}
            {detail.body === null && <p className="text-xs text-muted">공개 중인 글은 공개 페이지에서 보세요(/guides/{g.slug}/). 검토용 원문은 공개 전 글에만 있습니다.</p>}
            <div className="text-xs" data-testid={`files-${g.id}`}>
              <p className="font-semibold">이 내용 판에 든 파일(원문 외 {detail.files.length}개 — 그림·실습 자료는 저장소에서 확인)</p>
              {detail.files.length > 0 && (
                <ul className="list-disc pl-5">
                  {detail.files.map((f) => (
                    <li key={f.path}>
                      <code>{f.path}</code> <span className="text-muted">{f.sha}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <ul className="text-xs space-y-1">
              {detail.history.length === 0 && <li>결정 기록 없음</li>}
              {detail.history.map((h) => (
                <li key={`${h.at}-${h.action}`}>
                  {when(h.at)} · {ACTION_NAME[h.action]} · {h.by} · 판 <code>{h.hash.slice(0, 12)}</code>
                  {h.reason && <> · 사유: {h.reason}</>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </details>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        {can.approve && mode === null && (
          <button type="button" className="btn btn-sm btn-primary" onClick={() => setMode('approve')} disabled={busy}>
            승인…
          </button>
        )}
        {can.reject && mode === null && (
          <button type="button" className="btn btn-sm" onClick={() => setMode('reject')} disabled={busy}>
            반려…
          </button>
        )}
        {can.revoke && mode === null && (
          <button type="button" className="btn btn-sm btn-danger" onClick={() => setMode('revoke')} disabled={busy}>
            승인 취소…
          </button>
        )}
      </div>
      {mode && (
        <div role="group" aria-label={`${g.id} ${ACTION_NAME[mode]} 확인`} className="mt-2 space-y-2">
          {mode === 'approve' ? (
            <p className="text-sm">
              내용 판 <code>{g.hash.slice(0, 12)}</code>을(를) 승인합니다. 이 판과 다른 내용은 공개되지 않습니다(바뀌면 다시 승인).
              {g.previewPercent !== null && g.previewPercent < 100 && (
                <strong data-testid={`approve-truncated-${g.id}`}> 화면 미리보기는 원문의 {g.previewPercent}%뿐입니다 — 나머지와 그림·실습 파일은 저장소에서 확인하고 승인하세요.</strong>
              )}
            </p>
          ) : (
            <label className="text-sm block">
              <span className="block">{ACTION_NAME[mode]} 사유(필수, {REASON_MAX}자까지)</span>
              <textarea className="field mt-1 w-full" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={REASON_MAX} rows={2} required />
            </label>
          )}
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className={`btn btn-sm ${mode === 'approve' ? 'btn-primary' : 'btn-danger'}`}
              onClick={() => void submit(mode)}
              disabled={busy || (mode !== 'approve' && !reason.trim())}
            >
              {ACTION_NAME[mode]} 확정
            </button>
            <button type="button" className="btn btn-sm" onClick={() => setMode(null)} disabled={busy}>
              취소
            </button>
          </div>
        </div>
      )}
      {error && (
        <p className="notice notice-warning mt-2 text-sm" role="alert">
          {error}
        </p>
      )}
    </li>
  );
}

export default function AdminPanel() {
  const [view, setView] = useState<View>('checking');
  const [guides, setGuides] = useState<GuideOut[]>([]);
  const [syncedAt, setSyncedAt] = useState<number | null>(null);
  const [audit, setAudit] = useState<AuditRow[]>([]);
  const [all, setAll] = useState(false);

  const load = useCallback(async () => {
    const server = await serverState();
    if (!server.available || !server.login) return setView('no-server');
    const r = await api<{ guides: GuideOut[]; syncedAt: number | null }>('GET', '/api/admin/guides').catch(() => null);
    if (r?.status === 401) return setView('signed-out');
    if (r?.status === 403) return setView('forbidden');
    if (r?.status !== 200 || !r.data) return setView('error');
    setGuides(r.data.guides);
    setSyncedAt(r.data.syncedAt);
    const a = await api<{ audit: AuditRow[] }>('GET', '/api/admin/audit').catch(() => null);
    setAudit(a?.status === 200 && a.data ? a.data.audit : []);
    setView('ready');
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const count = (s: GateState) => guides.filter((g) => g.gate.state === s).length;
  const shown = all ? guides : guides.filter((g) => ACTIONABLE.has(g.gate.state));

  return (
    <section aria-labelledby="admin-work" data-testid="admin-panel" data-state={view}>
      <h2 id="admin-work" className="text-xl font-bold">
        검토·승인
      </h2>
      {view === 'checking' && <p className="text-sm text-muted mt-2">관리자 권한을 확인하는 중…</p>}
      {view === 'no-server' && (
        <p className="notice mt-2 text-sm">
          이 배포에서는 관리자 기능을 쓸 수 없습니다(서버 기능이 없는 정적 사이트이거나 이 주소에서는 로그인할 수 없음). 위 표는 빌드 시점의 숫자입니다.
        </p>
      )}
      {view === 'signed-out' && (
        <p className="notice mt-2 text-sm">
          관리자 기능은 로그인한 관리자만 쓸 수 있습니다. <a href="/me/">내 공간</a>에서 패스키로 로그인한 뒤 다시 여세요.
        </p>
      )}
      {view === 'forbidden' && (
        <p className="notice notice-warning mt-2 text-sm" role="alert">
          이 계정에는 관리자 권한이 없습니다. 관리자 지정은 운영자가 데이터베이스에서만 합니다(docs/DEPLOY_CLOUDFLARE.md §B-4).
        </p>
      )}
      {view === 'error' && (
        <p className="notice notice-warning mt-2 text-sm" role="alert">
          관리자 목록을 불러오지 못했습니다. 잠시 뒤 새로 고치세요.
        </p>
      )}
      {view === 'ready' && (
        <>
          <p className="text-sm mt-2" data-testid="admin-summary">
            검토 대기 {count('review') + count('changed')} · 승인됨(공개 반영 대기) {count('approved-pending')} · 공개 {count('ok')} · <strong>배포 막힘 {count('blocked')}</strong> · 반려{' '}
            {count('rejected')}
          </p>
          <p className="text-xs text-muted mt-1">
            목록은 마지막 배포(또는 <code>npm run deploy -- --sync-only</code>) 때 저장소에서 올린 것입니다{syncedAt ? ` (${when(syncedAt)})` : ''}. 승인한 글은 운영자 PC에서{' '}
            <code>npm run publish:apply -- --remote</code> → 커밋 → <code>npm run deploy</code>로 공개됩니다.
          </p>
          <label className="text-sm flex items-center gap-1 mt-3">
            <input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} />
            처리할 것 말고 전체 보기({guides.length}개)
          </label>
          {shown.length === 0 ? (
            <p className="text-sm text-muted mt-3">처리할 글이 없습니다.</p>
          ) : (
            <ul className="mt-3 space-y-3" data-testid="admin-guides">
              {shown.map((g) => (
                <GuideCard key={`${g.id}-${g.hash}-${g.last?.at ?? 0}`} g={g} onDone={load} />
              ))}
            </ul>
          )}

          <AdminUsage />

          <section aria-labelledby="admin-audit" className="mt-8">
            <h2 id="admin-audit" className="text-xl font-bold">
              감사 기록 <span className="text-sm text-muted font-normal">(최근 100건 · 고치거나 지울 수 없음)</span>
            </h2>
            {/* 가로로 스크롤되는 표는 키보드로도 스크롤할 수 있게(WCAG 2.1.1) */}
            {/* eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex */}
            <div className="table-wrap mt-3" tabIndex={0} role="region" aria-label="감사 기록 표">
              <table className="data-table" data-testid="admin-audit">
                <thead>
                  <tr>
                    <th scope="col">시각</th>
                    <th scope="col">동작</th>
                    <th scope="col">대상</th>
                    <th scope="col">계정(앞 8자)</th>
                  </tr>
                </thead>
                <tbody>
                  {audit.map((a) => (
                    <tr key={a.id}>
                      <td>{when(a.at)}</td>
                      <td>{a.action}</td>
                      <td>{a.target ?? ''}</td>
                      <td>
                        <code>{a.actor_id?.slice(0, 8) ?? ''}</code>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </section>
  );
}

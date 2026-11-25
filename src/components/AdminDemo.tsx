// 관리자 화면 데모(J12 흐름 미리보기). 실제 권한 검사·서버 저장·GitHub PR이 없다.
// 가짜 예시 문서(DEMO-*)의 상태를 이 브라우저(localStorage)에서만 바꾸고 감사 로그를 남긴다.
import { useEffect, useState } from 'react';
import { announce } from '@/lib/announce';
import { KEYS, readJSON, writeJSON } from '@/lib/storage';
import { useHydrated } from '@/lib/useHydrated';
import { blockers, TRANSITIONS, type ReviewItem, type Status } from '@/lib/workflow';
import { EDITORIAL_NAME } from '@/lib/taxonomy';
import { projectDateTime } from '@/lib/projectDate';

interface AuditEntry {
  at: string;
  item: string;
  from: Status;
  to: Status;
  note: string;
}
interface DemoState {
  items: ReviewItem[];
  log: AuditEntry[];
}

const SEED: ReviewItem[] = [
  { id: 'DEMO-01', title: '[예시] 데모 문서 A — 출처 확인 완료', status: 'in_review', sourcesChecked: 3, sourcesTotal: 3, testStatus: 'passed' },
  { id: 'DEMO-02', title: '[예시] 데모 문서 B — 출처 확인 중', status: 'in_review', sourcesChecked: 1, sourcesTotal: 3, testStatus: 'not-run' },
  { id: 'DEMO-03', title: '[예시] 데모 문서 C — 실습 실패', status: 'in_review', sourcesChecked: 2, sourcesTotal: 2, testStatus: 'failed' },
  { id: 'DEMO-04', title: '[예시] 데모 문서 D — 초안', status: 'draft', sourcesChecked: 0, sourcesTotal: 1, testStatus: 'not-run' },
];

const fresh = (): DemoState => ({ items: SEED.map((s) => ({ ...s })), log: [] });

/** 저장값이 손상·구버전이면(알 수 없는 상태 등) 예시 상태로 되돌린다(검토 L-2) */
function load(): DemoState {
  const v = readJSON<DemoState | null>(KEYS.adminDemo, null);
  if (!v || !Array.isArray(v.items) || !Array.isArray(v.log)) return fresh();
  const itemOk = (i: unknown): i is ReviewItem =>
    !!i && typeof i === 'object' && typeof (i as ReviewItem).id === 'string' && typeof (i as ReviewItem).title === 'string' && Object.hasOwn(TRANSITIONS, (i as ReviewItem).status);
  const logOk = (l: unknown) => !!l && typeof l === 'object';
  return v.items.length > 0 && v.items.every(itemOk) && v.log.every(logOk) ? v : fresh();
}

const TEST_NAME: Record<string, string> = { 'not-run': '미실행', passed: '통과', failed: '실패', blocked: '차단' };

export default function AdminDemo() {
  const [st, setSt] = useState<DemoState>(fresh);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<Record<string, string>>({});
  // 수화 전 클릭·입력이 사라지지 않게 준비될 때까지 조작 컨트롤 비활성(src/lib/useHydrated.ts)
  const hydrated = useHydrated();

  useEffect(() => setSt(load()), []);

  const save = (next: DemoState) => {
    setSt(next);
    writeJSON(KEYS.adminDemo, next);
  };

  const apply = (item: ReviewItem, to: Status) => {
    const note = notes[item.id] ?? '';
    const why = blockers(item, to, note);
    if (why.length) {
      setMsg((m) => ({ ...m, [item.id]: why.join(' ') }));
      announce(`${item.id}: ${why.join(' ')}`);
      return;
    }
    const entry: AuditEntry = { at: new Date().toISOString(), item: item.id, from: item.status, to, note: note.trim() };
    save({ items: st.items.map((i) => (i.id === item.id ? { ...i, status: to } : i)), log: [entry, ...st.log].slice(0, 200) });
    setNotes((n) => ({ ...n, [item.id]: '' }));
    setMsg((m) => ({ ...m, [item.id]: '' }));
    announce(`${item.id}을(를) ${EDITORIAL_NAME[item.status]}에서 ${EDITORIAL_NAME[to]}(으)로 바꿨습니다. 감사 로그에 기록했습니다.`);
  };

  const reset = () => {
    save(fresh());
    setNotes({});
    setMsg({});
    announce('데모 데이터를 처음 상태로 되돌렸습니다.');
  };

  return (
    <div className="space-y-8">
      <section aria-labelledby="queue">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="queue" className="text-xl font-bold">
            검토 큐 <span className="text-sm text-muted font-normal">(검토 중 {st.items.filter((i) => i.status === 'in_review').length}건)</span>
          </h2>
          <button type="button" className="btn btn-sm" onClick={reset} disabled={!hydrated}>
            데모 초기화
          </button>
        </div>
        <ul className="mt-3 space-y-3">
          {st.items.map((item) => (
            <li key={item.id} className="card" data-item={item.id} data-status={item.status}>
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <p className="font-semibold">
                  {item.id} {item.title}
                </p>
                <p className="text-sm">
                  상태: <strong data-testid={`status-${item.id}`}>{EDITORIAL_NAME[item.status]}</strong> <span className="text-muted">({item.status})</span>
                </p>
              </div>
              <p className="text-sm text-muted mt-1">
                출처 확인 {item.sourcesChecked}/{item.sourcesTotal} · 실습 {TEST_NAME[item.testStatus]}
              </p>
              <div className="mt-3 flex flex-wrap items-end gap-2">
                {TRANSITIONS[item.status].some((t) => t.needsNote) && (
                  <div className="flex-1 min-w-48">
                    <label htmlFor={`note-${item.id}`} className="text-sm block">
                      사유(반려·보관 시 필수)
                    </label>
                    <input
                      id={`note-${item.id}`}
                      className="field w-full"
                      value={notes[item.id] ?? ''}
                      onChange={(e) => setNotes((n) => ({ ...n, [item.id]: e.target.value }))}
                      maxLength={200}
                      disabled={!hydrated}
                    />
                  </div>
                )}
                {TRANSITIONS[item.status].map((t) => (
                  <button key={t.to} type="button" className={`btn ${t.to === 'draft' || t.to === 'archived' ? 'btn-danger' : ''}`} onClick={() => apply(item, t.to)} disabled={!hydrated}>
                    {t.action}
                  </button>
                ))}
              </div>
              {msg[item.id] && (
                <p className="text-sm text-danger mt-2" role="alert">
                  {msg[item.id]}
                </p>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="audit">
        <h2 id="audit" className="text-xl font-bold">
          감사 로그 <span className="text-sm text-muted font-normal">(이 브라우저에만 기록)</span>
        </h2>
        {st.log.length === 0 ? (
          <p className="text-sm text-muted mt-2">아직 기록이 없습니다. 위에서 상태를 바꿔 보세요.</p>
        ) : (
          // 가로 스크롤 영역은 키보드로 스크롤할 수 있어야 한다(WCAG 2.1.1, axe scrollable-region-focusable)
          // eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex
          <div className="table-wrap mt-2" role="region" aria-label="감사 로그 표" tabIndex={0}>
            <table className="data-table" data-testid="audit-log">
              <thead>
                <tr>
                  <th scope="col">시각</th>
                  <th scope="col">문서</th>
                  <th scope="col">전환</th>
                  <th scope="col">사유</th>
                  <th scope="col">처리자</th>
                </tr>
              </thead>
              <tbody>
                {st.log.map((e, i) => (
                  <tr key={`${e.at}-${i}`}>
                    <td className="whitespace-nowrap">{Number.isNaN(Date.parse(e.at)) ? e.at : `${projectDateTime(e.at)} KST`}</td>
                    <td>{e.item}</td>
                    <td>
                      {EDITORIAL_NAME[e.from]} → {EDITORIAL_NAME[e.to]}
                    </td>
                    <td>{e.note || '-'}</td>
                    <td>데모 사용자(인증 없음)</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

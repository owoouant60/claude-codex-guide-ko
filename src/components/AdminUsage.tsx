// 관리자 사용량 화면(ADR-003 §8 단계 6): 오늘 사용량·상한·무료 한도 대비 비율, 80% 경보, 최근 7일, 표별 행 수(누를 때만).
// 관리자 화면(AdminPanel)이 관리자로 확인된 뒤에만 그린다. 값은 서버(/api/admin/usage)가 세션의 관리자 역할을 확인하고 준다.
import { useEffect, useState } from 'react';
import { api } from '@/lib/account';

interface Item {
  key: string;
  label: string;
  value: number | null;
  limit: number;
  ratio: number | null;
  warn: boolean;
}
interface Usage {
  day: string;
  items: Item[];
  history: { day: string; signup: number; data_writes: number; auth_writes: number }[];
  warnAt: number;
}

const num = (n: number | null) => (n === null ? '알 수 없음' : n.toLocaleString('ko-KR'));
const show = (key: string, n: number | null) => (key === 'd1_size' && n !== null ? `${(n / 1024 / 1024).toFixed(2)} MB` : num(n));
const pct = (r: number | null) => (r === null ? '-' : `${(r * 100).toFixed(r < 0.01 && r > 0 ? 2 : 0)}%`);

export default function AdminUsage() {
  const [u, setU] = useState<Usage | null>(null);
  const [failed, setFailed] = useState(false);
  const [tables, setTables] = useState<{ counts: Record<string, number>; rowsRead: number | null } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void api<Usage>('GET', '/api/admin/usage')
      .then((r) => (r.status === 200 && r.data ? setU(r.data) : setFailed(true)))
      .catch(() => setFailed(true));
  }, []);

  const countTables = async () => {
    setBusy(true);
    const r = await api<{ counts: Record<string, number>; rowsRead: number | null }>('GET', '/api/admin/usage/tables').catch(() => null);
    setBusy(false);
    if (r?.status === 200 && r.data) setTables(r.data);
    else setFailed(true);
  };

  const warn = u?.items.filter((i) => i.warn) ?? [];
  return (
    <section aria-labelledby="admin-usage" className="mt-8" data-testid="admin-usage">
      <h2 id="admin-usage" className="text-xl font-bold">
        사용량 <span className="text-sm text-muted font-normal">(UTC 날짜 {u?.day ?? '…'} · 한국 시간 오전 9시에 초기화)</span>
      </h2>
      {failed && (
        <p className="notice notice-warning mt-2 text-sm" role="alert">
          사용량을 불러오지 못했습니다.
        </p>
      )}
      {warn.length > 0 && (
        <p className="notice notice-danger mt-2 text-sm" role="alert" data-testid="usage-warn">
          {Math.round((u?.warnAt ?? 0.8) * 100)}% 넘은 항목: {warn.map((i) => i.label).join(' · ')} — 상한에 닿으면 그 기능이 오늘 멈춥니다(과금은 없음). docs/RUNBOOK.md §7
        </p>
      )}
      {u && (
        <>
          {/* 가로로 스크롤되는 표는 키보드로도 스크롤할 수 있게(WCAG 2.1.1) */}
          {/* eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex */}
          <div className="table-wrap mt-3" tabIndex={0} role="region" aria-label="사용량 표">
            <table className="data-table" data-testid="usage-table">
              <thead>
                <tr>
                  <th scope="col">항목</th>
                  <th scope="col">지금</th>
                  <th scope="col">상한</th>
                  <th scope="col">비율</th>
                </tr>
              </thead>
              <tbody>
                {u.items.map((i) => (
                  <tr key={i.key} data-usage={i.key} data-warn={i.warn ? 'true' : 'false'}>
                    <th scope="row">{i.label}</th>
                    <td>{show(i.key, i.value)}</td>
                    <td>{show(i.key, i.limit)}</td>
                    <td>
                      {i.warn && <span aria-hidden="true">⚠ </span>}
                      {i.warn ? <strong>{pct(i.ratio)}</strong> : pct(i.ratio)}
                      {i.warn && <span className="sr-only"> (경보)</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-muted mt-2">
            앱이 직접 센 값입니다. D1의 실제 읽기·쓰기 행(색인·정리 작업 포함)과 Workers 요청 수(무료 하루 100,000)는 Cloudflare 대시보드의 Workers·D1 지표에서 확인하세요.
          </p>
          {u.history.length > 0 && (
            // eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex
            <div className="table-wrap mt-3" tabIndex={0} role="region" aria-label="최근 7일 사용량 표">
              <table className="data-table" data-testid="usage-history">
                <caption className="text-sm text-left">최근 7일(UTC 날짜)</caption>
                <thead>
                  <tr>
                    <th scope="col">날짜</th>
                    <th scope="col">새 가입</th>
                    <th scope="col">동기화 쓰기</th>
                    <th scope="col">가입·로그인 쓰기</th>
                  </tr>
                </thead>
                <tbody>
                  {u.history.map((h) => (
                    <tr key={h.day}>
                      <th scope="row">{h.day}</th>
                      <td>{num(h.signup)}</td>
                      <td>{num(h.data_writes)}</td>
                      <td>{num(h.auth_writes)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="mt-3">
            <button type="button" className="btn btn-sm" onClick={() => void countTables()} disabled={busy}>
              표별 행 수 세기
            </button>
            <span className="text-xs text-muted ml-2">누를 때만 셉니다 — 행 수만큼 D1 읽기 한도(하루 500만 행)를 씁니다.</span>
            {tables && (
              <p className="text-sm mt-2" data-testid="usage-tables">
                {Object.entries(tables.counts)
                  .map(([k, n]) => `${k} ${num(n)}`)
                  .join(' · ')}
                {tables.rowsRead !== null && <span className="text-muted"> (이 조회로 읽은 행 {num(tables.rowsRead)})</span>}
              </p>
            )}
          </div>
        </>
      )}
    </section>
  );
}

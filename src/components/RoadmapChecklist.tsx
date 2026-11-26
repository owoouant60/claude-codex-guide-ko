// 로드맵 단계 완료 체크(J4). 진행 상황은 이 브라우저(localStorage)에 저장되고, 서버가 있는 배포에서 로그인하면 계정과 동기화된다(src/lib/account.ts).
import { useEffect, useState } from 'react';
import { announce } from '@/lib/announce';
import { KEYS, readRecord, STORAGE_EVENT, storageAvailable, writeJSON } from '@/lib/storage';
import { useHydrated } from '@/lib/useHydrated';

export interface ChecklistStep {
  id: string;
  title: string;
  body: string;
  done: string;
  related: { id: string; title: string; href: string | null }[];
}

export default function RoadmapChecklist({ steps, levelName }: { steps: ChecklistStep[]; levelName: string }) {
  const [state, setState] = useState<Record<string, boolean>>({});
  const [canSave, setCanSave] = useState(true);
  // 수화 전 체크는 상태에 반영되지 않으므로 준비될 때까지 비활성(src/lib/useHydrated.ts)
  const hydrated = useHydrated();

  useEffect(() => {
    const load = () => setState(readRecord(KEYS.roadmap));
    load();
    setCanSave(storageAvailable());
    window.addEventListener(STORAGE_EVENT, load);
    return () => window.removeEventListener(STORAGE_EVENT, load);
  }, []);

  const doneCount = steps.filter((s) => state[s.id]).length;

  const toggle = (id: string, title: string) => {
    const next = { ...readRecord(KEYS.roadmap), [id]: !state[id] };
    if (!next[id]) delete next[id];
    setState(next);
    const ok = writeJSON(KEYS.roadmap, next);
    const count = steps.filter((s) => next[s.id]).length;
    announce(`${title} ${next[id] ? '완료' : '완료 취소'}. ${levelName} ${count}/${steps.length}단계 완료.${ok ? '' : ' 저장소를 쓸 수 없어 새로고침하면 사라집니다.'}`);
  };

  const reset = () => {
    const next = { ...readRecord(KEYS.roadmap) };
    for (const s of steps) delete next[s.id];
    setState(next);
    writeJSON(KEYS.roadmap, next);
    announce(`${levelName} 진행 상황을 초기화했습니다.`);
  };

  const pct = steps.length ? Math.round((doneCount / steps.length) * 100) : 0;

  return (
    <div>
      <div className="card flex flex-wrap items-center gap-4">
        <div className="flex-1 min-w-48">
          <p className="font-semibold" data-testid="roadmap-progress">
            {levelName} 진행: {doneCount} / {steps.length}단계 ({pct}%)
          </p>
          <div className="mt-2 h-2 rounded-full bg-surface-2 overflow-hidden" role="progressbar" aria-label={`${levelName} 진행률`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct}>
            <div className="h-full bg-primary" style={{ width: `${pct}%` }} />
          </div>
          <p className="text-xs text-muted mt-2">
            {!canSave
              ? '이 브라우저에서는 저장소를 쓸 수 없어 새로고침하면 진행 상황이 사라집니다.'
              : import.meta.env.HAS_SERVER
                ? '진행 상황은 이 브라우저에 저장되고, 내 공간에서 패스키로 로그인하면 계정과 동기화됩니다.'
                : '진행 상황은 이 브라우저에만 저장됩니다(이 배포에는 로그인·동기화 서버가 없음).'}
          </p>
        </div>
        <button type="button" className="btn" onClick={reset} disabled={!hydrated || doneCount === 0}>
          진행 초기화
        </button>
      </div>

      <ol className="mt-6 space-y-4">
        {steps.map((s, i) => {
          const id = `step-${s.id}`;
          return (
            <li key={s.id} className="card" data-done={state[s.id] ? 'true' : 'false'}>
              <div className="flex items-start gap-3">
                <input id={id} type="checkbox" className="size-5 mt-1 shrink-0" checked={!!state[s.id]} onChange={() => toggle(s.id, s.title)} aria-describedby={`${id}-done`} disabled={!hydrated} />
                <div className="min-w-0">
                  <label htmlFor={id} className="font-semibold text-lg">
                    {i + 1}. {s.title}
                  </label>
                  <p className="mt-1">{s.body}</p>
                  <p id={`${id}-done`} className="mt-2 text-sm">
                    <span className="text-muted">완료 기준:</span> {s.done}
                  </p>
                  {s.related.length > 0 && (
                    <div className="mt-2 text-sm">
                      <span className="text-muted">관련 주제: </span>
                      <ul className="inline">
                        {s.related.map((r, j) => (
                          <li key={r.id} className="inline">
                            {j > 0 && ', '}
                            {r.href ? (
                              <a href={r.href}>
                                {r.id} {r.title}
                              </a>
                            ) : (
                              <span>
                                {r.id} {r.title} <span className="text-muted">(준비 중)</span>
                              </span>
                            )}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

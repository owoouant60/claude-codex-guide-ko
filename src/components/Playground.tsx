// 브라우저 코드 실습(J9): 샘플 불러오기 → 수정 → 실행 → 오류 보기 → 초기화.
// 실행은 sandbox="allow-scripts" iframe(srcdoc)에서만 한다. 메시지는 해당 iframe·실행 번호에서 온 것만 받는다.
import { useCallback, useEffect, useRef, useState } from 'react';
import { SAMPLES, type Sample } from '@/data/playgroundSamples';
import { announce, copyText } from '@/lib/announce';
import { typedBeforeHydration } from '@/lib/preHydration';
import { buildSrcdoc, SANDBOX_CSP } from '@/lib/sandboxDoc';

interface LogLine {
  n: number;
  level: string;
  text: string;
}
type RunState = 'idle' | 'running' | 'done' | 'timeout' | 'navigated';

const WATCHDOG_MS = 4000;
const MAX_LINES = 200;

export default function Playground() {
  const [sampleId, setSampleId] = useState(SAMPLES[0].id);
  const [code, setCode] = useState<Pick<Sample, 'html' | 'css' | 'js'>>(SAMPLES[0]);
  const [srcdoc, setSrcdoc] = useState('');
  const [frameKey, setFrameKey] = useState(0);
  const [logs, setLogs] = useState<LogLine[]>([]);
  const [state, setState] = useState<RunState>('idle');
  const [guardInfo, setGuardInfo] = useState({ guarded: 0, unguarded: 0 });
  const frameRef = useRef<HTMLIFrameElement>(null);
  const runId = useRef('');
  const lineNo = useRef(0);
  const watchdog = useRef<number | undefined>(undefined);
  const loads = useRef(0);

  // 실습 영역이 다른 문서로 이동함(링크 클릭·location 변경·meta refresh 등, 검토 M-1).
  // CSP로는 이동 요청을 막지 못하므로, 알게 된 즉시 미리보기를 지우고 그 사실을 콘솔·상태에 남긴다.
  const leave = useCallback(() => {
    if (!runId.current) return;
    window.clearTimeout(watchdog.current);
    runId.current = '';
    setSrcdoc('');
    setFrameKey((k) => k + 1);
    setState('navigated');
    lineNo.current += 1;
    const n = lineNo.current;
    setLogs((l) => [...l, { n, level: 'warn', text: '실습 영역이 다른 주소로 이동해 미리보기를 초기화했습니다. 이동 요청은 이미 전송되었을 수 있습니다(CSP로 막지 못함).' }]);
    announce('실습 영역이 다른 주소로 이동해 미리보기를 초기화했습니다.');
  }, []);

  const run = useCallback(
    (src: Pick<Sample, 'html' | 'css' | 'js'> = code) => {
      window.clearTimeout(watchdog.current);
      runId.current = `run-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const b = buildSrcdoc({ ...src, runId: runId.current });
      setGuardInfo({ guarded: b.guarded, unguarded: b.unguarded });
      setLogs([]);
      lineNo.current = 0;
      loads.current = 0;
      setState('running');
      setFrameKey((k) => k + 1); // 매번 새 iframe(이전 실행의 타이머·상태를 남기지 않음)
      setSrcdoc(b.srcdoc);
      // 'done' 신호가 오면 clearTimeout 되므로, 이 타이머가 실행됐다는 것 자체가 응답 없음이다
      watchdog.current = window.setTimeout(() => {
        runId.current = '';
        setSrcdoc('');
        setFrameKey((k) => k + 1);
        setState('timeout');
        announce('실행이 제한 시간 안에 끝나지 않아 미리보기를 초기화했습니다.');
      }, WATCHDOG_MS);
    },
    [code],
  );

  useEffect(() => {
    const onMsg = (e: MessageEvent) => {
      const d = e.data as { cxg?: unknown; type?: unknown; level?: unknown; text?: unknown };
      if (!frameRef.current || !d || typeof d !== 'object' || d.cxg !== runId.current || !runId.current) return;
      // 떠나는(pagehide) 문서의 메시지는 브라우저가 source를 iframe 창으로 주지 않는다.
      // 'leave'는 실행 번호(예측 불가)만 맞으면 받는다 — 위조돼도 결과는 미리보기 초기화뿐이다.
      if (d.type === 'leave') {
        leave();
        return;
      }
      // 나머지(콘솔·완료)는 지금 iframe에서 온 것만 받는다
      if (e.source !== frameRef.current.contentWindow) return;
      if (d.type === 'done') {
        window.clearTimeout(watchdog.current);
        setState('done');
        return;
      }
      if (d.type !== 'console' && d.type !== 'error') return;
      const level = d.type === 'error' ? 'error' : typeof d.level === 'string' ? d.level : 'log';
      const text = typeof d.text === 'string' ? d.text : '';
      lineNo.current += 1;
      const n = lineNo.current;
      setLogs((l) => (l.length >= MAX_LINES ? l : [...l, { n, level, text }]));
    };
    window.addEventListener('message', onMsg);
    return () => window.removeEventListener('message', onMsg);
  }, [leave]);

  // 첫 화면에서 샘플을 한 번 실행해 미리보기를 보여 준다. 수화 전에 편집기를 고쳤다면 그 코드를 쓴다(검토 M-2)
  useEffect(() => {
    // 수화 전에 샘플을 바꿨다면 그 샘플을, 아니면 편집기에 친 코드를(없으면 첫 샘플을) 실행한다
    const picked = SAMPLES.find((s) => s.id === typedBeforeHydration('pg-sample', SAMPLES[0].id));
    const first = { html: (picked ?? SAMPLES[0]).html, css: (picked ?? SAMPLES[0]).css, js: (picked ?? SAMPLES[0]).js };
    if (picked) setSampleId(picked.id);
    else for (const k of ['html', 'css', 'js'] as const) first[k] = typedBeforeHydration(`pg-${k}`, first[k]) ?? first[k];
    setCode(first);
    run(first);
    return () => window.clearTimeout(watchdog.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadSample = (id: string) => {
    const s = SAMPLES.find((x) => x.id === id) ?? SAMPLES[0];
    setSampleId(s.id);
    setCode({ html: s.html, css: s.css, js: s.js });
    run(s);
    announce(`샘플 '${s.name}'을(를) 불러와 실행했습니다.`);
  };

  const reset = () => loadSample(sampleId);

  const onKey = (e: React.KeyboardEvent) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      run();
    }
  };

  const copyAll = async () => {
    const ok = await copyText(`<!-- HTML -->\n${code.html}\n\n/* CSS */\n${code.css}\n\n// JavaScript\n${code.js}\n`);
    announce(ok ? '실습 코드를 복사했습니다.' : '복사하지 못했습니다.');
  };

  const errorCount = logs.filter((l) => l.level === 'error').length;
  const statusText =
    state === 'running'
      ? '실행 중…'
      : state === 'done'
        ? `실행 완료 · 콘솔 ${logs.length}줄${errorCount ? ` · 오류 ${errorCount}건` : ''}`
        : state === 'timeout'
          ? `응답 없음: ${WATCHDOG_MS / 1000}초 안에 끝나지 않아 미리보기를 초기화했습니다.`
          : state === 'navigated'
            ? '페이지 이동 감지: 실습 영역이 다른 주소로 이동해 미리보기를 초기화했습니다.'
            : '대기 중';

  const editors: { key: keyof typeof code; label: string; rows: number }[] = [
    { key: 'html', label: 'HTML', rows: 8 },
    { key: 'css', label: 'CSS', rows: 6 },
    { key: 'js', label: 'JavaScript', rows: 10 },
  ];

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <div className="min-w-0">
        <div className="flex flex-wrap items-end gap-2">
          <div className="flex-1 min-w-48">
            <label htmlFor="pg-sample" className="text-sm font-semibold block">
              샘플
            </label>
            <select id="pg-sample" className="field w-full" value={sampleId} onChange={(e) => loadSample(e.target.value)}>
              {SAMPLES.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>
          <button type="button" className="btn btn-primary" onClick={() => run()} aria-keyshortcuts="Control+Enter">
            ▶ 실행 <kbd className="text-xs">Ctrl+Enter</kbd>
          </button>
          <button type="button" className="btn" onClick={reset}>
            샘플로 초기화
          </button>
          <button type="button" className="btn" onClick={copyAll}>
            코드 복사
          </button>
        </div>
        {editors.map((ed) => (
          <div key={ed.key} className="mt-4">
            <label htmlFor={`pg-${ed.key}`} className="text-sm font-semibold block">
              {ed.label}
            </label>
            <textarea
              id={`pg-${ed.key}`}
              className="field w-full font-mono text-sm mt-1"
              rows={ed.rows}
              spellCheck={false}
              autoCapitalize="off"
              autoCorrect="off"
              value={code[ed.key]}
              onChange={(e) => setCode((c) => ({ ...c, [ed.key]: e.target.value }))}
              onKeyDown={onKey}
            />
          </div>
        ))}
      </div>

      <div className="min-w-0">
        <h2 className="text-sm font-semibold">미리보기</h2>
        <p className="text-sm mt-1" role="status" data-testid="pg-status" data-state={state}>
          {statusText}
        </p>
        <div className="mt-2 rounded-md border border-line bg-white overflow-hidden">
          {srcdoc ? (
            <iframe
              key={frameKey}
              ref={frameRef}
              title="실습 미리보기 (격리된 영역)"
              sandbox="allow-scripts"
              referrerPolicy="no-referrer"
              srcDoc={srcdoc}
              // srcdoc 문서는 한 번만 load된다. 두 번째 load는 다른 문서로 이동했다는 뜻(pagehide 신호의 보조)
              onLoad={() => {
                loads.current += 1;
                if (loads.current > 1) leave();
              }}
              className="w-full h-72 block"
            />
          ) : (
            <div className="h-72 grid place-items-center text-sm text-zinc-700 p-4 text-center">미리보기가 초기화되었습니다. 코드를 고친 뒤 다시 실행하세요.</div>
          )}
        </div>
        <div className="flex items-center justify-between mt-4">
          <h2 className="text-sm font-semibold" id="pg-console-title">
            콘솔
          </h2>
          <button type="button" className="btn btn-sm" onClick={() => setLogs([])} disabled={!logs.length}>
            콘솔 지우기
          </button>
        </div>
        {/* 스크롤되는 콘솔은 키보드로 스크롤할 수 있어야 한다(WCAG 2.1.1) */}
        {/* eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex */}
        <div role="log" aria-labelledby="pg-console-title" aria-live="polite" className="mt-1 h-48 overflow-auto rounded-md border border-line bg-surface p-2 font-mono text-sm" data-testid="pg-console" tabIndex={0}>
        <ol>
          {logs.length === 0 ? (
            <li className="text-muted">출력 없음</li>
          ) : (
            logs.map((l) => (
              <li key={l.n} data-level={l.level} className={`whitespace-pre-wrap break-anywhere py-0.5 ${l.level === 'error' ? 'text-danger' : l.level === 'warn' ? 'text-warning' : ''}`}>
                <span className="text-muted">{l.level === 'error' ? '✕ 오류' : l.level === 'warn' ? '⚠ 경고' : '›'}</span> {l.text}
              </li>
            ))
          )}
          {logs.length >= MAX_LINES && <li className="text-warning">출력이 {MAX_LINES}줄을 넘어 이후 내용은 생략했습니다.</li>}
        </ol>
        </div>
        <p className="text-xs text-muted mt-2">
          반복문 보호: {guardInfo.guarded}개 적용
          {guardInfo.unguarded > 0 ? ` · 중괄호 없는 반복문 ${guardInfo.unguarded}개는 보호하지 못했습니다` : ''}
        </p>
        <details className="mt-3 text-sm">
          <summary className="cursor-pointer">격리 방식과 한계</summary>
          <ul className="mt-2 list-disc pl-5 space-y-1 text-muted">
            <li>
              코드는 <code>sandbox=&quot;allow-scripts&quot;</code> iframe에서만 실행됩니다. 이 사이트의 페이지·쿠키·저장소에 접근할 수 없습니다.
            </li>
            <li>
              콘텐츠 보안 정책(CSP)으로 fetch·XHR·WebSocket·외부 스크립트·이미지 요청을 막습니다: <code className="break-anywhere">{SANDBOX_CSP}</code>
            </li>
            <li>
              <strong className="text-fg">막지 못하는 것:</strong> 실습 영역 자체의 페이지 이동(링크·<code>location</code> 변경)과 WebRTC 연결은 CSP로 막을 수 없습니다. 이동을 감지하면 미리보기를 초기화하지만 이동 요청은 이미 나갔을 수 있고, WebRTC 생성자는 지워 두지만 우회될 수 있습니다. 붙여 넣은 코드가 외부로 데이터를 보낼 수 없다고 가정하지 마세요.
            </li>
            <li>반복문이 1초 넘게 멈추지 않으면 중단합니다. 중괄호 없는 반복문·재귀·eval·정규식 리터럴 뒤의 코드·인라인 이벤트 속성(onclick 등)·문자열로 넘긴 setTimeout 안의 반복문은 보호하지 못할 수 있고, 이 경우 4초 감시로 미리보기를 초기화합니다(브라우저에 따라 탭이 잠시 멈출 수 있음).</li>
            <li>입력한 코드는 서버로 전송되지 않고 저장되지도 않습니다. 이 격리가 모든 공격을 막는다고 보장하지는 않습니다.</li>
          </ul>
        </details>
      </div>
    </div>
  );
}

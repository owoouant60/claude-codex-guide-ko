// 프롬프트 생성기(J7): 입력 → 템플릿 기반 생성 → 편집 → 복사/로컬 저장. LLM을 호출하지 않는다.
import { useEffect, useRef, useState } from 'react';
import { announce, copyText } from '@/lib/announce';
import { buildPrompt, EMPTY_INPUT, validate, warnings, type BuilderInput, type FieldError } from '@/lib/promptBuilder';
import { typedBeforeHydration } from '@/lib/preHydration';
import { KEYS, newId, readPrompts, writeJSON } from '@/lib/storage';

const FIELDS: { key: Exclude<keyof BuilderInput, 'tool' | 'planFirst'>; label: string; hint: string; required?: boolean; rows: number }[] = [
  { key: 'goal', label: '목표', hint: '무엇을 만들거나 바꾸려는지. 예: 폴더의 사진 파일을 촬영일 기준으로 이름을 바꾸는 스크립트', required: true, rows: 3 },
  { key: 'background', label: '배경', hint: '왜 필요한지, 현재 상태, 참고할 파일', rows: 3 },
  { key: 'environment', label: '작업 환경', hint: '한 줄에 하나씩. 예: Windows 11 / PowerShell 5.1 / Python 3.14', rows: 3 },
  { key: 'constraints', label: '제약', hint: '한 줄에 하나씩. 예: 원본 파일은 수정하지 않는다', rows: 3 },
  { key: 'verification', label: '완료 기준·검증 방법', hint: '한 줄에 하나씩. 예: 테스트 폴더에서 드라이런 결과를 확인한다', rows: 3 },
  { key: 'output', label: '출력 형식', hint: '비워 두면 기본 형식(변경 요약·파일 목록·검증 결과·남은 위험)을 씁니다', rows: 2 },
];

export default function PromptBuilder() {
  const [input, setInput] = useState<BuilderInput>(EMPTY_INPUT);
  const [errors, setErrors] = useState<FieldError[]>([]);
  const [text, setText] = useState('');
  const [warn, setWarn] = useState<string[]>([]);
  const [title, setTitle] = useState('');
  const [savedMsg, setSavedMsg] = useState('');
  const summaryRef = useRef<HTMLDivElement>(null);
  const outRef = useRef<HTMLTextAreaElement>(null);

  // 수화 전에는 '프롬프트 만들기'가 브라우저 기본 제출(새로고침)로 입력을 날리므로, 준비될 때까지 비활성(검토 M-2와 같은 원인)
  const [ready, setReady] = useState(false);
  const set = <K extends keyof BuilderInput>(k: K, v: BuilderInput[K]) => setInput((s) => ({ ...s, [k]: v }));

  // 수화 전에 입력한 글자를 상태로 옮긴다(검토 M-2)
  useEffect(() => {
    const typed: Partial<BuilderInput> = {};
    for (const f of FIELDS) {
      const v = typedBeforeHydration(`pb-${f.key}`, EMPTY_INPUT[f.key]);
      if (v !== null) typed[f.key] = v;
    }
    if (Object.keys(typed).length) setInput((s) => ({ ...s, ...typed }));
    setReady(true);
  }, []);
  const errOf = (k: string) => errors.find((e) => e.field === k);

  const generate = (e: { preventDefault: () => void }) => {
    e.preventDefault();
    const errs = validate(input);
    setErrors(errs);
    setSavedMsg('');
    if (errs.length) {
      window.setTimeout(() => summaryRef.current?.focus(), 0);
      return;
    }
    const out = buildPrompt(input);
    setText(out);
    setWarn(warnings(input));
    setTitle(input.goal.trim().slice(0, 40));
    announce('템플릿으로 프롬프트를 만들었습니다. 아래에서 고쳐 쓴 뒤 복사하거나 저장하세요.');
    window.setTimeout(() => outRef.current?.focus(), 0);
  };

  const copy = async () => {
    const ok = await copyText(text);
    announce(ok ? '프롬프트를 복사했습니다.' : '복사하지 못했습니다. 내용을 직접 선택해 복사하세요.');
  };

  const save = () => {
    const list = readPrompts();
    const item = { id: newId('my'), title: title.trim() || '제목 없는 프롬프트', tool: input.tool, text, createdAt: new Date().toISOString() };
    const ok = writeJSON(KEYS.prompts, [item, ...list].slice(0, 100));
    const msg = ok ? `'${item.title}'을(를) 이 브라우저에 저장했습니다. 내 공간에서 볼 수 있습니다.` : '저장하지 못했습니다. 브라우저 저장소를 쓸 수 없는 상태입니다.';
    setSavedMsg(msg);
    announce(msg);
  };

  return (
    <div className="grid gap-8 lg:grid-cols-2">
      <form onSubmit={generate} noValidate aria-labelledby="builder-form-title">
        <h2 id="builder-form-title" className="text-xl font-bold">
          1. 상황 입력
        </h2>
        {errors.length > 0 && (
          <div ref={summaryRef} tabIndex={-1} role="alert" className="notice notice-danger mt-4 text-sm" aria-labelledby="err-title">
            <p id="err-title" className="font-semibold">
              입력을 확인해 주세요 ({errors.length}건)
            </p>
            <ul className="mt-1 list-disc pl-5">
              {errors.map((er) => (
                <li key={er.field}>
                  <a href={`#pb-${er.field}`}>{er.message}</a>
                </li>
              ))}
            </ul>
          </div>
        )}
        <fieldset className="mt-4">
          <legend className="font-semibold text-sm">도구</legend>
          <div className="flex flex-wrap gap-4 mt-1">
            {(
              [
                ['claude-code', 'Claude Code'],
                ['codex', 'Codex'],
              ] as const
            ).map(([v, label]) => (
              <label key={v} className="inline-flex items-center gap-2 min-h-8">
                <input type="radio" name="pb-tool" className="size-4" checked={input.tool === v} onChange={() => set('tool', v)} />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
        {FIELDS.map((f) => {
          const err = errOf(f.key);
          return (
            <div key={f.key} className="mt-4">
              <label htmlFor={`pb-${f.key}`} className="font-semibold text-sm block">
                {f.label} {f.required && <span className="text-danger">(필수)</span>}
              </label>
              <p id={`pb-${f.key}-hint`} className="text-xs text-muted">
                {f.hint}
              </p>
              <textarea
                id={`pb-${f.key}`}
                className="field w-full mt-1"
                rows={f.rows}
                value={input[f.key]}
                onChange={(e) => set(f.key, e.target.value)}
                aria-invalid={err ? true : undefined}
                aria-required={f.required || undefined}
                aria-describedby={`pb-${f.key}-hint${err ? ` pb-${f.key}-err` : ''}`}
              />
              {err && (
                <p id={`pb-${f.key}-err`} className="text-sm text-danger mt-1">
                  {err.message}
                </p>
              )}
            </div>
          );
        })}
        <label className="mt-4 flex items-center gap-2 text-sm">
          <input type="checkbox" className="size-4" checked={input.planFirst} onChange={(e) => set('planFirst', e.target.checked)} />
          구현 전에 계획을 먼저 받기
        </label>
        <div className="mt-5 flex gap-2">
          <button type="submit" className="btn btn-primary" disabled={!ready}>
            프롬프트 만들기
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => {
              setInput(EMPTY_INPUT);
              setErrors([]);
            }}
          >
            입력 지우기
          </button>
        </div>
      </form>

      <section aria-labelledby="builder-out-title">
        <h2 id="builder-out-title" className="text-xl font-bold">
          2. 결과 확인·편집
        </h2>
        <p className="mt-2 text-sm">
          <span className="demo-badge">템플릿 기반 생성</span> <span className="text-muted">입력을 정해진 틀에 채웠을 뿐, AI가 생성한 문장이 아닙니다.</span>
        </p>
        {text ? (
          <>
            {warn.length > 0 && (
              <ul className="notice notice-warning mt-3 text-sm list-disc pl-8">
                {warn.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            )}
            <label htmlFor="pb-out" className="sr-only">
              생성된 프롬프트(편집 가능)
            </label>
            <textarea ref={outRef} id="pb-out" className="field w-full mt-3 font-mono text-sm" rows={22} value={text} onChange={(e) => setText(e.target.value)} />
            <div className="mt-3 flex flex-wrap items-end gap-2">
              <button type="button" className="btn btn-primary" onClick={copy}>
                프롬프트 복사
              </button>
              <div className="flex-1 min-w-48">
                <label htmlFor="pb-title" className="text-sm block">
                  저장 이름
                </label>
                <input id="pb-title" className="field w-full" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={80} />
              </div>
              <button type="button" className="btn" onClick={save}>
                이 브라우저에 저장
              </button>
            </div>
            {savedMsg && (
              <p className="mt-2 text-sm" role="status">
                {savedMsg} <a href="/me/">내 공간 열기</a>
              </p>
            )}
          </>
        ) : (
          <div className="card mt-3 text-sm text-muted">왼쪽에 목표를 적고 &lsquo;프롬프트 만들기&rsquo;를 누르면 결과가 여기에 나타납니다.</div>
        )}
      </section>
    </div>
  );
}

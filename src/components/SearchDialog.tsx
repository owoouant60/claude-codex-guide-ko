// 전역 검색 대화상자 (Ctrl+K). 공개(published) 문서만 들어 있는 Pagefind 인덱스를 검색한다.
// 키보드: Ctrl+K 열기, ↑/↓ 결과 이동, Enter 열기, Esc 닫기. 결과 수는 aria-live로 알린다.
import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { EMPTY_INDEX_MESSAGE, failureOf, searchGuides, unavailableMessage, type SearchHit } from '@/lib/pagefind';
import Excerpt from './Excerpt';

type State = 'idle' | 'loading' | 'done' | 'empty' | 'error';

export default function SearchDialog() {
  const ref = useRef<HTMLDialogElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [q, setQ] = useState('');
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [state, setState] = useState<State>('idle');
  const [active, setActive] = useState(0);
  const listId = useId();
  const seq = useRef(0);

  const open = useCallback(() => {
    const d = ref.current;
    if (!d || d.open) return;
    d.showModal();
    window.setTimeout(() => inputRef.current?.focus(), 0);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        open();
      }
    };
    const onClick = (e: MouseEvent) => {
      const t = (e.target as HTMLElement | null)?.closest('[data-open-search]');
      if (t && !(e.ctrlKey || e.metaKey || e.shiftKey)) {
        e.preventDefault();
        open();
      }
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('click', onClick);
    document.querySelectorAll('[data-open-search]').forEach((el) => el.setAttribute('aria-haspopup', 'dialog'));
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('click', onClick);
    };
  }, [open]);

  useEffect(() => {
    const term = q.trim();
    if (!term) {
      setHits([]);
      setState('idle');
      return;
    }
    const my = ++seq.current;
    setState('loading');
    const t = window.setTimeout(async () => {
      try {
        const r = await searchGuides(term, 8);
        if (my !== seq.current) return;
        setHits(r);
        setActive(0);
        setState('done');
      } catch (e) {
        if (my !== seq.current) return;
        setHits([]);
        setState(failureOf(e) === 'empty' ? 'empty' : 'error');
      }
    }, 150);
    return () => window.clearTimeout(t);
  }, [q]);

  const go = (url: string) => {
    window.location.href = url;
  };

  const onInputKey = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      // 검색 입력창의 Esc는 브라우저가 글자 지우기로 먼저 써 버리므로 직접 닫는다
      e.preventDefault();
      ref.current?.close();
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActive((a) => Math.min(a + 1, Math.max(hits.length - 1, 0)));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (hits[active]) go(hits[active].url);
      else if (q.trim()) go(`/guides/?q=${encodeURIComponent(q.trim())}`);
    }
  };

  const status =
    state === 'loading'
      ? '검색 중…'
      : state === 'empty'
        ? EMPTY_INDEX_MESSAGE
        : state === 'error'
        ? unavailableMessage()
        : state === 'done'
          ? hits.length
            ? `공개 문서 ${hits.length}개를 찾았습니다.`
            : `'${q.trim()}'와(과) 일치하는 공개 문서가 없습니다. 다른 낱말이나 영문 용어로 찾아보세요.`
          : '제목·본문·관련 용어에서 찾습니다. 공개된 문서만 검색됩니다.';

  return (
    <dialog ref={ref} className="search-dialog" aria-labelledby={`${listId}-title`} onClose={() => setQ('')}>
      <div className="flex flex-col h-full max-h-[inherit]">
        <div className="flex items-center gap-2 border-b border-line p-3">
          <h2 id={`${listId}-title`} className="sr-only">
            사이트 검색
          </h2>
          <label htmlFor={`${listId}-input`} className="sr-only">
            검색어
          </label>
          <input
            ref={inputRef}
            id={`${listId}-input`}
            type="search"
            className="field flex-1"
            placeholder="무엇을 만들고 싶나요? 예: 파일 이름 일괄 변경"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={onInputKey}
            role="combobox"
            aria-expanded={hits.length > 0}
            aria-controls={`${listId}-list`}
            aria-activedescendant={hits[active] ? `${listId}-opt-${active}` : undefined}
            aria-autocomplete="list"
            autoComplete="off"
          />
          <button type="button" className="btn" onClick={() => ref.current?.close()}>
            닫기 <kbd className="text-xs text-muted">Esc</kbd>
          </button>
        </div>
        <p className="px-4 pt-3 text-sm text-muted" aria-live="polite">
          {status}
        </p>
        <ul id={`${listId}-list`} role="listbox" aria-label="검색 결과" className="overflow-y-auto p-2 flex-1">
          {hits.map((h, i) => (
            // 키보드 선택은 검색 입력창(combobox)의 ↑/↓/Enter로 처리한다(aria-activedescendant). 클릭은 마우스 보조용.
            // eslint-disable-next-line jsx-a11y-x/click-events-have-key-events
            <li
              key={h.url}
              id={`${listId}-opt-${i}`}
              role="option"
              aria-selected={i === active}
              className={`rounded-md p-3 cursor-pointer ${i === active ? 'bg-surface-2 outline-2 outline-primary' : ''}`}
              onMouseEnter={() => setActive(i)}
              onClick={() => go(h.url)}
            >
              <span className="block font-semibold text-primary">
                {h.title} <span className="text-xs text-muted font-normal">{h.id}</span>
              </span>
              <span className="block text-sm text-muted mt-1">
                <Excerpt html={h.excerpt} />
              </span>
            </li>
          ))}
        </ul>
        {q.trim() && (
          <div className="border-t border-line p-3 text-sm">
            <a href={`/guides/?q=${encodeURIComponent(q.trim())}`}>필터와 함께 전체 결과 보기 →</a>
          </div>
        )}
      </div>
    </dialog>
  );
}

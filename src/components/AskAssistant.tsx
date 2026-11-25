// 질문 도우미(J8): 검색 기반. 공개 문서에서 관련 문단을 찾아 근거 링크와 함께 보여 준다.
// LLM을 호출하지 않으며, 찾지 못하면 모른다고 답한다.
import { useEffect, useState } from 'react';
import { announce } from '@/lib/announce';
import { typedBeforeHydration } from '@/lib/preHydration';
import type { GuideSummary } from '@/lib/guideFilter';
import { toQuery } from '@/lib/askQuery';
import { EMPTY_INDEX_MESSAGE, failureOf, searchGuides, unavailableMessage, type SearchHit } from '@/lib/pagefind';
import { levelName, testMeta } from '@/lib/taxonomy';
import Excerpt from './Excerpt';

type Answer =
  | { kind: 'idle' }
  | { kind: 'loading'; q: string }
  | { kind: 'found'; q: string; hits: (SearchHit & { meta?: GuideSummary })[] }
  | { kind: 'none'; q: string }
  | { kind: 'empty'; q: string }
  | { kind: 'error'; q: string };

const SUGGEST = ['드라이런', 'CSV 품질', 'CLAUDE.md', 'AGENTS.md', 'Git 충돌', '테스트'];

export default function AskAssistant({ guides }: { guides: GuideSummary[] }) {
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState<Answer>({ kind: 'idle' });
  const byUrl = new Map(guides.map((g) => [g.href, g]));

  // 수화 전에 입력한 질문을 상태로 옮기고(검토 M-2), 수화 전에 제출되어 ?q= 로 다시 열린 경우 바로 답한다
  useEffect(() => {
    const typed = typedBeforeHydration('ask-q', '');
    const fromUrl = new URLSearchParams(window.location.search).get('q')?.trim();
    if (typed) setQuestion(typed);
    else if (fromUrl) {
      setQuestion(fromUrl);
      void ask(fromUrl);
    }
    // 최초 1회만(ask는 매 렌더 새로 만들어지지만 상태 setter만 쓴다)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const ask = async (q: string) => {
    const term = toQuery(q);
    if (!term) return;
    // 공개 문서가 0개면 색인을 부르지 않고 바로 안내(품질 검토 M-1)
    if (guides.length === 0) {
      setAnswer({ kind: 'empty', q });
      return;
    }
    setAnswer({ kind: 'loading', q });
    try {
      let found = await searchGuides(term, 3);
      if (!found.length) {
        // 긴 질문은 모든 낱말을 포함한 문서가 없을 수 있다 → 낱말별로 찾아 많이 겹치는 문서를 고른다
        const words = [...new Set(term.split(' ').filter((w) => w.length >= 2))].slice(0, 6);
        const tally = new Map<string, { hit: SearchHit; n: number; score: number }>();
        for (const w of words) {
          for (const h of await searchGuides(w, 5)) {
            const t = tally.get(h.url) ?? { hit: h, n: 0, score: 0 };
            t.n += 1;
            t.score += h.score;
            tally.set(h.url, t);
          }
        }
        const need = words.length >= 3 ? 2 : 1; // 낱말 하나만 겹치는 약한 결과는 버린다
        found = [...tally.values()]
          .filter((t) => t.n >= need)
          .sort((a, b) => b.n - a.n || b.score - a.score)
          .slice(0, 3)
          .map((t) => t.hit);
      }
      const hits = found.map((h) => ({ ...h, meta: byUrl.get(h.url) }));
      setAnswer(hits.length ? { kind: 'found', q, hits } : { kind: 'none', q });
    } catch (e) {
      setAnswer({ kind: failureOf(e) === 'empty' ? 'empty' : 'error', q });
    }
  };

  return (
    <div>
      <form
        className="flex flex-col gap-2 sm:flex-row"
        method="get"
        onSubmit={(e) => {
          e.preventDefault();
          // 상태가 아니라 입력창의 실제 값으로 답한다(수화 전 입력 포함)
          const q = String(new FormData(e.currentTarget).get('q') ?? question).trim();
          if (!q) {
            announce('질문을 입력하세요.');
            e.currentTarget.querySelector('input')?.focus();
            return;
          }
          setQuestion(q);
          void ask(q);
        }}
      >
        <label htmlFor="ask-q" className="sr-only">
          질문
        </label>
        <input
          id="ask-q"
          name="q"
          className="field flex-1"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="예: 파일 이름을 한꺼번에 바꾸기 전에 무엇을 확인해야 하나요?"
          maxLength={300}
        />
        <button type="submit" className="btn btn-primary" disabled={answer.kind === 'loading'}>
          질문하기
        </button>
      </form>
      <p className="mt-2 flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted">예시:</span>
        {SUGGEST.map((s) => (
          <button
            key={s}
            type="button"
            className="chip"
            onClick={() => {
              setQuestion(s);
              void ask(s);
            }}
          >
            {s}
          </button>
        ))}
      </p>

      <section aria-live="polite" aria-busy={answer.kind === 'loading'} className="mt-6" data-testid="ask-answer">
        {answer.kind === 'loading' && <p className="text-muted">공개 문서를 찾는 중…</p>}
        {answer.kind === 'empty' && (
          <div className="card" data-testid="ask-empty">
            <p className="font-semibold">아직 답할 근거 문서가 없습니다.</p>
            <p className="text-sm mt-1">{EMPTY_INDEX_MESSAGE} 이 도우미는 공개 문서에서만 답을 찾습니다.</p>
          </div>
        )}
        {answer.kind === 'error' && (
          <div className="notice notice-warning">
            <p className="font-semibold">{unavailableMessage()}</p>
            <p className="text-sm mt-1">그래서 이 질문에는 지금 답할 수 없습니다.</p>
          </div>
        )}
        {answer.kind === 'none' && (
          <div className="card">
            <p className="font-semibold">모르겠습니다 — 공개된 문서에서 근거를 찾지 못했습니다.</p>
            <p className="text-sm text-muted mt-1">
              ‘{answer.q}’에 대해 확인된 문서가 아직 없습니다. 근거 없이 답을 지어내지 않습니다. 다른 낱말(영문 용어 포함)로 다시 물어보거나{' '}
              <a href="/explore/">준비 중인 주제</a>를 확인하세요.
            </p>
          </div>
        )}
        {answer.kind === 'found' && (
          <div className="card">
            <p className="text-xs">
              <span className="demo-badge">검색 기반 답변 — LLM 아님</span>
            </p>
            <p className="mt-3">
              ‘{answer.q}’와(과) 관련된 공개 문서 <strong>{answer.hits.length}개</strong>를 찾았습니다. 아래 발췌는 문서에서 그대로 가져온 부분이며, 답의 근거는 각 문서에서 확인하세요.
            </p>
            <ol className="mt-4 space-y-4">
              {answer.hits.map((h, i) => (
                <li key={h.url} className="border-l-4 border-line pl-3">
                  <p className="font-semibold">
                    [{i + 1}] <a href={h.url}>{h.title}</a> <span className="text-xs text-muted font-normal">{h.id}</span>
                  </p>
                  <blockquote className="text-sm mt-1">
                    <Excerpt html={h.excerpt} />
                  </blockquote>
                  {h.meta && (
                    <p className="text-xs text-muted mt-1">
                      {levelName(h.meta.level)} · 출처 확인일 {h.meta.checked ?? '미확인'} · {h.meta.handsOnText ?? testMeta(h.meta.handsOn)?.name}
                    </p>
                  )}
                </li>
              ))}
            </ol>
          </div>
        )}
      </section>
    </div>
  );
}

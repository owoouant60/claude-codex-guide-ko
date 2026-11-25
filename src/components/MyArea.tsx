// 내 공간(로컬 모드): 즐겨찾기·학습 기록·내 프롬프트·데이터 내보내기/삭제(J10·J11의 로컬 부분).
// 로그인·기기 간 동기화는 STEP 03(Supabase Auth + RLS)에서 연결한다. 지금은 이 브라우저에만 저장된다.
import { useEffect, useState } from 'react';
import { announce, copyText } from '@/lib/announce';
import {
  clearLocalData,
  exportLocalData,
  KEYS,
  readList,
  readPrompts,
  readRecord,
  STORAGE_EVENT,
  storageAvailable,
  writeJSON,
  type SavedPrompt,
} from '@/lib/storage';
import { toolName } from '@/lib/taxonomy';
import { projectDate } from '@/lib/projectDate';

interface Props {
  guides: { id: string; title: string; href: string }[];
  levels: { key: string; name: string; stepIds: string[] }[];
}

export default function MyArea({ guides, levels }: Props) {
  const [favs, setFavs] = useState<string[]>([]);
  const [progress, setProgress] = useState<Record<string, boolean>>({});
  const [prompts, setPrompts] = useState<SavedPrompt[]>([]);
  const [available, setAvailable] = useState(true);
  const [confirming, setConfirming] = useState(false);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    const load = () => {
      setFavs(readList(KEYS.favorites));
      setProgress(readRecord(KEYS.roadmap));
      setPrompts(readPrompts());
    };
    load();
    setAvailable(storageAvailable());
    setLoaded(true);
    window.addEventListener(STORAGE_EVENT, load);
    window.addEventListener('storage', load);
    return () => {
      window.removeEventListener(STORAGE_EVENT, load);
      window.removeEventListener('storage', load);
    };
  }, []);

  const byId = new Map(guides.map((g) => [g.id, g]));

  const removeFav = (id: string) => {
    writeJSON(
      KEYS.favorites,
      readList(KEYS.favorites).filter((x) => x !== id),
    );
    announce('즐겨찾기에서 뺐습니다.');
  };
  const removePrompt = (id: string) => {
    writeJSON(
      KEYS.prompts,
      readPrompts().filter((p) => p.id !== id),
    );
    announce('저장한 프롬프트를 삭제했습니다.');
  };
  const download = () => {
    const blob = new Blob([JSON.stringify(exportLocalData(), null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `cxg-my-data-${projectDate()}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    announce('내 데이터를 JSON 파일로 내보냈습니다.');
  };
  const wipe = () => {
    clearLocalData();
    setConfirming(false);
    announce('이 브라우저에 저장된 이 사이트의 데이터를 모두 삭제했습니다.');
  };

  return (
    <div className="space-y-8">
      <section aria-labelledby="me-account" className="card">
        <h2 id="me-account" className="font-semibold text-lg flex flex-wrap items-center gap-2">
          계정 <span className="demo-badge">로컬 모드</span>
        </h2>
        <p className="mt-2 text-sm">
          로그인하지 않아도 모든 공개 문서를 읽고 검색할 수 있습니다. 아래 기록은 <strong>이 브라우저에만</strong> 저장되며 서버로 전송되지 않습니다.
        </p>
        <p className="mt-2 text-sm text-muted">로그인과 기기 간 동기화는 준비 중입니다. 서버 권한 검사(RLS)와 보안 검토를 마친 뒤 연결합니다.</p>
        <button type="button" className="btn mt-3" disabled aria-describedby="login-why">
          로그인 (준비 중)
        </button>
        <p id="login-why" className="sr-only">
          로그인 기능은 아직 서버에 연결되지 않아 사용할 수 없습니다.
        </p>
        {loaded && !available && (
          <p className="notice notice-warning mt-3 text-sm" role="alert">
            이 브라우저에서는 저장소를 쓸 수 없습니다(사생활 보호 모드 등). 기록이 저장되지 않습니다.
          </p>
        )}
      </section>

      <section aria-labelledby="me-favs">
        <h2 id="me-favs" className="text-xl font-bold">
          즐겨찾기 <span className="text-sm text-muted font-normal">({favs.length})</span>
        </h2>
        {favs.length === 0 ? (
          <p className="text-sm text-muted mt-2">즐겨찾기한 가이드가 없습니다. 가이드 화면의 ☆ 즐겨찾기 버튼으로 추가하세요.</p>
        ) : (
          <ul className="mt-2 space-y-2" data-testid="fav-list">
            {favs.map((id) => {
              const g = byId.get(id);
              return (
                <li key={id} className="card flex items-center justify-between gap-3">
                  {g ? (
                    <a href={g.href}>
                      {g.id} {g.title}
                    </a>
                  ) : (
                    <span className="text-muted">{id} (현재 공개되지 않은 문서)</span>
                  )}
                  <button type="button" className="btn btn-sm" onClick={() => removeFav(id)} aria-label={`${g?.title ?? id} 즐겨찾기 해제`}>
                    빼기
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section aria-labelledby="me-progress">
        <h2 id="me-progress" className="text-xl font-bold">
          학습 기록
        </h2>
        <ul className="mt-2 grid gap-2 sm:grid-cols-2">
          {levels.map((l) => {
            const n = l.stepIds.filter((s) => progress[s]).length;
            return (
              <li key={l.key} className="card text-sm">
                <a href={`/roadmap/${l.key}/`} className="font-semibold">
                  {l.name}
                </a>
                <span className="ml-2">
                  {n} / {l.stepIds.length}단계 완료
                </span>
              </li>
            );
          })}
        </ul>
      </section>

      <section aria-labelledby="me-prompts">
        <h2 id="me-prompts" className="text-xl font-bold">
          내 프롬프트 <span className="text-sm text-muted font-normal">({prompts.length})</span>
        </h2>
        {prompts.length === 0 ? (
          <p className="text-sm text-muted mt-2">
            저장한 프롬프트가 없습니다. <a href="/prompts/builder/">프롬프트 생성기</a>에서 만들어 저장하세요.
          </p>
        ) : (
          <ul className="mt-2 space-y-3" data-testid="prompt-list">
            {prompts.map((p) => (
              <li key={p.id} className="card">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold">{p.title}</p>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={async () => announce((await copyText(p.text)) ? `'${p.title}'을(를) 복사했습니다.` : '복사하지 못했습니다.')}
                    >
                      복사
                    </button>
                    <button type="button" className="btn btn-sm btn-danger" onClick={() => removePrompt(p.id)} aria-label={`${p.title} 삭제`}>
                      삭제
                    </button>
                  </div>
                </div>
                <p className="text-xs text-muted mt-1">
                  {toolName(p.tool)} 판 · 저장 {p.createdAt && !Number.isNaN(Date.parse(p.createdAt)) ? projectDate(p.createdAt) : '날짜 모름'}
                </p>
                <details className="mt-2 text-sm">
                  <summary className="cursor-pointer">내용 보기</summary>
                  <pre className="prompt-text mt-2">{p.text}</pre>
                </details>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-labelledby="me-data" className="card">
        <h2 id="me-data" className="font-semibold text-lg">
          내 데이터
        </h2>
        <p className="text-sm mt-1">이 사이트가 이 브라우저에 저장한 값: 즐겨찾기, 학습 기록, 내 프롬프트, 표시 설정(테마·밀도).</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {/* 수화(저장값 읽기) 전 클릭은 사라지므로 준비될 때까지 비활성 */}
          <button type="button" className="btn" onClick={download} disabled={!loaded}>
            JSON으로 내보내기
          </button>
          {!confirming ? (
            <button type="button" className="btn btn-danger" onClick={() => setConfirming(true)} disabled={!loaded}>
              이 브라우저의 내 데이터 삭제…
            </button>
          ) : (
            <div role="group" aria-label="삭제 확인" className="flex flex-wrap items-center gap-2">
              <span className="text-sm">되돌릴 수 없습니다. 삭제할까요?</span>
              <button type="button" className="btn btn-danger" onClick={wipe}>
                삭제
              </button>
              <button type="button" className="btn" onClick={() => setConfirming(false)}>
                취소
              </button>
            </div>
          )}
        </div>
        <p className="text-xs text-muted mt-2">
          계정 데이터 내보내기·계정 삭제(서버에 저장된 데이터)는 로그인 기능과 함께 제공됩니다. <a href="/privacy/">개인정보 안내</a>
        </p>
      </section>
    </div>
  );
}

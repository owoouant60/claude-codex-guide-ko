// 가이드 즐겨찾기(로컬). aria-pressed 토글 버튼.
import { useEffect, useState } from 'react';
import { announce } from '@/lib/announce';
import { KEYS, readList, STORAGE_EVENT, writeJSON } from '@/lib/storage';
import { useHydrated } from '@/lib/useHydrated';

export default function FavoriteButton({ id, title }: { id: string; title: string }) {
  const [on, setOn] = useState(false);
  // 수화 전 클릭은 처리기가 없어 사라진다(E2E 10회 중 1회 실패의 원인) → 준비될 때까지 비활성
  const hydrated = useHydrated();
  useEffect(() => {
    const load = () => setOn(readList(KEYS.favorites).includes(id));
    load();
    window.addEventListener(STORAGE_EVENT, load);
    return () => window.removeEventListener(STORAGE_EVENT, load);
  }, [id]);
  const toggle = () => {
    const list = readList(KEYS.favorites).filter((x) => x !== id);
    const next = on ? list : [id, ...list];
    const ok = writeJSON(KEYS.favorites, next);
    if (ok) setOn(!on); // 저장에 실패하면 눌림 상태를 바꾸지 않는다(검토 L-8)
    announce(ok ? `${title}을(를) 즐겨찾기${on ? '에서 뺐습니다' : '에 추가했습니다'}.` : '저장소를 쓸 수 없어 즐겨찾기를 저장하지 못했습니다.');
  };
  return (
    <button type="button" className="btn" aria-pressed={on} onClick={toggle} disabled={!hydrated}>
      <span aria-hidden="true">{on ? '★' : '☆'}</span> 즐겨찾기
    </button>
  );
}

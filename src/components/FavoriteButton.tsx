// 가이드 즐겨찾기(로컬). aria-pressed 토글 버튼.
import { useEffect, useState } from 'react';
import { announce } from '@/lib/announce';
import { KEYS, readList, STORAGE_EVENT, writeJSON } from '@/lib/storage';

export default function FavoriteButton({ id, title }: { id: string; title: string }) {
  const [on, setOn] = useState(false);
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
    <button type="button" className="btn" aria-pressed={on} onClick={toggle}>
      <span aria-hidden="true">{on ? '★' : '☆'}</span> 즐겨찾기
    </button>
  );
}

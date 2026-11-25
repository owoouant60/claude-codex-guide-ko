// 섬(React)이 수화되었는가. 서버에서 그린 버튼·체크박스는 수화 전에는 클릭 처리기가 없어 사용자의 조작이 사라진다
// (E2E 간헐 실패 원인: 검토 M-2, 2026-11-25 즐겨찾기). 되돌려 적용할 수 없는 조작 컨트롤은 이 값이 true일 때만 활성화한다.
// 글자 입력은 사라지지 않으므로 막지 않고 src/lib/preHydration.ts로 수화 후 상태에 옮긴다.
import { useEffect, useState } from 'react';

export function useHydrated(): boolean {
  const [hydrated, setHydrated] = useState(false);
  useEffect(() => setHydrated(true), []);
  return hydrated;
}

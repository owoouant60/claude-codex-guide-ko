// 섬(React 컴포넌트)이 수화(hydration)되기 전에 사용자가 입력한 값을 잃지 않게 한다(검토 M-2).
// 수화 전에 친 글자는 화면(DOM)에는 보이지만 React 상태에는 없다. 마운트 직후 DOM 값을 읽어 상태로 옮긴다.

export function domValue(id: string): string | null {
  if (typeof document === 'undefined') return null;
  const el = document.getElementById(id);
  return el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement || el instanceof HTMLSelectElement ? el.value : null;
}

/** 화면 값이 초기값과 다르면(= 수화 전에 입력됨) 그 값을, 같거나 요소가 없으면 null */
export function typedBeforeHydration(id: string, initial: string): string | null {
  const v = domValue(id);
  return v !== null && v !== initial ? v : null;
}

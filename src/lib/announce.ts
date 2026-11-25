// 화면 낭독기 알림(aria-live="polite"). BaseLayout의 #live-region을 쓴다.
export function announce(message: string): void {
  const el = document.getElementById('live-region');
  if (!el) return;
  // 같은 문장을 연달아 알려도 읽히도록 비웠다가 채운다
  el.textContent = '';
  window.setTimeout(() => {
    el.textContent = message;
  }, 30);
}

export async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    /* 아래 대체 방법으로 시도 */
  }
  try {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  } catch {
    return false;
  }
}

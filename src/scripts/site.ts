// 모든 페이지 공통 동작: 테마·밀도 설정, 모바일 메뉴, 코드·프롬프트 복사 버튼.
// 첫 페인트 전 적용은 BaseLayout의 인라인 스크립트가 맡고, 여기서는 사용자의 변경을 처리한다.
import { announce, copyText } from '@/lib/announce';
import { initAccountSync } from '@/lib/account';

const root = document.documentElement;
const media = window.matchMedia('(prefers-color-scheme: dark)');

function safeGet(k: string): string | null {
  try {
    return localStorage.getItem(k);
  } catch {
    return null;
  }
}
function safeSet(k: string, v: string): void {
  try {
    localStorage.setItem(k, v);
  } catch {
    /* 저장소를 쓸 수 없으면 이번 방문에만 적용된다 */
  }
}

function applyTheme(pref: string): void {
  const dark = pref === 'dark' || (pref === 'system' && media.matches);
  root.setAttribute('data-theme', dark ? 'dark' : 'light');
  root.setAttribute('data-theme-pref', pref);
}

function initSettings(): void {
  const theme = document.querySelector<HTMLSelectElement>('#pref-theme');
  const density = document.querySelector<HTMLSelectElement>('#pref-density');
  if (theme) {
    theme.value = root.getAttribute('data-theme-pref') ?? 'system';
    theme.addEventListener('change', () => {
      safeSet('theme', theme.value);
      applyTheme(theme.value);
      announce(`테마를 ${theme.selectedOptions[0]?.textContent ?? theme.value}(으)로 바꿨습니다.`);
    });
  }
  if (density) {
    density.value = root.getAttribute('data-density') ?? 'balanced';
    density.addEventListener('change', () => {
      safeSet('density', density.value);
      root.setAttribute('data-density', density.value);
      announce(`정보 밀도를 ${density.selectedOptions[0]?.textContent ?? density.value}(으)로 바꿨습니다.`);
    });
  }
  // 시스템 테마가 바뀌면 'system' 선택자에게 실시간 반영
  media.addEventListener('change', () => {
    if ((safeGet('theme') ?? 'system') === 'system') applyTheme('system');
  });
  // 다른 탭에서 바꾼 설정 반영
  window.addEventListener('storage', (e) => {
    if (e.key === 'theme') {
      applyTheme(e.newValue ?? 'system');
      if (theme) theme.value = e.newValue ?? 'system';
    }
    if (e.key === 'density') {
      root.setAttribute('data-density', e.newValue ?? 'balanced');
      if (density) density.value = e.newValue ?? 'balanced';
    }
  });
}

function initNav(): void {
  const btn = document.querySelector<HTMLButtonElement>('#nav-toggle');
  const nav = document.querySelector<HTMLElement>('#site-nav');
  if (!btn || !nav) return;
  btn.hidden = false;
  // 접힘 기준은 <html data-js="on">(첫 페인트 전 설정). 혹시 그 스크립트가 실패했어도 같은 상태가 되게 한 번 더 설정
  document.documentElement.setAttribute('data-js', 'on');
  btn.addEventListener('click', () => {
    const open = btn.getAttribute('aria-expanded') !== 'true';
    btn.setAttribute('aria-expanded', String(open));
    nav.dataset.open = String(open);
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && btn.getAttribute('aria-expanded') === 'true') {
      btn.setAttribute('aria-expanded', 'false');
      nav.dataset.open = 'false';
      btn.focus();
    }
  });
}

// '표시 설정' 팝오버(details): Esc·바깥 클릭으로 닫고, Esc면 열기 버튼으로 포커스를 돌린다(모바일 메뉴와 같은 동작, 검토 L-9)
function initPopover(): void {
  const box = document.querySelector<HTMLDetailsElement>('#display-settings');
  if (!box) return;
  const summary = box.querySelector('summary');
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && box.open) {
      box.open = false;
      summary?.focus();
    }
  });
  document.addEventListener('click', (e) => {
    if (box.open && e.target instanceof Node && !box.contains(e.target)) box.open = false;
  });
}

// 가이드 본문의 코드 블록마다 '코드 복사' 버튼을 붙이고, 가로 스크롤 영역을 키보드로 접근 가능하게 한다.
function initCodeBlocks(): void {
  document.querySelectorAll<HTMLPreElement>('.prose-guide pre').forEach((pre) => {
    if (pre.parentElement?.classList.contains('code-block')) return;
    const lang = pre.getAttribute('data-language') ?? '';
    const wrap = document.createElement('div');
    wrap.className = 'code-block';
    const bar = document.createElement('div');
    bar.className = 'code-block-bar';
    const label = document.createElement('span');
    label.textContent = lang ? lang : '코드';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn btn-sm';
    btn.textContent = '코드 복사';
    btn.dataset.copyFrom = 'pre';
    bar.append(label, btn);
    pre.before(wrap);
    wrap.append(bar, pre);
    pre.tabIndex = 0;
    pre.setAttribute('aria-label', `${lang || '코드'} 예제`);
  });
}

function initCopy(): void {
  document.addEventListener('click', async (e) => {
    const btn = (e.target as HTMLElement | null)?.closest<HTMLButtonElement>('[data-copy-from],[data-copy-target]');
    if (!btn) return;
    let text = '';
    if (btn.dataset.copyFrom === 'pre') {
      text = btn.closest('.code-block')?.querySelector('pre')?.innerText ?? '';
    } else if (btn.dataset.copyTarget) {
      const el = document.getElementById(btn.dataset.copyTarget);
      text = el instanceof HTMLTextAreaElement || el instanceof HTMLInputElement ? el.value : (el?.innerText ?? '');
    }
    const ok = text ? await copyText(text) : false;
    const label = btn.dataset.copyLabel ?? '';
    announce(ok ? `${label ? label + ' ' : ''}복사했습니다.` : '복사하지 못했습니다. 내용을 직접 선택해 복사하세요.');
    const original = btn.dataset.originalText ?? btn.textContent ?? '';
    btn.dataset.originalText = original;
    btn.textContent = ok ? '복사됨 ✓' : '복사 실패';
    window.setTimeout(() => (btn.textContent = original), 1800);
  });
}

initSettings();
initNav();
initPopover();
initCodeBlocks();
initCopy();
// 서버가 있는 배포(Worker)에서 로그인했으면 즐겨찾기·진도·내 프롬프트를 동기화. 정적 배포에서는 서버 확인 한 번(탭당) 뒤 아무것도 하지 않는다.
// 내 공간(/me/)에서만 로그인 여부를 항상 확인하고, 다른 페이지는 이 브라우저가 로그인한 적이 있을 때만 확인한다
void initAccountSync(location.pathname.startsWith('/me'));

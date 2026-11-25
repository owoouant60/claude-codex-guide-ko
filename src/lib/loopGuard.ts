// 코드 실습용 무한 루프 보호(ARCHITECTURE: 코드 실습 격리).
// 사용자 JS의 for / while / do 반복문 본문 첫머리에 시간 검사 호출을 넣는다.
// 동기 무한 루프는 부모 페이지에서 끊을 수 없을 수 있으므로(같은 프로세스) 실행 전에 변환한다.
//
// 한계(화면에도 표시): 중괄호 없는 한 줄 반복문, 재귀 호출, eval/new Function 안의 코드는 보호하지 못한다.

export const GUARD_FN = '__cxgLoopGuard';

const ID_CHAR = /[A-Za-z0-9_$]/;

interface Scan {
  code: string;
  i: number;
}

/** 문자열·주석·템플릿 리터럴을 건너뛴다. 건너뛰었으면 true */
function skipNonCode(s: Scan): boolean {
  const { code } = s;
  const c = code[s.i];
  const n = code[s.i + 1];
  if (c === '/' && n === '/') {
    const end = code.indexOf('\n', s.i);
    s.i = end === -1 ? code.length : end;
    return true;
  }
  if (c === '/' && n === '*') {
    const end = code.indexOf('*/', s.i + 2);
    s.i = end === -1 ? code.length : end + 2;
    return true;
  }
  if (c === '"' || c === "'" || c === '`') {
    s.i += 1;
    while (s.i < code.length) {
      const ch = code[s.i];
      if (ch === '\\') {
        s.i += 2;
        continue;
      }
      if (c === '`' && ch === '$' && code[s.i + 1] === '{') {
        // 템플릿 표현식: 괄호 짝을 맞춰 건너뛴다
        s.i += 2;
        let depth = 1;
        while (s.i < code.length && depth > 0) {
          if (skipNonCode(s)) continue;
          if (code[s.i] === '{') depth += 1;
          else if (code[s.i] === '}') depth -= 1;
          s.i += 1;
        }
        continue;
      }
      s.i += 1;
      if (ch === c) break;
    }
    return true;
  }
  return false;
}

function skipSpace(s: Scan): void {
  while (s.i < s.code.length) {
    if (/\s/.test(s.code[s.i])) s.i += 1;
    else if (s.code[s.i] === '/' && (s.code[s.i + 1] === '/' || s.code[s.i + 1] === '*')) skipNonCode(s);
    else break;
  }
}

/** s.i가 '('일 때 짝이 맞는 ')' 다음 위치로 옮긴다. 실패하면 false */
function skipParens(s: Scan): boolean {
  if (s.code[s.i] !== '(') return false;
  let depth = 0;
  while (s.i < s.code.length) {
    if (skipNonCode(s)) continue;
    const ch = s.code[s.i];
    if (ch === '(') depth += 1;
    else if (ch === ')') {
      depth -= 1;
      if (depth === 0) {
        s.i += 1;
        return true;
      }
    }
    s.i += 1;
  }
  return false;
}

/** s.i가 '{'일 때 짝이 맞는 '}' 다음 위치로 옮긴다. 실패하면 false */
function skipBraces(s: Scan): boolean {
  if (s.code[s.i] !== '{') return false;
  let depth = 0;
  while (s.i < s.code.length) {
    if (skipNonCode(s)) continue;
    const ch = s.code[s.i];
    if (ch === '{') depth += 1;
    else if (ch === '}') {
      depth -= 1;
      if (depth === 0) {
        s.i += 1;
        return true;
      }
    }
    s.i += 1;
  }
  return false;
}

function wordAt(code: string, i: number, word: string): boolean {
  if (!code.startsWith(word, i)) return false;
  const before = i > 0 ? code[i - 1] : '';
  const after = code[i + word.length] ?? '';
  return !ID_CHAR.test(before) && before !== '.' && !ID_CHAR.test(after);
}

export interface GuardResult {
  code: string;
  guarded: number;
  /** 중괄호가 없어 보호하지 못한 반복문 수 */
  unguarded: number;
}

export function addLoopGuards(code: string): GuardResult {
  const inserts: number[] = [];
  const doTails = new Set<number>(); // do { … } 뒤에 오는 while의 위치(조건부일 뿐 반복문 본문이 아님)
  let unguarded = 0;
  const s: Scan = { code, i: 0 };
  while (s.i < code.length) {
    if (skipNonCode(s)) continue;
    const start = s.i;
    if (wordAt(code, start, 'for') || wordAt(code, start, 'while')) {
      const isFor = code.startsWith('for', start);
      s.i = start + (isFor ? 3 : 5);
      skipSpace(s);
      if (isFor && wordAt(code, s.i, 'await')) {
        s.i += 5;
        skipSpace(s);
      }
      if (!skipParens(s)) continue;
      if (doTails.has(start)) continue; // do 쪽에서 이미 보호함
      skipSpace(s);
      if (code[s.i] === '{') {
        inserts.push(s.i + 1);
        s.i += 1;
      } else {
        unguarded += 1;
      }
      continue;
    }
    if (wordAt(code, start, 'do')) {
      s.i = start + 2;
      skipSpace(s);
      if (code[s.i] === '{') {
        inserts.push(s.i + 1);
        // 본문 끝 다음의 while 위치를 기록해 둔다(본문 안의 반복문은 계속 검사하므로 s는 옮기지 않음)
        const look: Scan = { code, i: s.i };
        if (skipBraces(look)) {
          skipSpace(look);
          if (wordAt(code, look.i, 'while')) doTails.add(look.i);
        }
        s.i += 1;
      } else unguarded += 1;
      continue;
    }
    s.i += 1;
  }
  let out = code;
  for (const at of [...inserts].sort((a, b) => b - a)) out = out.slice(0, at) + `${GUARD_FN}();` + out.slice(at);
  return { code: out, guarded: inserts.length, unguarded };
}

/** HTML 안의 인라인 <script> 본문에도 같은 변환을 적용한다(외부 src 스크립트는 CSP가 막는다). */
export function guardInlineScripts(html: string): GuardResult {
  let guarded = 0;
  let unguarded = 0;
  const out = html.replace(/(<script\b[^>]*>)([\s\S]*?)(<\/script>)/gi, (_m, open: string, body: string, close: string) => {
    const r = addLoopGuards(body);
    guarded += r.guarded;
    unguarded += r.unguarded;
    return open + r.code + close;
  });
  return { code: out, guarded, unguarded };
}

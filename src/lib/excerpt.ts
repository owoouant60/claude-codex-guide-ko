// Pagefind 발췌문을 안전하게 조각낸다. <mark> 강조만 살리고 다른 태그는 모두 버린다.
// innerHTML을 쓰지 않으므로 발췌문에 무엇이 들어 있어도 스크립트가 실행되지 않는다.

export interface ExcerptPart {
  text: string;
  mark: boolean;
}

const ENTITIES: Record<string, string> = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };

export function decodeEntities(s: string): string {
  return s.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (m, e: string) => {
    if (e[0] === '#') {
      const code = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
      return Number.isFinite(code) && code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : m;
    }
    return ENTITIES[e.toLowerCase()] ?? m;
  });
}

export function parseExcerpt(html: string): ExcerptPart[] {
  const parts: ExcerptPart[] = [];
  let mark = false;
  for (const token of html.split(/(<\/?mark\b[^>]*>)/i)) {
    if (/^<mark\b/i.test(token)) {
      mark = true;
      continue;
    }
    if (/^<\/mark/i.test(token)) {
      mark = false;
      continue;
    }
    const text = decodeEntities(token.replace(/<[^>]*>/g, ''));
    if (text) parts.push({ text, mark });
  }
  return parts;
}

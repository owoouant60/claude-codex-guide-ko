import { parseExcerpt } from '@/lib/excerpt';

/** Pagefind 발췌문을 텍스트로 렌더링(강조 <mark>만 허용). */
export default function Excerpt({ html }: { html: string }) {
  return (
    <>
      {parseExcerpt(html).map((p, i) => (p.mark ? <mark key={i}>{p.text}</mark> : <span key={i}>{p.text}</span>))}
    </>
  );
}

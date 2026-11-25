// 질문 문장 → 검색어. 의문사·어미를 덜어낸다(형태소 분석이 아닌 단순 규칙이며, 한계가 있다).
const STOP = /(어떻게|무엇을|무엇|뭐|왜|언제|어디서|하나요|할까요|되나요|있나요|인가요|합니까|싶어요|싶습니다|알려\s*주세요|해야|방법|\?|？)/g;

export function toQuery(question: string): string {
  const q = question.replace(STOP, ' ').replace(/\s+/g, ' ').trim();
  return q || question.trim();
}

// 검사 결과 한 건. rule은 고정 코드(테스트·보고서에서 찾을 때 쓰는 이름), message는 사람이 읽는 원인, hint는 고치는 방법.

export type IssueLevel = 'error' | 'warning';

export interface Issue {
  level: IssueLevel;
  rule: string;
  message: string;
  file?: string;
  line?: number;
  id?: string;
  hint?: string;
}

export function formatIssue(i: Issue): string {
  const where = i.file ? `${i.file}${i.line ? `:${i.line}` : ''}` : '(전체)';
  const tag = i.level === 'error' ? '오류' : '경고';
  return `[${tag}] ${i.rule} — ${where}${i.id ? ` (${i.id})` : ''}\n    ${i.message}${i.hint ? `\n    → ${i.hint}` : ''}`;
}

export const countLevel = (issues: Issue[], level: IssueLevel) => issues.filter((i) => i.level === level).length;

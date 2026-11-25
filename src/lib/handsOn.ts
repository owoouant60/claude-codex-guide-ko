// 실습 상태 표시(콘텐츠 담당 개발 요청 §6-1).
// hands_on_test_status는 '공통 실습'(도구 없이 직접 돌린 스크립트·명령) 결과다. Claude Code·Codex 절차를 각각 실행한 결과는
// 선택 필드 hands_on_by_tool에 적는다. 배지·카드가 도구 실행을 과장하지 않도록 표시 문구는 이 파일에서만 만든다.
import { testMeta, toolName } from './taxonomy';

export const HANDS_ON_SCOPES = ['common', 'claude-code', 'codex'] as const;
export type HandsOnScope = (typeof HANDS_ON_SCOPES)[number];
export type HandsOnByTool = Partial<Record<HandsOnScope, string>>;

export interface HandsOnBadge {
  scope: string;
  label: string;
  value: string;
  /** hands_on_by_tool에 값이 적혀 있는가(없으면 미실행으로 표시) */
  recorded: boolean;
}

export interface HandsOnView {
  /** 도구별 결과가 기록되어 있는가 */
  perTool: boolean;
  badges: HandsOnBadge[];
  /** 카드·목록용 한 줄 */
  text: string;
}

const SHORT: Record<string, string> = { passed: '통과', failed: '실패', 'not-run': '미실행', blocked: '차단' };
const short = (v: string) => SHORT[v] ?? testMeta(v)?.name ?? v;

/**
 * @param status hands_on_test_status (공통 실습)
 * @param byTool hands_on_by_tool (없으면 null/undefined)
 * @param tools 문서가 다루는 도구
 */
export function handsOnView(status: string, byTool: HandsOnByTool | null | undefined, tools: readonly string[]): HandsOnView {
  const common: HandsOnBadge = { scope: 'common', label: '공통 실습', value: byTool?.common ?? status, recorded: true };
  if (!byTool) return { perTool: false, badges: [common], text: `공통 실습 ${short(common.value)}` };
  const perTool = tools.map((t) => {
    const v = byTool[t as HandsOnScope];
    return { scope: t, label: `${toolName(t)} 절차`, value: v ?? 'not-run', recorded: v !== undefined };
  });
  return {
    perTool: true,
    badges: [common, ...perTool],
    text: `실습: 공통 ${short(common.value)} · ${perTool.map((b) => `${toolName(b.scope)} ${short(b.value)}`).join(' · ')}`,
  };
}

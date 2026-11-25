// 프롬프트 생성기(템플릿 기반, LLM 아님). 입력을 정해진 틀에 채워 넣고, 빠진 항목을 경고한다.

export interface BuilderInput {
  tool: 'claude-code' | 'codex';
  goal: string;
  background: string;
  environment: string;
  constraints: string;
  verification: string;
  output: string;
  /** 구현 전에 계획을 먼저 받을지 */
  planFirst: boolean;
}

export const EMPTY_INPUT: BuilderInput = {
  tool: 'claude-code',
  goal: '',
  background: '',
  environment: '',
  constraints: '',
  verification: '',
  output: '',
  planFirst: true,
};

export interface FieldError {
  field: keyof BuilderInput;
  message: string;
}

export function validate(input: BuilderInput): FieldError[] {
  const errors: FieldError[] = [];
  if (input.goal.trim().length < 5) errors.push({ field: 'goal', message: '목표를 5자 이상 적어 주세요. 무엇을 만들거나 바꾸려는지 적습니다.' });
  if (input.goal.length > 2000) errors.push({ field: 'goal', message: '목표는 2,000자 이내로 줄여 주세요.' });
  return errors;
}

/** 빈 항목에 대한 권고(오류는 아님) */
export function warnings(input: BuilderInput): string[] {
  const w: string[] = [];
  if (!input.verification.trim()) w.push('완료 기준·검증 방법이 비어 있어 기본 문구를 넣었습니다. 직접 적으면 결과를 확인하기 쉬워집니다.');
  if (!input.environment.trim()) w.push('작업 환경(운영체제·언어·버전)이 비어 있습니다.');
  return w;
}

const INSTR: Record<BuilderInput['tool'], string> = { 'claude-code': 'CLAUDE.md', codex: 'AGENTS.md' };

/** 여러 줄 입력을 목록으로. 이미 '- '로 시작하면 그대로 둔다. */
export function toBullets(text: string): string[] {
  return text
    .split(/\r?\n/)
    .map((l) => l.trim().replace(/^[-*•]\s*/, ''))
    .filter(Boolean)
    .map((l) => `- ${l}`);
}

export function buildPrompt(input: BuilderInput): string {
  const instr = INSTR[input.tool];
  const lines: string[] = [];
  lines.push('## 배경');
  lines.push(`이 저장소의 ${instr}가 있으면 먼저 읽고 그 규칙을 따라 주세요.`);
  if (input.background.trim()) lines.push(input.background.trim());
  lines.push('');
  lines.push('## 목표');
  lines.push(input.goal.trim());
  lines.push('');
  lines.push('## 작업 환경');
  lines.push(input.environment.trim() ? toBullets(input.environment).join('\n') : '- (작업 환경을 확인해 주세요: 운영체제, 언어·런타임 버전)');
  lines.push('');
  lines.push('## 제약');
  lines.push(...toBullets(input.constraints));
  if (input.planFirst) lines.push('- 구현 전에 바꿀 파일과 작업 순서를 먼저 제안하고, 확인을 받은 뒤 진행해 주세요.');
  lines.push('- API 키·토큰 같은 비밀정보를 출력하거나 파일에 쓰지 마세요.');
  lines.push('- 되돌리기 어려운 작업(삭제, 덮어쓰기, 외부 전송)은 실행 전에 확인을 받아 주세요.');
  lines.push('');
  lines.push('## 완료 기준과 검증');
  if (input.verification.trim()) lines.push(...toBullets(input.verification));
  else lines.push('- 변경이 목표를 충족하는지 확인할 방법(테스트, 실행 결과)을 제안하고 실행해 주세요.');
  lines.push('- 실제로 실행한 명령과 결과를 그대로 보고하고, 실행하지 못한 검증은 "미실행"으로 표시해 주세요.');
  lines.push('');
  lines.push('## 출력 형식');
  if (input.output.trim()) lines.push(...toBullets(input.output));
  else {
    lines.push('1. 변경 요약');
    lines.push('2. 변경한 파일 목록');
    lines.push('3. 실행한 검증과 결과');
    lines.push('4. 남은 위험과 다음 작업');
  }
  return lines.join('\n');
}

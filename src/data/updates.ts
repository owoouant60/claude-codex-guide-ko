// 업데이트 기록(수동). 주간 자동 변경 감지는 STEP 06에서 만든다. 여기 적힌 도구 변경은
// '확인한 날 공식 페이지에서 본 사실'이며, 그 뒤의 변경은 반영되지 않았을 수 있다.
// 근거: docs/SOURCES.md (확인일 2026-11-23)

// 업데이트 기록(도구 변경 확인 기록 포함)의 편집 상태. 관리자 검토 전이므로 draft →
// M-3 정책에 따라 페이지는 보이되 noindex + 사이트맵 제외(src/data/siteContent.ts). 공개 문서 변경 이력 부분은 이미 승인된 내용이다.
export const UPDATES_STATUS = { editorial: 'draft' } as const;

export interface UpdateEntry {
  date: string; // 기록한 날(확인일)
  kind: 'tool' | 'site' | 'guide';
  title: string;
  summary: string;
  source?: { title: string; url: string };
}

export const UPDATES: UpdateEntry[] = [
  {
    date: '2026-11-26',
    kind: 'site',
    title: '패스키 로그인·기기 간 동기화·관리자 승인 연결',
    summary:
      '서버 기능(Cloudflare Workers + D1)을 연결했습니다. 패스키로 가입·로그인하면 즐겨찾기·학습 기록·내 프롬프트가 기기 간에 동기화되고, 로그아웃해도 이 브라우저의 기록은 남습니다. 공개 문서는 관리자가 내용 판 단위로 승인한 것만 실립니다.',
  },
  {
    date: '2026-11-25',
    kind: 'site',
    title: '시제품 화면 추가 (STEP 02)',
    summary:
      '활용 사례 탐색, 가이드 검색·필터, 학습 로드맵, 도구 비교, 프롬프트 라이브러리·생성기, 웹 코드 실습, 검색 기반 질문 도우미, 내 공간(로컬 모드), 관리자 데모 화면을 추가했습니다. 로그인·동기화·관리자 권한은 아직 서버에 연결되지 않았습니다.',
  },
  {
    date: '2026-11-23',
    kind: 'tool',
    title: 'Claude Code 변경 이력 확인: 최상단 2.1.330 (2026-11-20)',
    summary: '공식 변경 이력 페이지의 최상단 항목을 확인한 기록입니다. 이후 버전은 다음 확인 때 반영합니다.',
    source: { title: 'Claude Code changelog', url: 'https://code.claude.com/docs/en/changelog' },
  },
  {
    date: '2026-11-23',
    kind: 'tool',
    title: 'Codex CLI 변경 이력 확인: 최상단 0.171.0 (2026-11-20)',
    summary: 'ChatGPT·Codex 변경 이력 최상단 항목입니다. GitHub 릴리스의 Latest도 0.171.0이며, 그보다 앞선 프리릴리스(rust-v0.173.0-alpha.4)가 있습니다.',
    source: { title: 'ChatGPT·Codex changelog', url: 'https://learn.chatgpt.com/docs/changelog' },
  },
  {
    date: '2026-11-23',
    kind: 'tool',
    title: 'Codex 문서 주소 이동 확인',
    summary: 'developers.openai.com/codex 아래 문서가 learn.chatgpt.com/docs 로 308 리다이렉트됩니다. 이 사이트의 출처 기록은 최종 주소를 씁니다.',
    source: { title: 'Codex 문서 허브', url: 'https://learn.chatgpt.com/docs' },
  },
  {
    date: '2026-11-23',
    kind: 'site',
    title: '전체 개발 계획 승인 (STEP 01)',
    summary: '기술 선정(Astro + Pagefind, Cloudflare·Supabase 무료 구성)과 128개 콘텐츠 6라운드 제작 계획이 승인되었습니다.',
  },
];

export const KIND_NAME: Record<UpdateEntry['kind'], string> = { tool: '도구 변경', site: '사이트', guide: '문서' };

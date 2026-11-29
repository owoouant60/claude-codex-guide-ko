// 빌드 전 콘텐츠 검사(오프라인). `npm run build`의 첫 단계 — 오류가 1건이라도 있으면 exit 1로 빌드를 멈춘다.
// 검사: 중복 id·slug·제목·요약, 백로그에 없는 id, 검토 이상인데 출처·확인일 없음, 미래 날짜, 본문 거의 같은 문서,
//       참조 파일·이미지·실습 증거 존재, 스크린샷/모식도 표시와 캡처 기록, 공개 문서 → 비공개 문서 링크.
//       용어 사전(src/content/glossary): 형식·쉬운 설명 필수·길이, id = 파일 이름, 항목 사이 표기 중복, 관련 가이드 실재.
//       선행 지식(prerequisites)의 가이드 ID·용어 사전 표기가 30초 요약 '전제'에 나오는지(경고만).
// 사용: node scripts/check-content.mjs [--guides <폴더>] [--glossary <폴더>] [--today YYYY-MM-DD] [--json] [--strict]
//   --glossary  기본은 가이드 폴더 옆의 glossary(GLOSSARY_DIR 환경 변수로도 지정)
//   --strict  경고도 실패로 본다   --json  결과를 JSON으로 출력
import { existsSync } from 'node:fs';
import { checkContent } from '../src/lib/pipeline/checks.ts';
import { glossaryDirOf } from '../src/lib/contentDirs.ts';
import { checkEvidence } from '../src/lib/pipeline/evidence.ts';
import { checkGlossary } from '../src/lib/pipeline/glossaryChecks.ts';
import { glossaryTerms, loadGlossaryFiles } from '../src/lib/pipeline/glossaryLoad.ts';
import { countLevel, formatIssue } from '../src/lib/pipeline/issues.ts';
import { gitIgnored, loadBacklog, loadGuides, parseArgs } from '../src/lib/pipeline/load.ts';
import { checkPrerequisites } from '../src/lib/pipeline/prereqChecks.ts';
import { projectDate, projectTimeZone } from '../src/lib/projectDate.ts';

const args = parseArgs(process.argv.slice(2));
const root = process.cwd();
const guidesDir = typeof args.guides === 'string' ? args.guides : (process.env.GUIDES_DIR || 'src/content/guides');
// 기준일: --today(YYYY-MM-DD)가 있으면 그것, 없으면 --now(시험용 ISO 시각) 또는 지금의 프로젝트 시간대(Asia/Seoul, PROJECT_TIME_ZONE) 날짜
const now = typeof args.now === 'string' ? new Date(args.now) : new Date();
if (Number.isNaN(now.getTime())) {
  console.error(`--now 값이 올바른 시각이 아닙니다: ${args.now}`);
  process.exit(2);
}
const today = typeof args.today === 'string' ? args.today : projectDate(now);

const docs = loadGuides(root, guidesDir);
const glossaryDir = glossaryDirOf({ GLOSSARY_DIR: typeof args.glossary === 'string' ? args.glossary : process.env.GLOSSARY_DIR, GUIDES_DIR: guidesDir });
const glossary = loadGlossaryFiles(root, glossaryDir);
const backlog = loadBacklog(root);
let gitChecked = true;
const isIgnored = (paths) => {
  const s = gitIgnored(root, paths);
  if (s === null) gitChecked = false;
  return s ?? new Set();
};
const issues = [
  ...checkContent(docs, backlog, { today }),
  ...checkEvidence(docs, { repoRoot: root, exists: existsSync, today, isIgnored }),
  ...checkGlossary(glossary, { guideIds: new Set(docs.map((d) => d.id).filter(Boolean)) }),
  ...checkPrerequisites(docs, { terms: glossaryTerms(glossary) }),
];
const errors = countLevel(issues, 'error');
const warnings = countLevel(issues, 'warning');
const failed = errors > 0 || (args.strict === true && warnings > 0);

if (args.json === true) {
  console.log(JSON.stringify({ guidesDir, docs: docs.length, glossaryDir, glossary: glossary.length, today, timeZone: projectTimeZone(), errors, warnings, failed, issues }, null, 2));
} else {
  console.log(`콘텐츠 검사: ${guidesDir} — 문서 ${docs.length}개${existsSync(guidesDir) ? '' : ' (폴더 없음)'}, 기준일 ${today} (${projectTimeZone()})`);
  console.log(`용어 사전: ${glossaryDir} — 항목 ${glossary.length}개`);
  const sorted = [...issues].sort((a, b) => (a.level === b.level ? 0 : a.level === 'error' ? -1 : 1));
  for (const i of sorted) console[i.level === 'error' ? 'error' : 'warn'](formatIssue(i));
  if (!gitChecked) console.warn('알림: Git 저장소가 아니라 참조 파일의 .gitignore 여부는 검사하지 못했습니다.');
  console.log(`결과: 오류 ${errors}건, 경고 ${warnings}건${failed ? ' → 빌드 차단' : ' → 통과'}`);
}
process.exit(failed ? 1 : 0);

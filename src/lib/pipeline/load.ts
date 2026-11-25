// Node 전용(파일 시스템): 가이드 폴더와 백로그를 읽는다. 스크립트와 단위 테스트가 쓴다. 브라우저 번들에 넣지 않는다.
import { spawnSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, resolve, sep } from 'node:path';
import { parseBacklog, type BacklogItem } from '../backlog.ts';
import { parseGuideSource, type GuideDoc } from './guideDoc.ts';

export function walkFiles(dir: string): string[] {
  if (!existsSync(dir)) return [];
  return readdirSync(dir)
    .sort()
    .flatMap((name) => {
      const p = join(dir, name);
      return statSync(p).isDirectory() ? walkFiles(p) : [p];
    });
}

/** Astro glob 로더와 같은 규칙(**\/*.{md,mdx})으로 가이드 파일을 읽는다. */
export function loadGuides(repoRoot: string, guidesDir: string): GuideDoc[] {
  const root = resolve(repoRoot);
  return walkFiles(resolve(root, guidesDir))
    .filter((f) => /\.mdx?$/i.test(f))
    .map((f) => parseGuideSource(relative(root, f).split(sep).join('/'), f, readFileSync(f, 'utf8')));
}

export function loadBacklog(repoRoot: string): BacklogItem[] {
  return parseBacklog(readFileSync(join(repoRoot, 'docs', 'CONTENT_BACKLOG.md'), 'utf8'));
}

/**
 * 절대 경로 목록 중 Git이 무시하는 것(`git check-ignore`). 이미 커밋된(추적 중인) 파일은 무시 대상이 아니다.
 * Git이 없거나 저장소가 아니면 null(검사 생략).
 */
export function gitIgnored(repoRoot: string, absPaths: string[]): Set<string> | null {
  const root = resolve(repoRoot);
  const relOf = new Map(absPaths.map((a) => [relative(root, a).split(sep).join('/'), a]));
  // -z: 경로를 NUL로 구분하고 따옴표·8진 이스케이프 없이 주고받는다(한글 경로)
  const input = [...relOf.keys()].join('\0') + '\0';
  const r = spawnSync('git', ['check-ignore', '-z', '--stdin'], { cwd: root, input, encoding: 'utf8' });
  // 종료 코드: 0 = 무시되는 것이 있음, 1 = 없음, 그 밖 = 오류(저장소 아님 등)
  if (r.error || (r.status !== 0 && r.status !== 1)) return null;
  return new Set(
    r.stdout
      .split('\0')
      .filter(Boolean)
      .map((p) => relOf.get(p) ?? '')
      .filter(Boolean),
  );
}

/** 명령줄 인자: --key value / --flag. 같은 키를 여러 번 쓰면 배열 */
export function parseArgs(argv: string[]): Record<string, string | true | string[]> {
  const out: Record<string, string | true | string[]> = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) continue;
    const [k, inline] = a.slice(2).split(/=(.*)/s, 2);
    const v = inline ?? (argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true);
    const prev = out[k];
    out[k] = prev === undefined ? v : ([] as string[]).concat(prev as string | string[], v as string);
  }
  return out;
}

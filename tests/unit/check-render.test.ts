// 초안 렌더 검사(scripts/check-render.mjs) 명령줄 시험. 실제 astro build를 임시 폴더에 돌리므로 느리다(각 10초 안팎).
import { spawnSync } from 'node:child_process';
import { existsSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const run = (guides: string) =>
  spawnSync(process.execPath, ['scripts/check-render.mjs', '--guides', guides], { encoding: 'utf8', env: { ...process.env, GUIDES_DIR: '' } });
const STORE = resolve('node_modules', '.astro', 'data-store.json');

describe('check-render', () => {
  it(
    '초안 포함 모든 상태를 렌더하고, Windows 절대 경로도 받고, 운영 콘텐츠 캐시를 건드리지 않는다',
    () => {
      const before = existsSync(STORE) ? statSync(STORE).mtimeMs : null;
      const r = run(resolve('tests/fixtures/guides')); // 절대 경로(C:\…)
      expect(r.stderr).not.toContain('scheme file');
      expect(r.status).toBe(0);
      expect(r.stdout).toContain('"draft":1');
      expect(r.stdout).toContain('6개 모두 렌더됨');
      expect(existsSync(STORE) ? statSync(STORE).mtimeMs : null).toBe(before);
    },
    180_000,
  );

  it(
    '음성: 초안의 MDX 문법 오류 → exit 1 (운영 빌드는 초안을 렌더하지 않아 놓치는 오류)',
    () => {
      const r = run('tests/fixtures/render-bad/mdx');
      expect(r.status).toBe(1);
      expect(r.stderr).toContain('렌더 실패');
      expect(r.stderr).toMatch(/closing tag/i);
    },
    180_000,
  );

  it(
    '음성: hands_on_by_tool 스키마 위반(tools에 없는 도구, 증거 없는 passed) → exit 1',
    () => {
      const r = run('tests/fixtures/render-bad/schema');
      expect(r.status).toBe(1);
      expect(r.stderr).toContain('tools에 없는 도구의 실습 상태입니다: codex');
      expect(r.stderr).toContain('hands_on_by_tool.codex가 passed이면 증거가 1개 이상 필요합니다');
    },
    180_000,
  );
});

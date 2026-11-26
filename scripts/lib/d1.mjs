// wrangler d1 execute 호출 도우미(운영 스크립트 공용: 배포 게이트·publish:apply·백업 등).
// target: 'remote'(운영 D1 — 총괄·사용자 PC에서만, wrangler login 필요) | 'local'(로컬 D1, 시험·확인용).
// local은 --config·--persist-to로 어느 로컬 상태인지 고른다(기본: 저장소 wrangler.jsonc + .wrangler/state).
// --cwd: 다른 폴더의 설정·기본 로컬 상태로(로컬 시험용 — d1 export는 --persist-to를 받지 않아 폴더로 고른다).
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';

const WRANGLER = resolve('node_modules', 'wrangler', 'bin', 'wrangler.js');

/** 명령줄 인자 → 대상. --remote가 없으면 로컬(실수로 운영에 닿지 않게 기본은 로컬) */
export function d1Target(args) {
  if (args.remote === true && args.local === true) throw new Error('--remote와 --local을 함께 쓸 수 없습니다');
  return {
    target: args.remote === true ? 'remote' : 'local',
    config: typeof args.config === 'string' ? args.config : undefined,
    persistTo: typeof args['persist-to'] === 'string' ? args['persist-to'] : undefined,
    cwd: typeof args.cwd === 'string' ? args.cwd : undefined,
  };
}

export function wranglerArgs({ target, config, persistTo, cwd }, ...rest) {
  const a = [WRANGLER, ...rest, target === 'remote' ? '--remote' : '--local'];
  if (config) a.push('--config', config);
  if (cwd) a.push('--cwd', cwd);
  if (target === 'local' && persistTo) a.push('--persist-to', persistTo);
  return a;
}

export function runWrangler(t, rest, { input } = {}) {
  const r = spawnSync(process.execPath, wranglerArgs(t, ...rest), {
    encoding: 'utf8',
    input,
    env: { ...process.env, WRANGLER_SEND_METRICS: 'false' },
    maxBuffer: 64 * 1024 * 1024,
  });
  if (r.status !== 0) throw new Error(`wrangler ${rest.slice(0, 3).join(' ')} 실패(${t.target}):\n${(r.stderr || r.stdout || '').trim().slice(-2000)}`);
  return r.stdout;
}

/** SELECT 한 문장 → 행 배열 */
export function d1Query(t, sql) {
  const out = runWrangler(t, ['d1', 'execute', 'DB', '--json', '--command', sql]);
  const start = out.indexOf('[');
  const parsed = JSON.parse(out.slice(start));
  return parsed.flatMap((r) => r.results ?? []);
}

/** SQL 파일 실행(목록 올리기 등). --yes: 묻지 않고 진행 */
export function d1File(t, file) {
  return runWrangler(t, ['d1', 'execute', 'DB', '--file', file, '--yes']);
}

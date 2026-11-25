// 빌드 시점에만 쓰는 백로그 로더(Node fs). 브라우저 번들에 들어가지 않는다.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseBacklog, type BacklogItem } from './backlog';

let cache: BacklogItem[] | null = null;

export function getBacklog(): BacklogItem[] {
  if (!cache) cache = parseBacklog(readFileSync(join(process.cwd(), 'docs', 'CONTENT_BACKLOG.md'), 'utf8'));
  return cache;
}

// docs/CONTENT_BACKLOG.md(128개 계획 주제)를 읽는다. 계획 제목은 '문서'가 아니므로
// 화면에는 링크 없이 '준비 중(planned)'으로만 보여 주고, 검색 인덱스·사이트맵에는 넣지 않는다.
import { CATEGORIES, LEVELS } from './taxonomy.ts';

export interface BacklogItem {
  id: string;
  category: string;
  level: string;
  title: string;
}

export function parseBacklog(md: string): BacklogItem[] {
  const catByName = new Map<string, string>(CATEGORIES.map((c) => [c.name, c.key]));
  const levelByName = new Map<string, string>(LEVELS.map((l) => [l.name, l.key]));
  const items: BacklogItem[] = [];
  for (const line of md.split(/\r?\n/)) {
    if (!/^\|\s*[A-Z]{2}-\d{3}\s*\|/.test(line)) continue;
    const [id, catName, levelName, title] = line.split('|').slice(1, -1).map((c) => c.trim());
    const category = catByName.get(catName);
    const level = levelByName.get(levelName);
    if (!category || !level) throw new Error(`CONTENT_BACKLOG.md 분류 해석 실패: ${id} (${catName} / ${levelName})`);
    items.push({ id, category, level, title });
  }
  return items;
}

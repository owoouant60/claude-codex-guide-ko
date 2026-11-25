// 로드맵 목록의 난이도별 진행률(로컬 저장값 읽기 전용).
import { useEffect, useState } from 'react';
import { KEYS, readRecord, STORAGE_EVENT } from '@/lib/storage';

export default function RoadmapOverview({ stepIds, levelName }: { stepIds: string[]; levelName: string }) {
  const [n, setN] = useState<number | null>(null);
  useEffect(() => {
    const load = () => {
      const r = readRecord(KEYS.roadmap);
      setN(stepIds.filter((id) => r[id]).length);
    };
    load();
    window.addEventListener(STORAGE_EVENT, load);
    return () => window.removeEventListener(STORAGE_EVENT, load);
  }, [stepIds]);
  if (n === null) return <span className="text-sm text-muted">{stepIds.length}단계</span>;
  return (
    <span className="text-sm text-muted">
      {levelName} {n} / {stepIds.length}단계 완료
    </span>
  );
}

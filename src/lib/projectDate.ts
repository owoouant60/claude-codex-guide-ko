// 프로젝트 기준 날짜(콘텐츠 담당 개발 요청 7): 날짜 판정·표시는 UTC가 아니라 프로젝트 시간대(기본 Asia/Seoul) 기준이다.
// UTC로 '오늘'을 정하면 한국 시간 00~09시에는 오늘(KST) 날짜를 적은 글이 '미래 날짜'로 빌드 차단된다.
// Node 스크립트에서는 PROJECT_TIME_ZONE 환경 변수로 바꿀 수 있다(IANA 이름, 예: Asia/Seoul). 브라우저에서는 기본값을 쓴다.
// 주의: 이 파일은 Node가 타입 제거로 직접 실행하므로 지울 수 있는 TS 문법만 쓴다.

export const DEFAULT_TIME_ZONE = 'Asia/Seoul';

export function projectTimeZone(): string {
  const fromEnv = typeof process !== 'undefined' ? process.env?.PROJECT_TIME_ZONE : undefined;
  return fromEnv || DEFAULT_TIME_ZONE;
}

const dateFmt = new Map<string, Intl.DateTimeFormat>();
function fmt(timeZone: string, withTime: boolean): Intl.DateTimeFormat {
  const key = `${timeZone}|${withTime}`;
  let f = dateFmt.get(key);
  if (!f) {
    // 잘못된 시간대 이름이면 RangeError — 조용히 UTC로 바꾸지 않고 알린다
    f = new Intl.DateTimeFormat('en-CA', {
      timeZone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      ...(withTime ? { hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' } : {}),
    });
    dateFmt.set(key, f);
  }
  return f;
}

/** 주어진 순간의 프로젝트 시간대 날짜 YYYY-MM-DD */
export function projectDate(at: Date | string | number = new Date(), timeZone: string = projectTimeZone()): string {
  const d = at instanceof Date ? at : new Date(at);
  const p = Object.fromEntries(fmt(timeZone, false).formatToParts(d).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}`;
}

/** 주어진 순간의 프로젝트 시간대 날짜·시각 'YYYY-MM-DD HH:mm:ss' */
export function projectDateTime(at: Date | string | number, timeZone: string = projectTimeZone()): string {
  const d = at instanceof Date ? at : new Date(at);
  const p = Object.fromEntries(fmt(timeZone, true).formatToParts(d).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}:${p.second}`;
}

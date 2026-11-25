// 이미지 종류 표시 규칙. 실제 화면 캡처와 설명용 그림(모식도·합성)을 대체 텍스트 접두어로 구분한다.
// - 검사(evidence.ts): 접두어가 없으면 경고/오류
// - 화면(global.css): 접두어에 따라 '실제 화면 캡처' / '설명용 그림 — 실제 화면 아님' 라벨을 붙인다
// 이 값을 바꾸면 src/styles/global.css 의 img[alt^=…] 선택자도 같이 바꿔야 한다.

export const IMAGE_KINDS = {
  screenshot: { prefix: '스크린샷:', label: '스크린샷 — 실제 화면 캡처' },
  diagram: { prefix: '모식도:', label: '모식도 — 설명용 그림, 실제 화면 아님' },
} as const;
export type ImageKind = keyof typeof IMAGE_KINDS;
export const IMAGE_KIND_KEYS = Object.keys(IMAGE_KINDS) as [ImageKind, ...ImageKind[]];

/** 대체 텍스트에서 종류를 읽는다. 접두어가 없으면 null. */
export function imageKindOf(alt: string): ImageKind | null {
  const a = alt.trim();
  for (const [kind, meta] of Object.entries(IMAGE_KINDS)) if (a.startsWith(meta.prefix)) return kind as ImageKind;
  return null;
}

# 디자인 시스템 초안 (토큰·반응형·접근성)

- 상태: **초안.** 색 대비 값은 계산 추정치다. STEP 02에서 axe/Lighthouse 자동 검사와 수동 점검으로 확인한다.
- 원칙: 비슷한 UI를 화면마다 새로 만들지 않는다. 모든 컴포넌트는 아래 CSS 변수 토큰만 참조한다(Tailwind 테마가 같은 변수를 읽는다).

## 1. 색 토큰
| 토큰 | 라이트 | 다크 | 용도·대비(본문 배경 기준, 추정) |
|---|---|---|---|
| `--color-bg` | `#FFFFFF` | `#0F1115` | 페이지 배경 |
| `--color-surface` | `#F7F7F8` | `#171A21` | 카드·사이드바 |
| `--color-border` | `#E4E4E7` | `#2A2F3A` | 구분선 (장식용) |
| `--color-text` | `#18181B` | `#E7E9EE` | 본문 (약 17:1 / 15:1) |
| `--color-text-muted` | `#52525B` | `#A1A7B3` | 보조 텍스트 (약 7.7:1 / 7.8:1) |
| `--color-primary` | `#2453D6` | `#7CA2FF` | 링크·주요 버튼 (약 6.4:1 / 7.6:1) |
| `--color-focus` | `#2453D6` | `#7CA2FF` | 포커스 링 (3:1 이상) |
| `--color-success` | `#15803D` | `#4ADE80` | `official`, `passed` |
| `--color-info` | `#2453D6` | `#7CA2FF` | `integration` |
| `--color-warning` | `#A15C07` | `#FBBF24` | `experimental`, `not-run` |
| `--color-danger` | `#B91C1C` | `#F87171` | `unsupported`, `failed` |

**상태 표시 규칙:** 지원 상태(`official`/`integration`/`experimental`/`unsupported`)와 실습 상태(`not-run`/`passed`/`failed`/`blocked`)는 **색만으로 구분하지 않는다.** 아이콘, 한국어 텍스트, 영문 원어를 함께 표시한다. 예: `✓ 공식 지원 (official)`.

## 2. 테마
- 3상태: `system`(기본) / `light` / `dark`. 저장 키는 `localStorage['theme']`이고, 회원은 `profiles.preferences.theme`과 동기화한다.
- 깜박임 방지: `<head>`의 인라인 스크립트가 첫 페인트 전에 `data-theme`를 설정한다. `prefers-color-scheme` 변경을 실시간으로 반영한다.
- 코드 하이라이트: Shiki 이중 테마(라이트·다크)를 CSS 변수로 전환한다.

## 3. 타이포그래피
- 본문: Pretendard(SIL OFL 1.1로 알려짐, STEP 02 도입 시 라이선스 원문 재확인). 대체 글꼴은 `"Malgun Gothic", "Apple SD Gothic Neo", system-ui, sans-serif`.
- 코드: JetBrains Mono 또는 D2Coding(둘 다 OFL로 알려짐, 재확인 필요). 한글 주석 가독성을 POC에서 비교한다.
- 한국어 글꼴은 용량이 크므로 서브셋 woff2를 자체 호스팅하고 `font-display: swap`을 쓴다.
- 크기 단계(rem): `0.8125 / 0.875 / 1 / 1.125 / 1.25 / 1.5 / 1.875 / 2.25 / 3`. 줄 길이는 본문 최대 72ch로 한다.
- 한국어 줄바꿈: `word-break: keep-all`, `overflow-wrap: anywhere`(코드·URL).

## 4. 정보 밀도 3단계
`<html data-density="comfortable|balanced|compact">`. 기본값은 `balanced`다.

| 토큰 | 여유 (comfortable) | 균형 (balanced) | 밀집 (compact) |
|---|---|---|---|
| `--density-font` | 17px | 16px | 15px |
| `--density-leading` | 1.75 | 1.65 | 1.5 |
| `--density-space` (간격 배수) | 1.25 | 1 | 0.75 |
| 카드 목록 | 2열, 요약 3줄 | 3열, 요약 2줄 | 목록형 표, 요약 1줄 |
| 문서 상세 | 목차 접힘 | 목차 우측 고정 | 목차·메타 우측 고정, 여백 축소 |

밀집 모드에서도 클릭 대상은 최소 24×24px(WCAG 2.2 2.5.8)로 유지한다. 주요 버튼은 44px을 목표로 한다.

## 5. 간격·모양·모션
- 간격 기준 4px: `--space-1..12` = 4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 80, 96 × `--density-space`.
- 모서리: `--radius-sm 6px`, `--radius-md 10px`, `--radius-lg 16px`.
- 모션: `--motion-fast 120ms`, `--motion-base 200ms`, `--motion-slow 320ms`, easing은 `cubic-bezier(.2,.8,.2,1)`. `prefers-reduced-motion: reduce`이면 0ms로 하고 패럴랙스·자동 재생은 쓰지 않는다.

## 6. 반응형 기준
| 이름 | 최소 폭 | 레이아웃 |
|---|---|---|
| 소형 모바일 | 360px (검사 기준) | 1열, 하단 고정 없음, 검색은 전체 화면 대화상자 |
| 태블릿 | 768px | 2열 카드, 문서 목차는 접이식 |
| 데스크톱 | 1024px | 문서 3단(탐색 / 본문 / 목차) |
| 와이드 | 1280px | 본문 폭 고정, 여백 확장 |

## 7. 접근성 기본 규칙
- 랜드마크(`header`/`nav`/`main`/`aside`/`footer`), 건너뛰기 링크, 페이지마다 `h1` 하나, 제목 단계 건너뛰지 않기.
- 포커스 링: 2px 실선, 2px 오프셋, 3:1 이상. `:focus-visible`을 쓰고 마우스 포커스에서도 제거하지 않는다.
- 검색 단축키는 `Ctrl+K`를 쓴다. `/` 단일 키 단축키는 설정에서 끌 수 있게 한다(WCAG 2.1.4).
- 동적 결과(검색 수, 복사 완료, 저장 결과)는 `aria-live="polite"`로 알린다.
- 폼: 보이는 레이블, 오류 메시지는 필드와 `aria-describedby`로 연결, 오류 요약으로 포커스 이동.
- 코드 블록: 언어 표시, 복사 버튼 이름 '코드 복사', 가로 스크롤 영역은 키보드로 접근 가능.
- 이미지: 실제 스크린샷과 모식도를 캡션으로 구분(`실제 화면 — 캡처일` / `모식도`)하고 대체 텍스트를 넣는다.
- 200% 확대와 텍스트 간격 조정 시 내용이 잘리지 않아야 한다.

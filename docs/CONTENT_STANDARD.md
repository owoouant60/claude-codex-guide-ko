# 콘텐츠 품질·출처·작성·승인 표준 (128개 가이드 공통)

## 핵심 정의
- **planned:** 제목·학습 목표만 확정, 아직 문서 없음.
- **draft:** 본문 초안 존재, 출처/실행 미검증 가능. 공개 불가.
- **in_review:** 관리자 출처·정확성 검토 중. 공개 불가.
- **approved:** 관리자 승인 완료, 배포 대기. 공개 전 품질 게이트 확인.
- **published:** 승인 자료가 실제 배포되었고 검색·페이지·사이트맵 일치.
- **archived:** 오래된 자료 또는 기능 폐기 안내. 검색/탐색 노출 정책 별도.

## 기능 지원 분류
1. `official`: 특정 도구/버전에서 공식 자료로 뒷받침된 내장 기능.
2. `integration`: 외부 라이브러리/CLI/MCP/API 등 추가 설정으로 가능한 기능. 도구 자체 기본 기능으로 표현 금지.
3. `experimental`: 실험적 프로젝트·베타·확인되지 않은 운영 제약. 안정성/실습 미검증 명시.
4. `unsupported`: 현재 불가/근거 없음. 막연한 성공 표현 금지.

**기능 버전**과 **가이드 검증 날짜**를 혼동하지 않는다. 특정 도구에 고정 버전이 불가능하면 '최근 공식 문서 확인 기준'과 확인일을 적고 버전 미지정 사유를 기록한다.

## 모든 글의 frontmatter 필드 (스키마 구현 필수)
```yaml
id: SW-001
slug: portfolio-site
category: software
level: beginner                 # beginner | intermediate | advanced | expert
project_title: '웹 포트폴리오 완성하기'
summary: '완성 결과와 대상 독자 설명'
tools: ['claude-code', 'codex']
tool_support:                   # 도구별 지원·연동·실험 여부를 개별 기록
  claude-code: integration
  codex: integration
supported_os: ['windows']
prerequisites: ['Git 기본']
duration_estimate: '실습 시간 추정임을 밝힐 것'
paid_requirements: false
external_dependencies: []
applicability: '도구 및 라이브러리의 정확한 버전/환경'
source_urls:
  - 'https://official.example.invalid' # 실제 작성 시 검증된 URL만 삽입
source_checked_at: null           # 실제 점검하기 전 날짜 조작 금지
content_updated_at: null
hands_on_test_status: 'not-run'    # not-run | passed | failed | blocked — '공통 실습'(도구 없이 직접 실행한 스크립트·명령) 결과
hands_on_test_evidence: []        # 실행 로그/테스트 시나리오/증거 링크
hands_on_by_tool:                 # (선택, 2026-11-25 추가) 도구별 실습 상태. 값은 위와 같은 4가지
  common: 'not-run'               #   공통 실습. 생략하면 hands_on_test_status를 쓴다
  claude-code: 'not-run'          #   Claude Code 절차를 그 도구로 실제 실행한 결과
  codex: 'not-run'                #   Codex 절차를 그 도구로 실제 실행한 결과
editorial_status: 'planned'       # planned | draft | in_review | approved | published | archived
approved_by: null
approved_at: null
changelog: []
license_notes: []
related_guides: []
```
주의: 예제 URL·날짜를 그대로 공개 금지. 프로덕션 스키마에서 상태 제약과 필수 조건을 타입/Zod 등으로 자동 검증한다.

**실습 상태 기록 규칙 (`hands_on_by_tool`, 선택 필드):**
- `hands_on_test_status`는 공통 실습 결과다. Claude Code·Codex 절차를 그 도구로 실행하지 않았다면 그 도구는 `not-run`(또는 계정·환경이 없어 못 하면 `blocked`)이다.
- `hands_on_by_tool`이 있으면 가이드 화면이 '공통 실습 / Claude Code 절차 / Codex 절차' 배지를 따로 보여 준다. 적지 않은 도구는 `not-run`으로 표시된다.
- 없으면 화면은 실습 배지를 '공통 실습'으로 표시하고 "도구별 결과는 따로 기록되지 않음"을 밝힌다.
- `tools`에 없는 도구는 적을 수 없다. 어느 값이든 `passed`·`failed`이면 `hands_on_test_evidence`에 확인 가능한 증거(있는 파일 경로 또는 https URL)가 필요하다.

## 개별 본문 목차 (프로젝트 중심)
1. 30초 요약: 완성할 결과물, 대상 독자, 도구 지원 상태, 전제 조건.
2. 실제 완성 사례/최종 산출물: 텍스트·스크린샷·데모 링크(실존 검증).
3. 문제 정의/성공 기준: 무엇이 해결되는가, 하지 못하는 작업은?
4. 작업 흐름도/원리: 입력→에이전트→외부 연동→검증 경로.
5. Windows 기준 환경 구성: 설치·버전·계정·권한·요금, macOS/Linux 차이 링크.
6. Claude Code 절차: 도구별 별도 실제 명령/요청문/설정과 기대 결과.
7. Codex 절차: 별도 실제 명령/요청문/설정과 기대 결과.
8. 단계별 실습(입문→중급→고급/전문가 확장): 따라 할 수 있는 명령·코드, 변경 파일, 사전 백업, 체크리스트.
9. 실행 결과 검증: 확인 방법/성공·실패 기준/테스트 환경/실행 증거.
10. 실무 변형 2~3개와 최적화: 규모·비용·보안·성능.
11. 흔한 오류/해결법: 증상, 진단, 해결, 재현 여부.
12. Claude Code vs Codex 차이: 근거 있는 차이만. 모르면 '검증 필요'.
13. 안전·개인정보·라이선스·외부 서비스 이용 제약.
14. 참고 출처(제목/URL/확인일), 적용 버전, 변경 이력, 관련 문서.

## 공개 최소 완성 기준
- 같은 제목/조금 다른 표현을 반복해 문서 수를 채우지 않는다. 고유 결과물·목표·시나리오.
- 제목·본문·메타데이터·UI와 실제 예제 파일이 일치한다.
- 각 주요 기술 주장에 적절한 실제 출처를 연결한다. 공식 지원 주장에 커뮤니티 글만 인용 금지.
- 적어도 하나의 출처는 관리자가 열어 핵심 사실을 확인했음을 기록하고, 공식 출처 우선.
- 외부 문서 대량 복사 금지. 원문을 요약하고 개별 실습/비교·설명은 독자적으로 작성.
- 실행되지 않은 코드도 **실행 미검증**으로 공개할 수는 있으나, 근거 없는 기능/설정·명령은 허용하지 않는다. 실패한 절차를 정답처럼 노출 금지.
- 실제 스크린샷은 캡처 경로·제작 시점·권한을 확인한다. 합성/모식도는 분명히 구분 표기.
- GitHub 실습 프로젝트는 링크 존재, 버전, 라이선스와 안전성 확인. 미제공이면 다운로드 버튼 비활성 및 명시.
- 독자가 그대로 복사할 수 있는 프롬프트에는 배경/목표/제약/출력 형식/검증 절차를 포함하고 도구별 맞춤판 제공.
- 출처 끊김/버전 불일치/베타 종료/보안 문제 발견 시 검토 필요로 자동 표시하고 관리자 재승인 전 수정을 차단.

## 업데이트 관리
매주 1회 소스 목록 변경 감지. 변경된 문서 제목/URL/해시/변경 설명/최종 확인일 기록. 검토 대기 상태를 생성하지만 **외부 문서 내용을 자동으로 사실로 간주하지 않는다**. 출처 원문 비교 및 관리자 승인 후 배포. 중대한 보안 변경은 우선 검토. 변경 내역은 글별로 사람이 이해할 수 있게 요약한다.

## 단계별 콘텐츠 생산
- `docs/CONTENT_BACKLOG.md`의 8개 분야에서 매 사이클 각각 한 문서씩 선택.
- 첫 사이클은 카테고리별 대표 가이드 8개를 고품질로 완성하여 UI/스키마 검증.
- 이후 분야별 2개씩 작성하는 반복 라운드를 사용하되 각 문서의 검증 상태를 독립 관리.
- 대량 생성은 가능하지만 전수 승인/출처 검증을 자동으로 가정하지 않는다.
- 작성 자동화가 출처를 확인할 수 없다면 **보류**로 처리하고 조작된 인용을 만들지 않는다.

## 부록 A. 용어 사전 항목 형식 (비전공자 지원, 2026-11-29 사용자 결정 '그렇게 진행')
용어 사전은 가이드와 따로 쓰는 짧은 항목이다. 화면 `/glossary/`에 가나다·분야별로 모이고, **가이드 본문에서 그 용어가 처음 나오는 곳 한 번**에 점선 밑줄과 쉬운 설명(팝오버)으로 자동으로 붙는다(빌드 때 처리 — 가이드 원문은 바뀌지 않으므로 승인된 내용 판도 그대로). 가이드 '선행 지식'도 이 사전과 자동으로 연결된다.

- 위치: `src/content/glossary/<id>.md` — 파일 하나에 용어 하나, 파일 이름 = `id`.
- 스키마(빌드가 강제): `src/lib/glossary.ts`. 항목 사이 규칙(표기 중복, 관련 가이드 실재)은 `npm run check:content`가 검사한다.

| 필드 | 필수 | 형식·규칙 |
|---|---|---|
| `id` | 예 | 영문 소문자·숫자·하이픈(예: `environment-variable`). 화면의 고정 앵커 `/glossary/#id` — 한번 정하면 바꾸지 않는다 |
| `term` | 예 | 대표 표기, 40자까지(예: `'환경 변수'`). 가나다 정렬 기준 |
| `aliases` | 아니오 | 본문에서 같은 뜻으로 잡을 다른 표기, 10개·각 60자까지(원어·약어 — 예: `['environment variable', 'env']`). 한 항목 안에서도, 다른 항목과도 겹치면 안 된다(대소문자·공백 무시) |
| `plain` | 예 | **비전공자용 쉬운 설명 1~3문장, 10~250자.** 전문 용어를 다른 전문 용어로 풀지 않는다. 팝오버에 그대로 보인다 |
| `example` | 아니오 | 한 줄 예, 150자까지 |
| `category` | 아니오 | 분야 묶음: `common`(공통, 기본) 또는 가이드 분야 키(`software`·`automation`·`data`·`ai`·`engineering`·`infra`·`advanced`·`creative`) |
| `related_guides` | 아니오 | 함께 읽을 가이드 ID(예: `['IN-002']`) — 실제 있는 ID여야 한다 |
| `sources` | 아니오 | 정확한 정의가 필요한 기술 용어만, `https` 주소. 일상어 풀이에는 두지 않는다 |
| `updated_at` | 예 | 마지막으로 고친 날(YYYY-MM-DD) |
| 본문 | 아니오 | 더 읽을 설명(마크다운). 용어 사전 화면에서만 보인다 |

예(`src/content/glossary/environment-variable.md`):
```md
---
id: environment-variable
term: '환경 변수'
aliases: ['environment variable', 'env']
plain: '프로그램이 실행될 때 바깥에서 건네받는 설정값입니다. 비밀번호 같은 값을 코드에 적지 않고 따로 둘 때 씁니다.'
example: 'API 키를 환경 변수 OPENAI_API_KEY에 넣어 둔다.'
category: 'common'
related_guides: ['IN-002']
sources: ['https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_environment_variables']
updated_at: 2026-11-29
---
```
- 자동 설명이 붙는 곳: 가이드 본문의 일반 문장(제목·코드·링크·표 머리 안은 건너뜀). 짧은 별칭(예: `env`)은 다른 낱말 속에 묻힌 경우 잡지 않는다(영문은 낱말 경계 기준).
- 용어 사전 항목은 가이드 승인과 따로 관리한다(가이드 내용 판에 들지 않음). 다만 팝오버에 보이는 설명이므로 사실 확인과 검토는 가이드와 같은 기준으로 한다.

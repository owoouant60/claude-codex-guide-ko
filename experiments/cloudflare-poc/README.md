# ADR-003 로컬 POC (Cloudflare 무료 스택)

운영 사이트와 분리된 실험 폴더다. 루트의 lint·타입 검사·빌드·테스트 대상이 아니고(`eslint.config.js`·`tsconfig.json`에서 제외), 운영 빌드에 영향을 주지 않는다.
Cloudflare 계정 없이 로컬(`wrangler dev` = workerd + miniflare D1)에서만 돈다. 배포 설정이 아니다.

```powershell
cd experiments/cloudflare-poc
npm install
npm run build
node poc-test.mjs
```

확인 내용과 결과는 `docs/ADR-003-cloudflare-full-stack.md` §7, 결과 파일 `poc-result.json`(커밋본: `docs/evidence/adr-003/poc-result.json`).
`npm install`은 `workerd`·`esbuild`의 설치 스크립트를 실행하지 않아도 동작했다(플랫폼별 바이너리가 선택 의존성으로 설치됨).

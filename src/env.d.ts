// 빌드가 정하는 값(astro.config.mjs vite.define).
interface ImportMetaEnv {
  /** 서버 기능(Worker /api/* — 로그인·동기화·관리자)이 든 빌드인가. 정적 빌드(npm run build·build:deploy)는 false */
  readonly HAS_SERVER: boolean;
}

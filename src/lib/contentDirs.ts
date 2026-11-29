// 콘텐츠 폴더(가이드·용어 사전). content.config.ts·astro.config.mjs·검사 스크립트가 같은 규칙을 쓴다.
// 주의: Node가 이 파일을 타입 제거 방식으로 직접 실행한다 — 지울 수 있는 TS 문법만 쓴다.
import { dirname, join } from 'node:path';

type Env = Record<string, string | undefined>;

/** 가이드 폴더: GUIDES_DIR(시험 픽스처 등), 기본 src/content/guides */
export const guidesDirOf = (env: Env = process.env): string => env.GUIDES_DIR || './src/content/guides';

/** 용어 사전 폴더: GLOSSARY_DIR, 없으면 GUIDES_DIR 옆의 glossary(tests/fixtures/guides → tests/fixtures/glossary), 기본 src/content/glossary */
export const glossaryDirOf = (env: Env = process.env): string =>
  env.GLOSSARY_DIR || (env.GUIDES_DIR ? join(dirname(env.GUIDES_DIR), 'glossary').replace(/\\/g, '/') : './src/content/glossary');

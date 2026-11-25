// 빌드 산출물 비밀 키 검사(검토 H-1). verify-build가 쓰고, 단위 테스트가 가짜 키로 음성 검사를 한다.
// - 접두어가 정해진 키: Supabase secret, GitHub 토큰(ghp_·gho_·ghs_·ghu_·ghr_·github_pat_), LLM API 키, 개인 키
// - 인코딩된 JWT(eyJ…): 내용(payload)을 풀어 role이 service_role이면 실패. 공개용 anon 키는 통과
// - 검사 대상: 확장자 목록이 아니라 '바이너리(이미지·글꼴·wasm 등)를 뺀 모든 파일'. 확장자 없는 _headers·_redirects 포함.
//   gzip으로 압축된 파일(Pagefind 조각 등)은 풀어서 검사한다.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { gunzipSync } from 'node:zlib';

export const SECRET_PATTERNS = [
  [/sb_secret_[A-Za-z0-9_-]{10,}/, 'Supabase secret 키'],
  [/"role"\s*:\s*"service_role"/, 'service_role JWT 내용(디코딩된 형태)'],
  [/\bgh[opsur]_[A-Za-z0-9]{36,}/, 'GitHub 토큰(ghp_·gho_·ghs_·ghu_·ghr_)'],
  [/\bgithub_pat_[A-Za-z0-9_]{30,}/, 'GitHub fine-grained 토큰'],
  [/\bsk-(proj-)?[A-Za-z0-9_-]{32,}/, 'LLM API 키 형태'],
  [/-----BEGIN [A-Z ]*PRIVATE KEY-----/, '개인 키'],
];

const JWT = /\beyJ[\w-]{10,}\.(eyJ[\w-]{10,})\.[\w-]{10,}/g;

/** JWT payload(base64url)를 풀어 객체로. 실패하면 null */
export function decodeJwtPayload(part) {
  try {
    const json = Buffer.from(part.replace(/-/g, '+').replace(/_/g, '/'), 'base64').toString('utf8');
    const v = JSON.parse(json);
    return v && typeof v === 'object' ? v : null;
  } catch {
    return null;
  }
}

/** 텍스트에서 비밀 키 의심 항목 이름 목록 */
export function findSecrets(text) {
  const out = [];
  for (const [re, name] of SECRET_PATTERNS) if (re.test(text)) out.push(name);
  for (const m of text.matchAll(JWT)) {
    const payload = decodeJwtPayload(m[1]);
    if (payload?.role === 'service_role') {
      out.push('Supabase service_role JWT(인코딩된 키)');
      break;
    }
  }
  return out;
}

const BINARY_EXT = new Set(['.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif', '.ico', '.bmp', '.woff', '.woff2', '.ttf', '.otf', '.eot', '.wasm', '.mp4', '.webm', '.mp3', '.ogg', '.pdf', '.zip']);

/** 파일 내용을 검사용 텍스트로. 바이너리면 null */
export function fileText(path) {
  if (BINARY_EXT.has(extname(path).toLowerCase())) return null;
  let buf = readFileSync(path);
  if (buf[0] === 0x1f && buf[1] === 0x8b) {
    try {
      buf = gunzipSync(buf);
    } catch {
      return null;
    }
  }
  // NUL 바이트가 있으면 바이너리(압축 푼 wasm·색인 등)로 본다
  if (buf.subarray(0, 8192).includes(0)) return null;
  return buf.toString('utf8');
}

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

/** @returns {{ scanned: number, skipped: number, findings: { file: string, names: string[] }[] }} */
export function scanDir(dir) {
  let scanned = 0;
  let skipped = 0;
  const findings = [];
  for (const f of walk(dir)) {
    const t = fileText(f);
    if (t === null) {
      skipped += 1;
      continue;
    }
    scanned += 1;
    const names = findSecrets(t);
    if (names.length) findings.push({ file: f, names });
  }
  return { scanned, skipped, findings };
}

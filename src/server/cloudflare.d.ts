// Worker 빌드에서만 쓰는 모듈의 최소 타입(전체 @cloudflare/workers-types를 들이지 않기 위해).
declare module 'cloudflare:workers' {
  export const env: Record<string, unknown>;
}

// D1 바인딩의 최소 타입(쓰는 메서드만). https://developers.cloudflare.com/d1/worker-api/
export interface D1Result<T = Record<string, unknown>> {
  results: T[];
  success: boolean;
  /** size_after: 이 쿼리 뒤 데이터베이스 크기(바이트) — https://developers.cloudflare.com/d1/worker-api/return-object/ */
  meta?: { changes?: number; rows_read?: number; rows_written?: number; size_after?: number };
}
export interface D1PreparedStatement {
  bind(...values: unknown[]): D1PreparedStatement;
  first<T = Record<string, unknown>>(): Promise<T | null>;
  all<T = Record<string, unknown>>(): Promise<D1Result<T>>;
  run(): Promise<D1Result>;
}
export interface D1Database {
  prepare(query: string): D1PreparedStatement;
  batch(statements: D1PreparedStatement[]): Promise<D1Result[]>;
}

r"""STL 메시 유효성 검사·간단 수리 도구 — Python 표준 라이브러리만 (가이드 EN-007 실습 자료, MIT — docs/practice/LICENSE).

    python stlcheck.py <파일.stl> [--weld 허용오차] [--json 결과.json] [--fix 고친.stl]

1. 형식 판별: 크기가 84 + 50 × (헤더 뒤 삼각형 수)와 같으면 바이너리, 아니면 'solid'로 시작하는 ASCII로 읽는다.
   바이너리 헤더 80바이트는 주석 칸이라 'solid'로 시작할 수도 있어서, 앞 글자만으로는 판별하지 않는다.
2. 꼭짓점 용접: STL은 삼각형마다 꼭짓점 좌표를 따로 적는다(바이너리는 32비트 부동소수점 — 좌표 30 근처의 간격이 약 1.9e-6).
   좌표 차이가 각 축 모두 허용 오차 이하인 점을 하나로 묶는다. 기본 허용 오차는 경계 상자 대각선 × 1e-6.
   격자에 반올림만 하면 칸 경계 양쪽의 가까운 두 점이 갈라지므로, 이웃한 칸(3×3×3)까지 찾아본다.
3. 검사: 유한하지 않은 좌표 · 퇴화(넓이 0) · 중복 삼각형 · 열린 모서리(한 면만 씀 = 구멍, 꼭짓점-꼭짓점 규칙 위반) ·
   비다양체 모서리(세 면 이상) · 방향 불일치(이웃 면이 같은 방향으로 모서리를 씀) · 저장된 법선이 감김(오른손 규칙)과 반대 ·
   닫힌 메시의 부호 있는 부피가 음수(안팎 뒤집힘). 정보: 단위 법선이 아님 · 0 법선 · 속성 바이트가 0이 아님 ·
   양수 팔분공간 밖 좌표(원래 명세 규칙) · 단위 정보 없음.
4. --fix: 퇴화·중복 삼각형을 빼고, 이웃끼리 방향을 맞추고, 닫힌 덩어리의 부피가 음수면 뒤집고, 법선을 감김으로 다시 계산해
   바이너리 STL로 쓴다(헤더는 'solid'로 시작하지 않게). 구멍 메우기·비다양체 정리는 하지 않는다.

종료 코드: 0 문제 없음, 1 문제 있음, 2 입력·형식 오류.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from collections import defaultdict, deque
from pathlib import Path

Vec = tuple[float, float, float]
REC = struct.Struct("<12fH")  # 법선 3 + 꼭짓점 3×3 (REAL32, 리틀 엔디언) + 속성 바이트 수(UINT16) = 50바이트


class FormatError(Exception):
    pass


def sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a: Vec) -> float:
    return math.sqrt(dot(a, a))


class Welder:
    """허용 오차(각 축 차이의 최댓값) 안의 꼭짓점을 같은 번호로 묶는다. tol = 0이면 좌표가 정확히 같을 때만."""

    def __init__(self, tol: float) -> None:
        self.tol, self.cells, self.pts, self.exact = tol, defaultdict(list), [], {}

    def id(self, v: Vec) -> int:
        if self.tol <= 0:
            return self.exact.setdefault(v, len(self.exact))
        cell = tuple(math.floor(c / self.tol) for c in v)
        for dx in (-1, 0, 1):  # 칸 경계 양쪽의 가까운 점도 찾도록 이웃 칸까지
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for i in self.cells.get((cell[0] + dx, cell[1] + dy, cell[2] + dz), ()):
                        p = self.pts[i]
                        if max(abs(p[0] - v[0]), abs(p[1] - v[1]), abs(p[2] - v[2])) <= self.tol:
                            return i
        self.pts.append(v)
        self.cells[cell].append(len(self.pts) - 1)
        return len(self.pts) - 1

    def __len__(self) -> int:
        return len(self.exact) if self.tol <= 0 else len(self.pts)


def bbox(faces) -> tuple[Vec, Vec, float]:
    pts = [v for _, vs, _ in faces for v in vs]
    if not pts:
        return (0.0,) * 3, (0.0,) * 3, 1.0
    lo = tuple(min(v[k] for v in pts) for k in range(3))
    hi = tuple(max(v[k] for v in pts) for k in range(3))
    return lo, hi, norm(sub(hi, lo)) or 1.0


def finite_faces(faces):
    return [f for f in faces if all(math.isfinite(c) for v in (f[0], *f[1]) for c in v)]


# --- 읽기 -------------------------------------------------------------------------------------
def read_stl(data: bytes) -> tuple[str, list[tuple[Vec, tuple[Vec, Vec, Vec], int]]]:
    """('binary' | 'ascii', [(저장된 법선, (v0, v1, v2), 속성 바이트 수)])"""
    if len(data) >= 84:
        (count,) = struct.unpack_from("<I", data, 80)
        if len(data) == 84 + 50 * count:
            faces = []
            for rec in REC.iter_unpack(data[84:]):
                faces.append(((rec[0], rec[1], rec[2]), (rec[3:6], rec[6:9], rec[9:12]), rec[12]))
            return "binary", faces
    if data.lstrip()[:5].lower() == b"solid":
        return "ascii", read_ascii(data)
    if len(data) >= 84:
        (count,) = struct.unpack_from("<I", data, 80)
        raise FormatError(f"바이너리로 보면 삼각형 {count}개 → {84 + 50 * count}바이트여야 하는데 {len(data)}바이트, "
                          "ASCII('solid'로 시작)도 아님")
    raise FormatError(f"{len(data)}바이트 — 바이너리 STL(최소 84바이트)도 ASCII STL도 아님")


def read_ascii(data: bytes) -> list[tuple[Vec, tuple[Vec, Vec, Vec], int]]:
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as e:
        raise FormatError(f"ASCII STL에 ASCII가 아닌 바이트(위치 {e.start})") from None
    lines = iter([(no, ln.split()) for no, ln in enumerate(text.splitlines(), 1) if ln.strip()])
    next(lines)  # 첫 줄: solid <이름>

    def expect(key: list[str], n: int = 0) -> tuple:
        """다음 줄이 key(+ 숫자 n개)인지 확인하고 숫자를 돌려준다."""
        try:
            no, words = next(lines)
        except StopIteration:
            raise FormatError(f"'{' '.join(key)}' 줄이 와야 하는데 파일이 끝남") from None
        if [w.lower() for w in words[:len(key)]] != key or len(words) != len(key) + n:
            raise FormatError(f"{no}번째 줄: '{' '.join(key)}{' x y z' if n else ''}'가 와야 함: {' '.join(words)!r}")
        try:
            return tuple(float(w) for w in words[len(key):])
        except ValueError:
            raise FormatError(f"{no}번째 줄: 숫자가 아님: {' '.join(words)!r}") from None

    faces = []
    while True:
        try:
            no, words = next(lines)
        except StopIteration:
            raise FormatError("'endsolid'가 없음") from None
        if words[0].lower() == "endsolid":
            return faces
        if [w.lower() for w in words[:2]] != ["facet", "normal"] or len(words) != 5:
            raise FormatError(f"{no}번째 줄: 'facet normal nx ny nz' 또는 'endsolid'가 와야 함: {' '.join(words)!r}")
        try:
            normal = tuple(float(w) for w in words[2:])
        except ValueError:
            raise FormatError(f"{no}번째 줄: 숫자가 아님: {' '.join(words)!r}") from None
        expect(["outer", "loop"])
        vs = tuple(expect(["vertex"], 3) for _ in range(3))
        expect(["endloop"])
        expect(["endfacet"])
        faces.append((normal, vs, 0))


# --- 검사 -------------------------------------------------------------------------------------
def analyze(faces, weld: float | None = None) -> dict:
    finite = finite_faces(faces)
    coords = [c for _, vs, _ in finite for v in vs for c in v]
    lo, hi, diag = bbox(finite)
    tol = diag * 1e-6 if weld is None else weld
    ids = Welder(tol)
    vid = ids.id

    tris, normals_bad, unit_off, zero_normal, degenerate, dup, seen = [], [], 0, 0, [], [], {}
    for idx, (n, vs, _) in enumerate(finite):
        a, b, c = (vid(v) for v in vs)
        area2 = norm(cross(sub(vs[1], vs[0]), sub(vs[2], vs[0])))
        if len({a, b, c}) < 3 or area2 <= (diag * 1e-9) ** 2:
            degenerate.append(idx)
            continue
        key = tuple(sorted((a, b, c)))
        if key in seen:
            dup.append(idx)
            continue
        seen[key] = idx
        tris.append((idx, (a, b, c), vs))
        computed = cross(sub(vs[1], vs[0]), sub(vs[2], vs[0]))
        ln = norm(n)
        if ln == 0:
            zero_normal += 1
        else:
            if abs(ln - 1) > 1e-3:
                unit_off += 1
            if dot(n, computed) < 0:
                normals_bad.append(idx)

    edges: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)  # 무방향 모서리 → [(면, +1/-1)]
    for t, (_, (a, b, c), _) in enumerate(tris):
        for u, v in ((a, b), (b, c), (c, a)):
            edges[(min(u, v), max(u, v))].append((t, 1 if u < v else -1))
    boundary = [e for e, use in edges.items() if len(use) == 1]
    nonmanifold = [e for e, use in edges.items() if len(use) > 2]
    flipped = [e for e, use in edges.items() if len(use) == 2 and use[0][1] == use[1][1]]
    closed = bool(tris) and not boundary and not nonmanifold
    volume = sum(dot(vs[0], cross(vs[1], vs[2])) for _, _, vs in tris) / 6.0
    problems = []
    if len(finite) < len(faces):
        problems.append(f"유한하지 않은 좌표(NaN·무한대)가 든 삼각형 {len(faces) - len(finite)}개")
    if degenerate:
        problems.append(f"퇴화 삼각형(넓이 0) {len(degenerate)}개")
    if dup:
        problems.append(f"중복 삼각형 {len(dup)}개")
    if boundary:
        problems.append(f"열린 모서리 {len(boundary)}개(구멍 또는 꼭짓점-꼭짓점 규칙 위반) — 물이 새는(watertight 아님) 메시")
    if nonmanifold:
        problems.append(f"비다양체 모서리 {len(nonmanifold)}개(세 면 이상이 공유)")
    if flipped:
        problems.append(f"방향 불일치 모서리 {len(flipped)}개(이웃 면의 감김이 반대)")
    if normals_bad:
        problems.append(f"저장된 법선이 감김(오른손 규칙)과 반대인 삼각형 {len(normals_bad)}개")
    if closed and not flipped and volume < 0:
        problems.append(f"부호 있는 부피가 음수({volume:g}) — 모든 면이 안쪽을 향함(안팎 뒤집힘)")
    info = []
    if zero_normal:
        info.append(f"법선이 (0,0,0)인 삼각형 {zero_normal}개(감김으로 계산해 쓰면 됨)")
    if unit_off:
        info.append(f"길이가 1이 아닌 법선 {unit_off}개")
    attr = sum(1 for f in faces if f[2])
    if attr:
        info.append(f"속성 바이트 수가 0이 아닌 삼각형 {attr}개(색 등 비표준 사용 가능 — 어떤 규칙인지 자동으로 알 수 없음)")
    if coords and min(coords) <= 0:
        info.append("0 이하 좌표가 있음(원래 명세의 '양수 팔분공간' 규칙과 다름)")
    return {"faces": len(faces), "used": len(tris), "vertices": len(ids), "edges": len(edges),
            "boundary_edges": len(boundary), "nonmanifold_edges": len(nonmanifold), "flipped_edges": len(flipped),
            "normal_mismatch": len(normals_bad), "degenerate": len(degenerate), "duplicates": len(dup),
            "nonfinite": len(faces) - len(finite), "closed": closed, "volume": volume, "weld": tol,
            "bbox": [list(lo), list(hi)], "problems": problems, "info": info}


# --- 고치기 -----------------------------------------------------------------------------------
def fix(faces, weld: float | None = None) -> list[tuple[Vec, Vec, Vec]]:
    finite = finite_faces(faces)
    _, _, diag = bbox(finite)
    vid = Welder(diag * 1e-6 if weld is None else weld).id
    tris, seen = [], set()
    for _, vs, _ in finite:
        idx = tuple(vid(v) for v in vs)
        area2 = norm(cross(sub(vs[1], vs[0]), sub(vs[2], vs[0])))
        if len(set(idx)) < 3 or area2 <= (diag * 1e-9) ** 2 or tuple(sorted(idx)) in seen:
            continue
        seen.add(tuple(sorted(idx)))
        tris.append([idx, list(vs)])
    edges = defaultdict(list)
    for t, (idx, _) in enumerate(tris):
        for k in range(3):
            u, v = idx[k], idx[(k + 1) % 3]
            edges[(min(u, v), max(u, v))].append(t)
    def directed(t):
        idx = tris[t][0]
        return {(idx[k], idx[(k + 1) % 3]) for k in range(3)}
    def flip(t):
        idx, vs = tris[t]
        tris[t] = [(idx[0], idx[2], idx[1]), [vs[0], vs[2], vs[1]]]
    done = [False] * len(tris)
    for start in range(len(tris)):  # 덩어리(연결 요소)마다 너비 우선으로 이웃과 방향을 맞춘다
        if done[start]:
            continue
        done[start], comp, q = True, [start], deque([start])
        while q:
            t = q.popleft()
            for u, v in directed(t):
                use = edges[(min(u, v), max(u, v))]
                if len(use) != 2:
                    continue
                o = use[0] if use[1] == t else use[1]
                if done[o]:
                    continue
                if (u, v) in directed(o):  # 같은 방향으로 쓰면 이웃을 뒤집는다
                    flip(o)
                done[o] = True
                comp.append(o)
                q.append(o)
        closed = all(len(edges[(min(u, v), max(u, v))]) == 2 for t in comp for u, v in directed(t))
        vol = sum(dot(tris[t][1][0], cross(tris[t][1][1], tris[t][1][2])) for t in comp) / 6.0
        if closed and vol < 0:  # 닫힌 덩어리가 안쪽을 향하면 통째로 뒤집는다
            for t in comp:
                flip(t)
    return [tuple(vs) for _, vs in tris]


def write_binary(path: Path, tris: list[tuple[Vec, Vec, Vec]], header: bytes = b"stlcheck fixed") -> None:
    out = bytearray(header.ljust(80, b" ")[:80])
    out += struct.pack("<I", len(tris))
    for v0, v1, v2 in tris:
        n = cross(sub(v1, v0), sub(v2, v0))
        ln = norm(n) or 1.0
        out += REC.pack(n[0] / ln, n[1] / ln, n[2] / ln, *v0, *v1, *v2, 0)
    path.write_bytes(bytes(out))


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="STL 메시 유효성 검사")
    ap.add_argument("stl", type=Path)
    ap.add_argument("--weld", type=float, default=None,
                    help="같은 꼭짓점으로 볼 허용 오차(STL 좌표 단위). 기본: 경계 상자 대각선 × 1e-6, 0이면 정확히 같을 때만")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--fix", type=Path, help="고친 메시를 쓸 바이너리 STL 경로")
    a = ap.parse_args(argv)
    try:
        if a.weld is not None and a.weld < 0:
            raise FormatError("--weld는 0 이상")
        kind, faces = read_stl(a.stl.read_bytes())
    except (FormatError, OSError) as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    rep = analyze(faces, a.weld)
    (x0, y0, z0), (x1, y1, z1) = rep["bbox"]
    how = "자동: 대각선 × 1e-6" if a.weld is None else "--weld"
    print(f"{a.stl.name}: {kind} · 삼각형 {rep['faces']}개 · 꼭짓점 {rep['vertices']}개(용접 허용 오차 {rep['weld']:.3g}, {how}) · "
          f"모서리 {rep['edges']}개")
    print(f"  크기 {x1 - x0:g} × {y1 - y0:g} × {z1 - z0:g}(STL에는 단위 정보가 없음) · "
          f"닫힘 {rep['closed']} · 부호 있는 부피 {rep['volume']:g}")
    for p in rep["problems"]:
        print(f"  문제: {p}")
    for i in rep["info"]:
        print(f"  정보: {i}")
    if not rep["problems"]:
        print("  판정: 문제 없음")
    if a.json:
        a.json.write_text(json.dumps({"kind": kind, **rep}, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.fix:
        tris = fix(faces, a.weld)
        write_binary(a.fix, tris)
        after = analyze(read_stl(a.fix.read_bytes())[1], a.weld)
        print(f"  고친 파일 {a.fix.name}: 삼각형 {len(tris)}개 · 남은 문제 {len(after['problems'])}개"
              + "".join(f"\n    남은 문제: {p}" for p in after["problems"]))
    return 1 if rep["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())

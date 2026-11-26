"""EN-007 실습용 STL 만들기 (MIT — docs/practice/LICENSE). 모든 메시는 코드로 만든 가상의 예제다.

    python make_meshes.py <폴더>

정상: cube_ascii.stl · cube_binary.stl(한 변 20, 좌표 10~30 — 양수 팔분공간) · sphere.stl(반지름 10, 삼각형 약 2만 개) ·
     hollow_cube.stl(속 빈 정육면체: 바깥 껍질은 바깥, 안쪽 껍질(15~25)은 빈 공간 쪽을 향함 — 부피 7000)
함정: binary_solid_header.stl(바이너리인데 헤더가 'solid'로 시작) · hole.stl · flipped_face.stl · inside_out.stl ·
     bad_normals.stl · nonmanifold.stl · tjunction.stl · near_weld.stl · degenerate.stl · near_collinear.stl ·
     duplicate.stl · nan.stl · attr.stl · origin_cube.stl(좌표 0 포함) · hollow_wrong.stl(안쪽 껍질이 바깥을 향함) ·
     two_shells_one_inverted.stl · corner_touch.stl(꼭짓점 하나로만 맞닿음) · empty_binary.stl · empty_ascii.stl ·
     two_solids.stl · broken_ascii.stl · truncated.stl
"""
from __future__ import annotations

import math
import struct
import sys
from pathlib import Path

from stlcheck import REC, cross, dot, sub

Tri = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]


def unit(v):
    ln = math.sqrt(dot(v, v)) or 1.0
    return (v[0] / ln, v[1] / ln, v[2] / ln)


def cube(lo: float = 10.0, size: float = 20.0) -> list[Tri]:
    """바깥에서 볼 때 반시계(오른손 규칙)로 감긴 정육면체 삼각형 12개."""
    hi = lo + size
    c = (lo + hi) / 2
    tris = []
    for axis in range(3):
        for side in (lo, hi):
            u, w = [k for k in range(3) if k != axis]
            corners = []
            for a, b in ((lo, lo), (hi, lo), (hi, hi), (lo, hi)):
                p = [0.0, 0.0, 0.0]
                p[axis], p[u], p[w] = side, a, b
                corners.append(tuple(p))
            out = [0.0, 0.0, 0.0]
            out[axis] = 1.0 if side > c else -1.0
            for t in ((corners[0], corners[1], corners[2]), (corners[0], corners[2], corners[3])):
                if dot(cross(sub(t[1], t[0]), sub(t[2], t[0])), tuple(out)) < 0:
                    t = (t[0], t[2], t[1])
                tris.append(t)
    return tris


def sphere(r: float = 10.0, rings: int = 100, segs: int = 100, center=(20.0, 20.0, 20.0)) -> list[Tri]:
    def p(i, j):
        th, ph = math.pi * i / rings, 2 * math.pi * j / segs
        return (center[0] + r * math.sin(th) * math.cos(ph), center[1] + r * math.sin(th) * math.sin(ph),
                center[2] + r * math.cos(th))
    tris = []
    for i in range(rings):
        for j in range(segs):
            a, b, c, d = p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)
            if i > 0:
                tris.append((a, b, d))
            if i < rings - 1:
                tris.append((b, c, d))
    return tris


def normal(t: Tri):
    return unit(cross(sub(t[1], t[0]), sub(t[2], t[0])))


def write_ascii(path: Path, tris: list[Tri], normals=None, name: str = "part") -> None:
    lines = [f"solid {name}"]
    for k, t in enumerate(tris):
        n = normals[k] if normals else normal(t)
        lines += [f"  facet normal {n[0]:.6e} {n[1]:.6e} {n[2]:.6e}", "    outer loop"]
        lines += [f"      vertex {v[0]:.6e} {v[1]:.6e} {v[2]:.6e}" for v in t]
        lines += ["    endloop", "  endfacet"]
    lines.append(f"endsolid {name}")
    path.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")


def write_binary(path: Path, tris: list[Tri], normals=None, header: bytes = b"EN-007 practice mesh", attrs=None) -> None:
    out = bytearray(header.ljust(80, b" ")[:80]) + struct.pack("<I", len(tris))
    for k, t in enumerate(tris):
        n = normals[k] if normals else normal(t)
        out += REC.pack(*n, *t[0], *t[1], *t[2], attrs[k] if attrs else 0)
    path.write_bytes(bytes(out))


def make_all(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    c = cube()
    paths = {}

    def put(fname, fn, *args, **kw):
        paths[fname] = folder / fname
        fn(paths[fname], *args, **kw)

    put("cube_ascii.stl", write_ascii, c, name="cube")
    put("cube_binary.stl", write_binary, c)
    put("binary_solid_header.stl", write_binary, c, header=b"solid cube exported as binary")
    put("hole.stl", write_binary, c[:-1])
    flipped = [(c[0][0], c[0][2], c[0][1])] + c[1:]
    put("flipped_face.stl", write_binary, flipped, normals=[normal(t) for t in c])  # 법선은 원래(바깥) 그대로
    put("inside_out.stl", write_binary, [(t[0], t[2], t[1]) for t in c])  # 감김과 법선이 모두 안쪽
    put("bad_normals.stl", write_binary, c, normals=[tuple(-x for x in normal(t)) for t in c])
    put("nonmanifold.stl", write_binary, c + [tuple((v[0] + 20, v[1] + 20, v[2]) for v in t) for t in c])
    top = [t for t in c if all(v[2] == 30.0 for v in t)]
    rest = [t for t in c if t not in top]
    e, f, g = top[0]
    h = next(v for v in top[1] if v not in top[0])
    m = tuple((a + b) / 2 for a, b in zip(e, g))
    tj = rest + [(e, f, g), (e, m, h), (m, g, h)]  # 꼭짓점 m이 삼각형 (e, f, g)의 변 위에 놓임
    put("tjunction.stl", write_binary, [t if dot(normal(t), (0, 0, 1)) > 0 or t in rest else (t[0], t[2], t[1]) for t in tj])
    nw = [list(t) for t in c]
    v = nw[0][0]
    nw[0][0] = (v[0] + (4e-6 if v[0] > 20 else -4e-6), v[1], v[2])  # 한 삼각형의 한 꼭짓점만 약 0.000004(float32 간격 2칸) 어긋남
    put("near_weld.stl", write_binary, [tuple(t) for t in nw], normals=[normal(t) for t in c])
    a, b = c[0][0], c[0][1]
    put("degenerate.stl", write_binary, c + [(a, tuple((p + q) / 2 for p, q in zip(a, b)), b)], normals=[normal(t) for t in c] + [(0.0, 0.0, 0.0)])
    put("duplicate.stl", write_binary, c + [c[0]])
    nan = [list(t) for t in c]
    nan[3][1] = (float("nan"), nan[3][1][1], nan[3][1][2])
    put("nan.stl", write_binary, [tuple(t) for t in nan], normals=[normal(t) for t in c])
    put("attr.stl", write_binary, c, attrs=[0x7C00] + [0] * 11)
    put("origin_cube.stl", write_binary, cube(lo=0.0))
    put("sphere.stl", write_binary, sphere())
    inner = cube(lo=15.0, size=10.0)
    put("hollow_cube.stl", write_binary, c + [(t[0], t[2], t[1]) for t in inner])  # 안쪽 껍질은 빈 공간 쪽(안쪽)을 향함
    put("hollow_wrong.stl", write_binary, c + inner)  # 안쪽 껍질도 바깥을 향함(틀림)
    small = cube(lo=40.0, size=5.0)
    put("two_shells_one_inverted.stl", write_binary, c + [(t[0], t[2], t[1]) for t in small])
    put("corner_touch.stl", write_binary, c + cube(lo=30.0))  # (30, 30, 30) 한 점에서만 맞닿음
    a, b = c[0][0], c[0][1]
    mid = tuple((p + q) / 2 for p, q in zip(a, b))
    off = tuple(mid[k] + (1e-6 if k == next(i for i in range(3) if a[i] == b[i]) else 0.0) for k in range(3))
    put("near_collinear.stl", write_binary, c + [(a, off, b)])  # 32비트로 저장하면 거의 일직선(높이 약 1e-6)
    paths["empty_binary.stl"] = folder / "empty_binary.stl"
    paths["empty_binary.stl"].write_bytes(b"EN-007 empty".ljust(80, b" ") + struct.pack("<I", 0))
    paths["empty_ascii.stl"] = folder / "empty_ascii.stl"
    paths["empty_ascii.stl"].write_text("solid empty\nendsolid empty\n", encoding="ascii", newline="\n")
    paths["two_solids.stl"] = folder / "two_solids.stl"
    one = (folder / "cube_ascii.stl").read_text(encoding="ascii")
    paths["two_solids.stl"].write_text(one + one.replace("solid cube", "solid second"), encoding="ascii", newline="\n")
    paths["broken_ascii.stl"] = folder / "broken_ascii.stl"
    text = (folder / "cube_ascii.stl").read_text(encoding="ascii").replace("    endloop\n", "", 1)
    paths["broken_ascii.stl"].write_text(text, encoding="ascii", newline="\n")
    paths["truncated.stl"] = folder / "truncated.stl"
    paths["truncated.stl"].write_bytes((folder / "cube_binary.stl").read_bytes()[:-10])
    return paths


def main() -> int:
    if len(sys.argv) != 2:
        print("사용법: python make_meshes.py <폴더>", file=sys.stderr)
        return 2
    for name, path in make_all(Path(sys.argv[1])).items():
        print(f"만듦: {path.name} ({path.stat().st_size:,}바이트)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

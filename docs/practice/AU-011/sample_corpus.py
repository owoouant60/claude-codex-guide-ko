"""AU-011 표본 폴더 생성기 (MIT). 모두 만들어 낸 내용이다.

    python sample_corpus.py <새 폴더>          # 작은 표본(아래 FILES)
    python sample_corpus.py <새 폴더> --bulk 3000   # 성능 측정용 대량 표본
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

FILES: dict[str, bytes] = {
    "docs/회의록-2026-11.md": "## 11월 회의록\n예산안을 검토했다. 다음 회의는 12월이다.\n".encode("utf-8"),
    "docs/budget-notes.txt": b"Budget review: the BUDGET draft was approved.\n",
    "docs/legacy-cp949.txt": "예산 집행 현황 보고(옛 Windows 한글 인코딩)\n".encode("cp949"),
    "docs/sub/plan.md": "프로젝트 일정과 예산 계획\n".encode("utf-8"),
    "docs/special.txt": b'Use 100% of "quotes" and NOT operators (a OR b)\n',
    "node_modules/pkg/readme.md": "예산 - 의존성 폴더는 색인하지 않는다\n".encode("utf-8"),
    ".git/notes.txt": "예산 - 숨김 폴더는 색인하지 않는다\n".encode("utf-8"),
    "data/photo.png": b"\x89PNG\r\n\x1a\n not text",
    "data/blob.txt": b"text\x00with\x00nul bytes",
    "data/huge.log": ("예산 " * 2000).encode("utf-8"),  # 약 14 KB -> --max-kb 8 이면 건너뜀
}

WORDS = ["예산", "회의", "일정", "보고서", "검토", "계획", "프로젝트", "고객", "품질", "배포", "점검", "결과",
         "budget", "review", "release", "quality", "schedule"]


def make_small(root: Path) -> None:
    for rel, data in FILES.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def make_bulk(root: Path, n: int, seed: int = 26) -> None:
    rnd = random.Random(seed)
    for i in range(n):
        p = root / f"bulk/{i // 100:03d}/note-{i:05d}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        words = [rnd.choice(WORDS) for _ in range(rnd.randint(150, 300))]
        if i % 500 == 0:
            words.insert(rnd.randrange(len(words)), "예산안을")  # 3글자 이상 검색 대상(드물게)
        p.write_text(" ".join(words) + "\n", encoding="utf-8")


if __name__ == "__main__":
    target = Path(sys.argv[1])
    if target.exists():
        raise SystemExit(f"이미 있는 폴더입니다: {target}")
    if "--bulk" in sys.argv:
        make_bulk(target, int(sys.argv[sys.argv.index("--bulk") + 1]))
    else:
        make_small(target)
    print(f"표본 작성: {target}")

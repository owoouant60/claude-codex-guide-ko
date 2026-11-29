"""이전 태그 이후의 커밋 제목을 출력한다 (예시 스크립트, MIT). 사용: python collect_commits.py v1.2.0"""
import subprocess
import sys

if len(sys.argv) != 2:
    sys.exit("사용: python collect_commits.py 이전태그")
result = subprocess.run(["git", "log", "--oneline", f"{sys.argv[1]}..HEAD"], capture_output=True, text=True)
sys.stdout.write(result.stdout or result.stderr)
sys.exit(result.returncode)

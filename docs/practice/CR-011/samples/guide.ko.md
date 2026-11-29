# 설정 점검 도구 사용법

이 문서는 Claude Code의 권한 모드(permission mode)와 샌드박스(sandbox)를 처음 쓰는 사람을 위한 안내입니다.
점검 도구는 설정 파일을 읽기만 하며, 10,000줄이 넘는 설정도 3초 안에 확인합니다.

## 준비

1. Python 3.11 이상을 설치합니다.
2. 작업 폴더에서 `python -X utf8 check.py`를 실행합니다.
3. 결과에서 `[위험]` 줄을 먼저 봅니다.

### 확인할 것

- 승인 정책이 `on-request`인지 봅니다.
- 권한 모드가 `plan`인지 봅니다.
- Codex 설정은 [공식 문서](https://learn.chatgpt.com/docs/agent-approvals-security)를 따릅니다.

## 결과 읽기

| 표시 | 뜻 | 할 일 |
|---|---|---|
| `[위험]` | 바로 고쳐야 함 | 설정 파일을 고친 뒤 다시 점검 |
| `[주의]` | 고치면 좋음 | 팀과 상의 |
| `[참고]` | 알아 두면 좋음 | 없음 |

알림 문구의 자리표시자는 그대로 둡니다: 파일 {count}개를 확인했습니다.

```powershell
# 설정 파일을 읽기만 합니다
python -X utf8 check.py --project .claude/settings.json
```

```python
# 결과를 JSON으로 받기
import json, subprocess
out = subprocess.run(["python", "check.py", "--json"], capture_output=True, text=True)
print(json.loads(out.stdout)["exit_code"])
```

자세한 규칙은 [권한 문서](https://code.claude.com/docs/en/permissions)와 [위의 결과 읽기](#결과-읽기)를 보세요.

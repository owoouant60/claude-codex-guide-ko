# How to use the settings checker

This document is for people using the permission mode and sandbox of Claude Code for the first time.
The checker only reads settings files, and it checks settings over 10,000 lines in 3 seconds.

## Preparation

1. Install Python 3.11 or later.
2. Run `python -X utf8 check.py` in the working directory.
3. Look at the `[위험]` lines first in the results.

### Things to check

- Check that the approval policy is `on-request`.
- Check that the permission mode is `plan`.
- For Codex settings, follow the [official docs](https://learn.chatgpt.com/docs/agent-approvals-security).

## Reading the results

| Mark | Meaning | What to do |
|---|---|---|
| `[위험]` | Fix now | Fix the settings file and check again |
| `[주의]` | Good to fix | Discuss with the team |
| `[참고]` | Good to know | Nothing |

Placeholders in messages stay as they are: Checked {count} files.

```powershell
# Only reads the settings file
python -X utf8 check.py --project .claude/settings.json
```

```python
# Get the results as JSON
import json, subprocess
out = subprocess.run(["python", "check.py", "--json"], capture_output=True, text=True)
print(json.loads(out.stdout)["exit_code"])
```

For detailed rules, see the [permissions docs](https://code.claude.com/docs/en/permissions) and [Reading the results](#reading-the-results) above.

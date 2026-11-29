"""IN-001 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_in001"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest

import envcheck as ec

HOME = r"C:\Users\예시사용자"
GOOD = {
    "python --version": (0, "Python 3.14.7"), "py --version": (0, "Python 3.14.7"),
    "git --version": (0, "git version 2.56.0.windows.1"),
    "git config --global --get user.name": (0, "예시 이름"), "git config --global --get user.email": (0, "someone@example.invalid"),
    "node --version": (0, "v26.13.1"), "npm --version": (0, "11.20.0"), "winget --version": (0, "v1.29.380"),
}
POLICY_OK = "MachinePolicy=Undefined\nUserPolicy=Undefined\nProcess=Bypass\nCurrentUser=RemoteSigned\nLocalMachine=Undefined"


class Fake(ec.Probe):
    def __init__(self, cmds=None, policy=POLICY_OK, path=None, dirs=None, win=("11", 26200), reg=1, free_gb=200,
                 enc=("utf-8", 1)):
        super().__init__()
        self.cmds = dict(GOOD if cmds is None else cmds)
        self.policy, self.dirs = policy, set(dirs or [])
        self.path = path if path is not None else r"C:\Windows\system32;C:\Program Files\Git\cmd"
        self.dirs |= set(self.path.split(";")) if dirs is None else set()
        self.win, self.regv, self.free, self.enc = win, reg, free_gb * 1024 ** 3, enc

    def run(self, cmd, timeout=15.0):
        self.calls.append(cmd)
        if cmd[0] == "powershell":
            return (0, self.policy) if self.policy is not None else None
        return self.cmds.get(" ".join(cmd))

    def env(self, name):
        return self.path if name == "PATH" else None

    def home(self):
        return HOME

    def is_dir(self, path):
        return path in self.dirs

    def windows(self):
        return self.win

    def reg(self, path, name):
        return self.regv

    def disk_free(self, path):
        return self.free

    def encoding(self):
        return self.enc


def by_key(checks):
    return {c.key: c for c in checks}


class Policy(unittest.TestCase):
    def test_effective_policy(self):
        c = by_key(ec.run_all(Fake()))["policy"]
        self.assertEqual(c.status, ec.OK)
        self.assertIn("RemoteSigned (CurrentUser)", c.detail)  # 지금 창의 Process=Bypass는 새 터미널과 상관없음
        none = "\n".join(f"{s}=Undefined" for s in ec.POLICY_ORDER)
        c = by_key(ec.run_all(Fake(policy=none)))["policy"]
        self.assertEqual(c.status, ec.WARN)
        self.assertIn("Restricted", c.detail)  # 어느 범위에도 없으면 Restricted(문서)
        self.assertIn("Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser", c.fix)
        org = POLICY_OK.replace("MachinePolicy=Undefined", "MachinePolicy=AllSigned")
        c = by_key(ec.run_all(Fake(policy=org)))["policy"]
        self.assertEqual(c.status, ec.INFO)
        self.assertIn("조직", c.detail)  # 그룹 정책이 정하면 바꾸라고 하지 않음
        lm = POLICY_OK.replace("CurrentUser=RemoteSigned", "CurrentUser=Undefined").replace("LocalMachine=Undefined", "LocalMachine=AllSigned")
        self.assertEqual(by_key(ec.run_all(Fake(policy=lm)))["policy"].status, ec.WARN)
        self.assertEqual(by_key(ec.run_all(Fake(policy=None)))["policy"].status, ec.INFO)


class Tools(unittest.TestCase):
    def test_python(self):
        cmds = {k: v for k, v in GOOD.items() if not k.startswith(("python", "py "))}
        c = by_key(ec.run_all(Fake(cmds=cmds)))["python"]
        self.assertEqual((c.status, c.required), (ec.MISSING, True))
        stub = dict(cmds, **{"python --version": (9009, "Python was not found; run without arguments to install from the Microsoft Store")})
        self.assertEqual(by_key(ec.run_all(Fake(cmds=stub)))["python"].status, ec.MISSING)  # 별칭만 있고 버전이 안 나옴
        old = dict(GOOD, **{"python --version": (0, "Python 3.10.11"), "py --version": (0, "Python 3.10.11")})
        self.assertEqual(by_key(ec.run_all(Fake(cmds=old)))["python"].status, ec.WARN)
        py_only = dict(cmds, **{"py --version": (0, "Python 3.14.7")})
        c = by_key(ec.run_all(Fake(cmds=py_only)))["python"]
        self.assertEqual(c.status, ec.OK)
        self.assertIn("py 3.14.7", c.detail)

    def test_git_and_privacy(self):
        no_git = {k: v for k, v in GOOD.items() if not k.startswith("git")}
        c = by_key(ec.run_all(Fake(cmds=no_git)))["git"]
        self.assertEqual(c.status, ec.MISSING)
        self.assertIn("winget install --id Git.Git -e --source winget", c.fix)
        no_mail = {k: v for k, v in GOOD.items() if k != "git config --global --get user.email"}
        c = by_key(ec.run_all(Fake(cmds=no_mail)))["git"]
        self.assertEqual(c.status, ec.WARN)
        self.assertIn("user.email", c.detail)
        p = Fake()
        text = ec.render(ec.run_all(p))
        self.assertNotIn("someone@example.invalid", text)  # 이름·이메일 값은 출력하지 않음
        self.assertNotIn("예시 이름", text)
        self.assertTrue(all("--get" in cmd for cmd in p.calls if cmd[:2] == ["git", "config"]))

    def test_optional_tools(self):
        checks = by_key(ec.run_all(Fake()))
        self.assertEqual((checks["claude"].status, checks["codex"].status), (ec.INFO, ec.INFO))  # 없어도 '주의'가 아님
        self.assertIn("code.claude.com/docs/en/setup", checks["claude"].fix)
        no_winget = {k: v for k, v in GOOD.items() if not k.startswith("winget")}
        self.assertEqual(by_key(ec.run_all(Fake(cmds=no_winget)))["winget"].status, ec.WARN)


class System(unittest.TestCase):
    def test_path_duplicates_missing_and_mask(self):
        path = ";".join([r"C:\Windows\system32", r"c:\windows\System32\\", HOME + r"\bin", HOME + r"\bin",
                         r"C:\Users\다른사람\tools", r"C:\없는폴더", ""])
        dirs = [r"C:\Windows\system32", r"c:\windows\System32\\", HOME + r"\bin"]
        c = by_key(ec.run_all(Fake(path=path, dirs=dirs)))["path"]
        self.assertEqual(c.status, ec.WARN)
        self.assertIn("폴더 6개 · 겹침 2개 · 없는 폴더 2개", c.detail)  # 대소문자·끝의 역슬래시는 같은 폴더로 봄
        self.assertIn("~\\bin", c.detail)  # 예시에 나온 내 사용자 폴더는 ~로
        self.assertIn("C:\\Users\\<사용자>\\tools", c.detail)  # 다른 사용자 폴더는 <사용자>로
        self.assertNotIn("예시사용자", c.detail)
        self.assertNotIn("다른사람", c.detail)
        self.assertEqual(ec.mask(HOME + r"\a;C:\Users\다른사람\b", HOME), r"~\a;C:\Users\<사용자>\b")
        self.assertEqual(by_key(ec.run_all(Fake()))["path"].status, ec.OK)

    def test_windows_longpath_disk_encoding(self):
        self.assertEqual(by_key(ec.run_all(Fake(win=("10", 17134))))["windows"].status, ec.WARN)  # 1803 < 1809
        self.assertEqual(by_key(ec.run_all(Fake(win=("10", 17763))))["windows"].status, ec.OK)
        for v in (0, None):
            self.assertEqual(by_key(ec.run_all(Fake(reg=v)))["longpath"].status, ec.INFO)  # 바꾸라고 하지 않고 알리기만
        self.assertEqual(by_key(ec.run_all(Fake(free_gb=5)))["disk"].status, ec.WARN)
        c = by_key(ec.run_all(Fake(enc=("cp949", 0))))["encoding"]
        self.assertEqual(c.status, ec.INFO)
        self.assertIn("python -X utf8", c.fix)
        self.assertEqual(by_key(ec.run_all(Fake(enc=("cp949", 1))))["encoding"].status, ec.OK)

    def test_exit_codes_and_json(self):
        self.assertEqual(ec.exit_code(ec.run_all(Fake())), 0)
        self.assertEqual(ec.exit_code(ec.run_all(Fake(free_gb=5))), 1)
        no_py = {k: v for k, v in GOOD.items() if not k.startswith(("python", "py "))}
        self.assertEqual(ec.exit_code(ec.run_all(Fake(cmds=no_py))), 2)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ec.main(["--json"], probe=Fake(cmds=no_py))
        data = json.loads(out.getvalue())
        self.assertEqual((code, data["exit_code"]), (2, 2))
        self.assertEqual(len(data["checks"]), 13)
        self.assertIn("아무것도 바꾸거나 설치하지 않았음", ec.render(ec.run_all(Fake())))


@unittest.skipUnless(sys.platform == "win32", "Windows에서만")
class RealPc(unittest.TestCase):
    def test_reads_only_and_masks_home(self):
        p = ec.Probe()
        checks = ec.run_all(p)
        self.assertEqual(len(checks), 13)
        text = ec.render(checks)
        self.assertNotIn(p.home(), text)
        for cmd in p.calls:
            joined = " ".join(cmd)
            self.assertTrue(joined.endswith("--version") or "--get" in cmd or joined.startswith("powershell -NoProfile -Command Get-ExecutionPolicy"),
                            joined)


if __name__ == "__main__":
    unittest.main()

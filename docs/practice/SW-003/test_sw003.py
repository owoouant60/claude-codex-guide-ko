"""SW-003 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_sw003

시험마다 새 임시 폴더를 만들고(setUp), 끝나면 지운다(addCleanup). 실제 할 일 파일은 건드리지 않는다.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import todo

TODAY = dt.date(2026, 11, 29)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.file = str(self.dir / "todo.json")

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = todo.main(["--file", self.file, "--today", TODAY.isoformat(), *args])
            except SystemExit as e:  # argparse의 오류
                code = e.code
        return code, out.getvalue(), err.getvalue()


class Rules(unittest.TestCase):
    def test_order_and_ids(self):
        s = todo.Store(1, [])
        todo.add(s, "마감 없음", None, TODAY)
        todo.add(s, "늦은 마감", "2026-12-10", TODAY)
        todo.add(s, "이른 마감", "2026-12-01", TODAY)
        self.assertEqual([it.id for it in todo.ordered(s, False)], [3, 2, 1])  # 마감이 이른 순, 마감 없는 일은 뒤
        todo.set_done(s, 3, True)
        self.assertEqual([it.id for it in todo.ordered(s, False)], [2, 1])  # 끝낸 일은 숨김
        self.assertEqual([it.id for it in todo.ordered(s, True)], [2, 1, 3])  # --all이면 끝낸 일은 맨 뒤
        todo.remove(s, 3)
        self.assertEqual(todo.add(s, "새 일", None, TODAY).id, 4)  # 마지막 번호를 지워도 다시 쓰지 않음

    def test_done_undo_remove_and_not_found(self):
        s = todo.Store(1, [])
        todo.add(s, "a", None, TODAY)
        self.assertTrue(todo.set_done(s, 1, True).done)
        self.assertFalse(todo.set_done(s, 1, False).done)
        with self.assertRaises(todo.NotFound):
            todo.set_done(s, 9, True)
        with self.assertRaises(todo.NotFound):
            todo.remove(s, 9)

    def test_validation(self):
        self.assertEqual(todo.clean_title("  전화   하기 "), "전화 하기")  # 빈칸 정리
        for bad in ("", "   ", "x" * 201):
            with self.assertRaises(todo.TodoError):
                todo.clean_title(bad)
        self.assertEqual(todo.parse_due("2026-12-01"), "2026-12-01")
        self.assertEqual(todo.parse_due("20261201"), "2026-12-01")  # Python 3.11부터 받는 꼴도 같은 꼴로 저장
        for bad in ("2026-13-01", "내일", "2026/12/01"):
            with self.assertRaises(todo.TodoError):
                todo.parse_due(bad)

    def test_overdue_mark(self):
        s = todo.Store(1, [])
        todo.add(s, "어제", "2026-11-28", TODAY)
        todo.add(s, "오늘", "2026-11-29", TODAY)
        text = todo.render(todo.ordered(s, False), TODAY)
        self.assertIn("어제 (마감 2026-11-28, 지남)", text)
        self.assertIn("오늘 (마감 2026-11-29)\n", text + "\n")  # 오늘 마감은 아직 지나지 않음
        self.assertEqual(todo.render([], TODAY), "할 일이 없습니다.")


class Files(Base):
    def test_save_and_load(self):
        s = todo.Store(1, [])
        todo.add(s, "우유 사기", "2026-12-01", TODAY)
        todo.save(s, self.file)
        raw = Path(self.file).read_text(encoding="utf-8")
        self.assertIn("우유 사기", raw)  # 한글을 \uXXXX로 바꾸지 않음(ensure_ascii=False)
        self.assertTrue(raw.endswith("}\n"))
        back = todo.load(self.file)
        self.assertEqual((back.next_id, back.items), (s.next_id, s.items))
        self.assertEqual(todo.load(str(self.dir / "없음.json")).items, [])  # 파일이 없으면 빈 목록

    def test_broken_file_is_kept(self):
        Path(self.file).write_text('{"version": 1, "next_id": 2, "items": [', encoding="utf-8")
        before = Path(self.file).read_bytes()
        code, _, err = self.cli("add", "새 일")
        self.assertEqual(code, 2)
        self.assertIn("JSON이 깨짐(1번째 줄", err)  # 줄·글자 위치를 알려 줌
        self.assertEqual(Path(self.file).read_bytes(), before)  # 깨진 파일을 덮어쓰지 않음
        Path(self.file).write_text('{"version": 2, "next_id": 1, "items": []}', encoding="utf-8")
        self.assertEqual(self.cli("list")[0], 2)  # 모르는 형식
        Path(self.file).write_text('{"version": 1, "next_id": 2, "items": [{"id": 1, "title": "a", "due": "12월", "done": false, "created": "2026-11-29"}]}',
                                   encoding="utf-8")
        self.assertEqual(self.cli("list")[0], 2)  # 손으로 고친 날짜도 확인

    def test_hand_edited_fields(self):
        good = {"id": 1, "title": "a", "due": None, "done": False, "created": "2026-11-29"}

        def write(items, next_id=9):
            Path(self.file).write_text(json.dumps({"version": 1, "next_id": next_id, "items": items}, ensure_ascii=False),
                                       encoding="utf-8")

        cases = [([dict(good, due=20261201)], 9, "due는"), ([dict(good, done="false")], 9, "done은"),
                 ([dict(good, title="   ")], 9, "제목이 비어 있음"), ([dict(good, id=True)], 9, "id가"),
                 ([good, dict(good, title="b")], 9, "같은 번호"), ([good], 1, "next_id(1)")]
        for items, next_id, needle in cases:
            write(items, next_id)
            before = Path(self.file).read_bytes()
            code, _, err = self.cli("list")
            self.assertEqual(code, 2, needle)  # 손으로 고친 파일의 칸마다 확인하고 멈춤
            self.assertIn(needle, err)
            self.assertEqual(Path(self.file).read_bytes(), before)
        write([good])
        self.assertEqual(self.cli("list")[0], 0)

    def test_bom_control_chars_and_fsync(self):
        Path(self.file).write_bytes(b"\xef\xbb\xbf" + json.dumps({"version": 1, "next_id": 1, "items": []}).encode())
        self.assertEqual(self.cli("list")[0], 0)  # 옛 메모장의 BOM은 건너뜀
        self.assertEqual(todo.clean_title("빨간\x1b[31m 글자\x07"), "빨간[31m 글자")  # ESC·BEL 같은 제어 글자는 뺌
        with mock.patch("os.fsync", wraps=os.fsync) as fs:
            self.assertEqual(self.cli("add", "디스크까지")[0], 0)
        self.assertEqual(fs.call_count, 1)  # 바꿔 넣기 전에 디스크까지 내려씀

    def test_failed_save_keeps_old_file(self):
        self.assertEqual(self.cli("add", "처음 일")[0], 0)
        before = Path(self.file).read_bytes()
        with mock.patch("json.dump", side_effect=OSError("디스크가 가득 참(흉내)")):
            with self.assertRaises(OSError):
                s = todo.load(self.file)
                todo.add(s, "두 번째 일", None, TODAY)
                todo.save(s, self.file)
        self.assertEqual(Path(self.file).read_bytes(), before)  # 쓰다가 실패해도 원래 파일 그대로
        self.assertEqual(sorted(os.listdir(self.dir)), ["todo.json"])  # 임시 파일도 남지 않음


class Cli(Base):
    def test_commands_and_exit_codes(self):
        self.assertEqual(self.cli("list")[1], "할 일이 없습니다.\n")
        code, out, _ = self.cli("add", "우유 사기", "--due", "2026-12-01")
        self.assertEqual((code, out), (0, "더함: 1번 우유 사기 (마감 2026-12-01)\n"))
        self.assertEqual(self.cli("done", "1")[0], 0)
        self.assertEqual(self.cli("list")[1], "할 일이 없습니다.\n")
        self.assertIn("[x]   1  우유 사기", self.cli("list", "--all")[1])
        self.assertEqual(self.cli("undo", "1")[0], 0)
        self.assertIn("[ ]   1  우유 사기", self.cli("list")[1])
        code, _, err = self.cli("done", "9")
        self.assertEqual(code, 1)  # 그런 번호가 없음
        self.assertIn("9번 할 일이 없음", err)
        self.assertEqual(self.cli("add", "x", "--due", "내일")[0], 2)
        self.assertEqual(self.cli("done", "하나")[0], 2)  # 번호가 숫자가 아님(argparse)
        self.assertEqual(self.cli("remove", "1")[0], 0)
        data = json.loads(Path(self.file).read_text(encoding="utf-8"))
        self.assertEqual((data["items"], data["next_id"]), ([], 2))

    def test_read_and_save_errors(self):
        self.assertEqual(self.cli("add", "처음 일")[0], 0)
        before = Path(self.file).read_bytes()
        with mock.patch("os.replace", side_effect=PermissionError(13, "Permission denied")):
            code, out, err = self.cli("add", "두 번째 일")
        self.assertEqual((code, out), (2, ""))  # '없는 번호'(1)와 다른 2, 추적 없이 알림
        self.assertIn("저장하지 못함", err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(Path(self.file).read_bytes(), before)
        self.assertEqual(sorted(os.listdir(self.dir)), ["todo.json"])
        with mock.patch("builtins.open", side_effect=PermissionError(13, "Permission denied")):
            code, _, err = self.cli("list")
        self.assertEqual(code, 2)
        self.assertIn("읽지 못함", err)


if __name__ == "__main__":
    unittest.main()

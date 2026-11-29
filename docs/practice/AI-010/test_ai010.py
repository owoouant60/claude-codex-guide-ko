"""AI-010 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_ai010

실제 API는 부르지 않는다. 모의 모델(ScriptedModel)과 메모리 안의 가짜 폴더(FakeFS)만 쓴다.
"""
from __future__ import annotations

import contextlib
import io
import json
import unittest
from unittest import mock

import toolloop as tl


def scenario(name, approver=tl.deny_all, max_iterations=8):
    _, prompt, script = tl.SCENARIOS[name]
    fs = tl.FakeFS(tl.START)
    model = tl.ScriptedModel(script)
    out = tl.run(model, fs.tools(), prompt, approver, max_iterations)
    return out, fs, model


class Protocol(unittest.TestCase):
    def test_check_request_rules(self):
        use = {"role": "assistant", "content": [tl.tu("1", "list_files", {"folder": "a"}), tl.tu("2", "read_file", {"path": "b"})]}
        ok = {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"},
                                          {"type": "tool_result", "tool_use_id": "toolu_2", "content": "y"},
                                          {"type": "text", "text": "참고로…"}]}
        tl.check_request([{"role": "user", "content": "q"}, use, ok])  # 글은 결과 뒤라면 괜찮음
        bad = [
            [{"type": "text", "text": "결과입니다"}] + ok["content"][:2],  # 글이 결과보다 먼저
            ok["content"][:1],  # toolu_2의 결과가 없음
            ok["content"][:2] + [{"type": "tool_result", "tool_use_id": "toolu_9", "content": "z"}],  # 직전에 없는 id
            [ok["content"][0], {"type": "text", "text": "중간 글"}, ok["content"][1]],  # 결과 사이의 글(글은 모든 결과 뒤에)
        ]
        for content in bad:
            with self.assertRaises(tl.ProtocolError):
                tl.check_request([{"role": "user", "content": "q"}, use, {"role": "user", "content": content}])
        with self.assertRaises(tl.ProtocolError):  # tool_use 바로 다음이 결과가 아닌 메시지
            tl.check_request([{"role": "user", "content": "q"}, use, {"role": "user", "content": "계속해"}])
        split = [{"role": "user", "content": "q"}, use, {"role": "user", "content": ok["content"][:1]},
                 {"role": "user", "content": ok["content"][1:2]}]
        tl.check_request(split)  # 연속한 user 차례는 합쳐짐(Messages API 문서) - 오류는 아님(병렬 호출이 줄어들 뿐, 병렬 도구 문서)


class Loop(unittest.TestCase):
    def test_parallel_results_in_one_message_and_approval(self):
        asked = []

        def approver(tool, inp):
            asked.append((tool.name, inp))
            return tool.name == "move_file"

        out, fs, model = scenario("정리", approver)
        self.assertEqual(out.status, "end_turn")
        results = out.messages[4]  # user, assistant(list), user(결과), assistant(병렬 3개), user(결과 3개)
        self.assertEqual([b["tool_use_id"] for b in results["content"]], ["toolu_02", "toolu_03", "toolu_04"])  # 한 메시지에 모두
        self.assertEqual([b["is_error"] for b in results["content"]], [False, False, True])  # 거절은 is_error
        self.assertEqual(sorted(fs.files), ["archive/a.md", "archive/b.md", "notes/todo.txt"])
        self.assertEqual(fs.sent, [])  # 거절한 메시지는 보내지 않음
        self.assertEqual([n for n, _ in asked], ["move_file", "move_file", "send_message"])  # 읽기 도구는 묻지 않음
        self.assertEqual(asked[2][1], {"to": "team", "text": "초안 2개를 archive로 옮겼습니다"})  # 승인자는 실제 입력을 봄
        self.assertEqual(model.calls, 3)

    def test_never_runs_risky_tools_without_approval(self):
        out, fs, _ = scenario("정리", tl.deny_all)
        self.assertEqual(sorted(fs.files), sorted(tl.START))  # 아무것도 옮기지 않음
        self.assertEqual([e["decision"] for e in out.audit], ["자동 실행(읽기만)", "거절", "거절", "거절"])

    def test_invalid_input_unknown_tool_and_errors(self):
        out, _, model = scenario("입력오류")
        first = model.requests[1][-1]["content"][0]  # 두 번째 요청에 실린 첫 결과
        self.assertEqual((first["is_error"], first["content"]), (True, "입력이 맞지 않음: 필수 항목 'path'이(가) 없음"))
        self.assertEqual(out.audit[1]["decision"], "자동 실행(읽기만)")  # 모델이 고친 호출은 실행
        out, _, _ = scenario("모르는도구")
        self.assertEqual(out.audit[0]["decision"], "모르는 도구")
        self.assertIn("쓸 수 있는 도구", out.audit[0]["result"])
        out, _, _ = scenario("실행오류")
        self.assertEqual((out.status, out.audit[0]["decision"]), ("end_turn", "실행 오류"))

    def test_unexpected_tool_exception_does_not_stop_loop(self):
        fs = tl.FakeFS(tl.START)
        tools = fs.tools()
        tools["read_file"].func = lambda a: {}["없음"]  # 예상 못 한 오류(KeyError)
        model = tl.ScriptedModel([{"content": [tl.tu("71", "read_file", {"path": "drafts/a.md"})], "stop_reason": "tool_use"},
                                  {"content": [tl.txt("읽지 못했습니다.")], "stop_reason": "end_turn"}])
        out = tl.run(model, tools, "읽어 줘")
        self.assertEqual(out.status, "end_turn")
        self.assertTrue(out.messages[2]["content"][0]["is_error"])
        self.assertIn("예상 못 한 오류", out.audit[0]["result"])

    def test_stop_reasons_and_max_iterations(self):
        for name, status in (("잘린응답", "max_tokens"), ("거절된응답", "refusal")):
            out, fs, _ = scenario(name, approver=lambda t, i: True)  # 승인해 두어도
            self.assertEqual((out.status, out.audit), (status, []))  # 잘리거나 거절된 응답의 도구는 실행하지 않음
            self.assertEqual(sorted(fs.files), sorted(tl.START))
        out, _, model = scenario("끝없는호출", max_iterations=3)
        self.assertEqual((out.status, model.calls), ("max_iterations", 3))


class Schema(unittest.TestCase):
    def test_validate_subset(self):
        schema = {"type": "object", "additionalProperties": False, "required": ["to", "n"],
                  "properties": {"to": {"type": "string", "enum": ["team", "me"]}, "n": {"type": "integer", "minimum": 1, "maximum": 5},
                                 "memo": {"type": "string", "maxLength": 3}}}
        self.assertEqual(tl.validate(schema, {"to": "me", "n": 2}), [])
        cases = [({"n": 2}, "필수 항목 'to'"), ({"to": "boss", "n": 2}, "중 하나"), ({"to": "me", "n": True}, "integer"),
                 ({"to": "me", "n": 9}, "보다 큼"), ({"to": "me", "n": 1, "memo": "abcd"}, "3자를 넘음"),
                 ({"to": "me", "n": 1, "x": 1}, "모르는 항목 'x'"), ([1], "객체가 아님")]
        for value, needle in cases:
            self.assertTrue(any(needle in e for e in tl.validate(schema, value)), value)

    def test_tool_name_rule(self):
        with self.assertRaises(ValueError):
            tl.Tool("파일 옮기기", "x", {"type": "object"}, lambda a: "").definition()  # 이름은 ^[a-zA-Z0-9_-]{1,128}$
        self.assertEqual(tl.Tool("move_file", "x", {"type": "object"}, lambda a: "").definition()["name"], "move_file")


class Cli(unittest.TestCase):
    def run_main(self, *args, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch("sys.stdin", io.StringIO(stdin)):
            code = tl.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_exit_codes_json_and_interactive(self):
        code, out, _ = self.run_main("demo", "정리", "--approve", "move_file", "--json")
        data = json.loads(out)
        self.assertEqual((code, data["exit_code"], data["sent"]), (0, 0, []))
        self.assertEqual(self.run_main("demo", "잘린응답")[0], 1)
        self.assertEqual(self.run_main("demo", "없는시나리오")[0], 2)
        self.assertEqual(self.run_main("demo", "정리", "--max-iterations", "0")[0], 2)
        code, out, _ = self.run_main("demo", "정리", "--interactive", stdin="y\nn\nn\n")
        self.assertEqual(code, 0)
        self.assertIn("승인 요청: move_file", out)
        self.assertIn("archive/a.md, drafts/b.md", out)  # 첫 번째만 승인


if __name__ == "__main__":
    unittest.main()

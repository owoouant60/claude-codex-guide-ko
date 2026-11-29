"""EN-005 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_en005

예시 파일(samples/)은 이 실습을 위해 손으로 만든 가짜 파일이다. 실제 CAD 프로그램으로 내보낸 것이 아니다.
"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import cadmeta as cm

HERE = Path(__file__).resolve().parent
S = HERE / "samples"
POLICY = cm.load_policy(str(S / "policy.json"))
FN = "FILE_NAME('a.step','2026-11-29T10:00:00',(''),(''),'','','');"


def make(fn: str = FN, data: str = "#1=(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.));",
         schema: str = "FILE_SCHEMA(('CONFIG_CONTROL_DESIGN'));") -> str:
    return ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('t'),'4;1');\n" + fn + "\n" + schema + "\nENDSEC;\nDATA;\n"
            + data + "\nENDSEC;\nEND-ISO-10303-21;\n")


def check_text(text: str, suffix: str = ".step", policy: dict = POLICY, external: bool = True, raw: bytes | None = None):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / f"t{suffix}"
        p.write_bytes(raw if raw is not None else text.encode("utf-8"))
        return cm.check_file(p, policy, external, "utf-8")


def fields(rep) -> set[str]:
    return {f.field for f in rep.findings if f.level == "경고"}


class Strings(unittest.TestCase):
    def test_decode_examples(self):
        cases = [("Don''t", "Don't"), ("a\\\\b", "a\\b"), ("\\X2\\03C0\\X0\\", "\u03c0"), ("\\X4\\0001F600\\X0\\", "\U0001F600"),
                 ("h\\S\\ttel", "h\u00f4tel"), ("\\X\\0A", "\n"), ("\\X2\\C124ACC4C790\\X0\\A", "설계자A"), ("설계자", "설계자")]
        for raw, want in cases:  # 앞의 다섯은 Part 21 문서의 예와 같은 꼴, 마지막은 제3판의 UTF-8 그대로
            self.assertEqual(cm.decode_string(raw), want, raw)
        for bad in ("\\X2\\03C\\X0\\", "\\X2\\03C0", "it's", "\\Q\\"):
            with self.assertRaises(cm.InputError):
                cm.decode_string(bad)

    def test_comments_and_semicolons_inside_strings(self):
        t = "A('x; /* y */ z');/* c; */B;"
        blanked = cm.blank_comments(t)
        self.assertEqual(len(blanked), len(t))  # 위치가 그대로여야 redact가 원본을 정확히 고친다
        self.assertEqual([s for s, _, _ in cm.statements(blanked)], ["A('x; /* y */ z')", "B"])
        with self.assertRaises(cm.InputError):
            cm.blank_comments("A; /* 닫히지 않음")


class Step(unittest.TestCase):
    def test_structure_errors(self):
        good = make()
        cm.parse_step(good)
        lines = good.split("\n")
        swapped = "\n".join([lines[0], lines[1], lines[3], lines[2]] + lines[4:])
        cases = [(good.replace("END-ISO-10303-21;", ""), "END-ISO"), (good.replace("ISO-10303-21;\n", "", 1), "첫 문장"),
                 (swapped, "순서"), (good.replace("FILE_SCHEMA(('CONFIG_CONTROL_DESIGN'));\n", ""), "순서"),
                 (good.replace("'t'", "'t"), "")]
        for text, needle in cases:
            with self.assertRaises(cm.InputError) as cx:
                cm.parse_step(text)
            self.assertIn(needle, str(cx.exception))

    def test_length_units(self):
        self.assertEqual(cm.length_units(cm.parse_step(make())), ({1: "mm"}, {}))
        inch = cm.parse_step((S / "plate_inch.stp").read_text(encoding="utf-8"))
        self.assertEqual(cm.length_units(inch), ({22: "INCH"}, {20: "mm"}))  # 환산의 기준인 mm는 후보에서 뺌
        two = make(data="#1=(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.));\n#2=(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT($,.METRE.));")
        self.assertIn("여럿", next(f.message for f in check_text(two).findings if f.field == "길이 단위"))
        none = check_text(make(data="#5=CARTESIAN_POINT('',(0.,0.,0.));"))
        self.assertIn("찾지 못함", next(f.message for f in none.findings if f.field == "길이 단위"))
        model_mm = make(data="#10=(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.));\n#11=(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.));\n"
                             "#12=(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNIT_ASSIGNED_CONTEXT((#10,#11))REPRESENTATION_CONTEXT('',''));\n"
                             "#13=LENGTH_MEASURE_WITH_UNIT(LENGTH_MEASURE(25.4),#10);\n#14=(CONVERSION_BASED_UNIT('INCH',#13)LENGTH_UNIT()NAMED_UNIT(#15));\n"
                             "#15=DIMENSIONAL_EXPONENTS(1.,0.,0.,0.,0.,0.,0.);")
        self.assertEqual(cm.length_units(cm.parse_step(model_mm)), ({10: "mm", 14: "INCH"}, {}))  # 모델도 쓰는 mm는 후보에 남김
        self.assertIn("정책 단위 mm와 다름", next(f.message for f in check_text(make(data="#1=(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT($,.METRE.));")).findings
                                               if f.field == "길이 단위"))

    def test_people_records_in_data(self):
        data = ("#1=(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.));\n#5=PERSON('p1',$,'Kim',$,$,$);\n"
                "#6=PERSON_AND_ORGANIZATION(#5,#7);\n#7=ORGANIZATION($,'',$);\n"
                "#8=ORGANIZATIONAL_ADDRESS($,$,$,$,$,$,$,$,$,$,'office@example.com',$,(#7),$);")
        rep = check_text(make(data=data))
        found = [f.message for f in rep.findings if f.field == "DATA 사람·조직"]
        self.assertEqual(len(found), 2, found)  # PERSON(#5)과 조직 주소(#8) - 빈 조직 이름(#7)과 참조만 있는 #6은 아님
        self.assertTrue(found[0].startswith("#5 PERSON") and "office@example.com" in found[1])
        self.assertEqual(check_text(make(data=data), external=False).warnings, 0)  # 사내 공유면 참고
        # 검토 참고: 사람 레코드가 아닌 문장의 글자 값에 'ADDRESS'와 \P…\ 지시가 함께 있어도 파일 전체가 멈추지 않음
        other = data + "\n#9=PRODUCT('p','IP ADDRESS label','\\PA\\caf\\S\\e',(#10));\n#10=PRODUCT_CONTEXT('',#11,'mechanical');"
        rep = check_text(make(data=other))
        self.assertEqual(len([f for f in rep.findings if f.field == "DATA 사람·조직"]), 2)
        self.assertEqual(cm.record_names("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))"), {"LENGTH_UNIT", "NAMED_UNIT", "SI_UNIT"})
        self.assertEqual(cm.record_names("PRODUCT('p','PERSON (x) ADDRESS',(#10))"), {"PRODUCT"})
        with self.assertRaises(cm.InputError):  # 사람 레코드 안의 \P…\ 는 지금처럼 형식 오류
            cm.parse_step(make(data="#5=PERSON('p1',$,'\\PA\\caf\\S\\e',$,$,$);"))

    def test_sharing_and_policy_findings(self):
        rep = cm.check_file(S / "bracket_mm.step", POLICY, True, "utf-8")
        self.assertEqual((rep.error, fields(rep)), (None, {"author", "organization", "DATA 사람·조직"}))
        self.assertTrue(any("designer-a@example.com" in f.message for f in rep.findings))  # DATA 구역의 전자우편도
        self.assertIn("설계자A", next(f.message for f in rep.findings if f.field == "author"))
        self.assertEqual(cm.check_file(S / "bracket_mm.step", POLICY, False, "utf-8").warnings, 0)  # --internal
        self.assertEqual(fields(check_text(make(fn=FN.replace("2026-11-29T10:00:00", "29/11/2026")))), {"time_stamp"})
        self.assertEqual(fields(check_text(make(fn=FN.replace("'a.step'", "'C:\\\\work\\\\a.step'")))), {"name"})
        self.assertEqual(fields(cm.check_file(S / "plate_inch.stp", POLICY, True, "utf-8")), {"스키마", "길이 단위"})
        self.assertEqual(check_text(make()).warnings, 0)


class Dxf(unittest.TestCase):
    def test_pairs_and_structure_errors(self):
        text = (S / "layout.dxf").read_text(encoding="utf-8")
        header, sections = cm.parse_dxf(text)  # 그룹 코드 줄 앞의 공백
        self.assertEqual((sections, cm.first(header, "$INSUNITS")), (["HEADER", "ENTITIES"], "1"))
        self.assertEqual(cm.parse_dxf(text.replace("\n", "\r\n"))[1], ["HEADER", "ENTITIES"])
        lines = text.split("\n")
        bad = ["\n".join(lines[:-3]) + "\n", "\n".join(lines[:5] + lines[6:]), text.replace(" 70\n1\n", "x\n1\n"),
               text.replace("  0\nENDSEC\n  0\nSECTION\n  2\nENTITIES", "  0\nSECTION\n  2\nENTITIES")]
        for b in bad:
            with self.assertRaises(cm.InputError):
                cm.parse_dxf(b)

    def test_header_findings_and_julian(self):
        self.assertEqual(cm.julian_to_datetime(2451544.91568287), datetime(1999, 12, 31, 21, 58, 35))  # 문서의 예
        rep = cm.check_file(S / "layout.dxf", POLICY, True, "utf-8")
        self.assertEqual(fields(rep), {"$ACADVER", "$INSUNITS", "$HYPERLINKBASE"})
        self.assertEqual(rep.info["$TDCREATE"], "1999-12-31 21:58:35 (만든 때, 현지 시각)")
        relaxed = cm.check_file(S / "layout.dxf", {"length_unit": "inch", "step_schemas": [], "dxf_min_version": "AC1009"}, False, "utf-8")
        self.assertEqual(relaxed.warnings, 0)
        for bad in (float("inf"), 1e400, 99999999999.0, float("nan")):
            with self.assertRaises(ValueError):
                cm.julian_to_datetime(bad)
        inf_dxf = (S / "layout.dxf").read_text(encoding="utf-8").replace("2451544.91568287", "inf", 1)
        rep_inf = check_text(inf_dxf, ".dxf")
        self.assertIsNone(rep_inf.error)  # 예외로 멈추지 않고
        self.assertIn("날짜로 읽지 못함: inf", next(f.message for f in rep_inf.findings if f.field == "$TDCREATE"))
        mm_dxf = "  0\nSECTION\n  2\nHEADER\n  9\n$INSUNITS\n 70\n4\n  0\nENDSEC\n  0\nEOF\n"
        self.assertNotIn("$INSUNITS", fields(check_text(mm_dxf, ".dxf", policy={**POLICY, "length_unit": "MM"})))  # 대소문자 무시
        no_header = check_text("  0\nSECTION\n  2\nENTITIES\n  0\nENDSEC\n  0\nEOF\n", ".dxf")
        self.assertEqual(fields(no_header), {"HEADER"})

    def test_binary_and_encoding(self):
        binary = check_text("", ".dxf", raw=b"AutoCAD Binary DXF\r\n\x1a\x00" + b"\x00" * 8)
        self.assertIn("바이너리", binary.error)
        raw = "  0\nSECTION\n  2\nHEADER\n  9\n$DWGCODEPAGE\n  3\nANSI_949\n  9\n$PROJECTNAME\n  1\n도면\n  0\nENDSEC\n  0\nEOF\n".encode("cp949")
        rep = check_text("", ".dxf", raw=raw)
        self.assertIn("ANSI_949", rep.error)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "a.dxf"
            p.write_bytes(raw)
            self.assertIsNone(cm.check_file(p, POLICY, True, "cp949").error)


class Redact(unittest.TestCase):
    def test_redact_makes_copy_and_keeps_the_rest(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "out.step"
            cm.redact_step(S / "bracket_mm.step", dst)
            old = (S / "bracket_mm.step").read_bytes().split(b"\n")
            new = dst.read_bytes().split(b"\n")
            self.assertEqual([i for i, (a, b) in enumerate(zip(old, new)) if a != b], [4])  # FILE_NAME 줄만 바뀜
            self.assertEqual(len(old), len(new))
            self.assertEqual(fields(cm.check_file(dst, POLICY, True, "utf-8")), {"DATA 사람·조직"})  # 머리 구역 경고는 사라지고 DATA만 남음
            before = dst.read_bytes()
            with self.assertRaises(cm.InputError):
                cm.redact_step(S / "plate_inch.stp", dst)  # 이미 있는 파일에는 쓰지 않음
            self.assertEqual(dst.read_bytes(), before)
            with self.assertRaises(cm.InputError):
                cm.redact_step(S / "layout.dxf", Path(tmp) / "x.dxf")


class Cli(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cm.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def test_exit_codes_and_json(self):
        code, out = self.run_main("check", str(S), "--policy", str(S / "policy.json"))
        self.assertEqual(code, 1)
        self.assertIn("결과: 파일 3개 · 형식 오류 0 · 경고 있는 파일 3 · 종료 코드 1", out)
        code, out = self.run_main("check", str(S / "bracket_mm.step"), "--json")
        data = json.loads(out)
        self.assertEqual((code, data["exit_code"], data["files"][0]["kind"]), (1, 1, "STEP"))
        self.assertEqual(self.run_main("check", str(S / "bracket_mm.step"), "--policy", str(S / "policy.json"), "--internal")[0], 0)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "p.json"
            bad.write_text('{"unit": "mm"}', encoding="utf-8")
            self.assertEqual(self.run_main("check", str(S), "--policy", str(bad))[0], 2)
            self.assertEqual(self.run_main("check", str(Path(tmp) / "없음.step"))[0], 2)
        self.assertEqual(self.run_main("jdate", "2451544.91568287"), (0, "1999-12-31 21:58:35\n"))
        self.assertEqual(self.run_main("jdate", "inf")[0], 2)
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self.run_main("redact", str(S / "bracket_mm.step"), str(Path(tmp) / "c.step"))
            self.assertEqual((code, out.count("경고 DATA 사람·조직")), (1, 3))  # 사본에 남은 사람 레코드를 알리고 종료 코드 1


if __name__ == "__main__":
    unittest.main()

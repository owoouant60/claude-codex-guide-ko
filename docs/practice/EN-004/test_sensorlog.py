"""sensorlog.py 단위 테스트 (python -m unittest -v test_sensorlog). scipy가 있으면 MAD 교차 확인도 돈다."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import sample_data
import sensorlog as sl

try:
    from scipy.stats import median_abs_deviation
except ImportError:  # scipy는 선택 사항
    median_abs_deviation = None


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = sl.main(argv)
    return code, out.getvalue() + err.getvalue()


class Formulas(unittest.TestCase):
    def test_modified_z_hand_calculation(self):
        data = [1, 2, 3, 4, 100]  # 중앙값 3, 편차 [2,1,0,1,97] -> MAD 1
        self.assertEqual(sl.mad(data), 1)
        self.assertAlmostEqual(sl.modified_z(100, data), 0.6745 * 97)
        self.assertIsNone(sl.modified_z(5, [5, 5, 5, 5]))  # MAD 0이면 나누지 않는다

    def test_two_point_calibration(self):
        slope, icpt = sl.parse_cal(["409:0", "3686:100"])
        self.assertAlmostEqual(slope * 409 + icpt, 0)
        self.assertAlmostEqual(slope * 3686 + icpt, 100)
        with self.assertRaises(sl.InputError):
            sl.parse_cal(["409:0", "409:100"])

    @unittest.skipIf(median_abs_deviation is None, "scipy 없음(선택)")
    def test_mad_matches_scipy(self):
        data = [25.1, 24.9, 25.3, 33.5, 25.0, 24.8, 25.2]
        self.assertAlmostEqual(sl.mad(data), median_abs_deviation(data), places=12)
        # scale='normal'은 MAD를 약 0.67449로 나눈다 -> 수정 Z 점수와 같은 크기
        z_scipy = (33.5 - 25.1) / median_abs_deviation(data, scale="normal")
        self.assertAlmostEqual(sl.modified_z(33.5, data), z_scipy, places=3)


class OnSampleLog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.csv = sample_data.make_all(self.dir / "data")["sensor"]

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        p = self.dir / "x.csv"
        p.write_bytes(text.encode("utf-8"))
        return p

    def report(self, window=31):
        return sl.check(sl.load(self.csv), *sl.parse_cal(["409:0", "3686:100"]), 12, window, 3.5)

    def test_finds_every_injected_problem(self):
        rep = self.report()
        self.assertEqual(rep.interval, 1.0)
        self.assertEqual((len(rep.backwards), len(rep.duplicates), len(rep.saturated)), (1, 2, 4))
        self.assertEqual([(d, k) for _, _, d, k in rep.gaps], [(6.0, 5)])
        spike_secs = sorted(int((r.time - sample_data.START).total_seconds()) for r, _ in rep.spikes)
        self.assertEqual(spike_secs, [120, 450, 520])  # 넣은 튀는 값만

    def test_small_window_gives_false_alarms(self):
        self.assertGreater(len(self.report(window=11).spikes), 3)  # 창이 작으면 MAD가 흔들려 헛경보

    def test_clean_output_and_exit_codes(self):
        out = self.dir / "clean.csv"
        code, text = run([str(self.csv), "--out", str(out)])
        self.assertEqual(code, 0)
        self.assertIn("결과: 문제 11건", text)
        flags = [line.rsplit(",", 1)[1] for line in out.read_text(encoding="utf-8").splitlines()[1:]]
        self.assertEqual({f: flags.count(f) for f in set(flags)},
                         {"ok": 588, "spike": 3, "saturated": 4, "duplicate": 2, "backwards": 1})
        self.assertEqual(run([str(self.csv), "--strict"])[0], 1)

    def test_reference_point_check(self):
        code, text = run([str(self.csv), "--check", "2048:50"])  # 실습 보정은 직선이라 중간점에서 맞는다
        self.assertEqual(code, 0)
        self.assertIn("차이 +0.02°C -> 통과", text)
        self.assertIn("결과: 문제 11건", text)
        code, text = run([str(self.csv), "--check", "1500:50", "--strict"])  # 가상의 휘는 센서: 중간점이 크게 어긋남
        self.assertEqual(code, 1)
        self.assertIn("차이 -16.71°C -> 허용치 ±0.5°C 초과", text)
        self.assertIn("결과: 문제 12건", text)

    def test_reference_point_format_errors(self):
        self.assertEqual(run([str(self.csv), "--check", "2048"])[0], 2)
        self.assertEqual(run([str(self.csv), "--check", "2048:50", "--check-tol", "-1"])[0], 2)

    def test_sample_is_reproducible(self):
        again = sample_data.make_all(self.dir / "again")["sensor"]
        self.assertEqual(self.csv.read_bytes(), again.read_bytes())

    def test_input_errors(self):
        cases = [
            ("time,raw\n2026-11-26T09:00:00+09:00,1\n2026-11-26T09:00:01,2\n2026-11-26T09:00:02+09:00,3\n", "섞여 있습니다"),
            ("time,raw\n어제,1\n", "ISO 8601"),
            ("time,raw\n2026-11-26T09:00:00,1.5\n", "정수"),
            ("t,raw\n", "머리글"),
            ("time,raw\n2026-11-26T09:00:00,1\n", "3개 이상"),
        ]
        for text, want in cases:
            code, out = run([str(self.write(text))])
            self.assertEqual(code, 2, want)
            self.assertIn(want, out)
        self.assertEqual(run([str(self.csv), "--window", "10"])[0], 2)
        self.assertEqual(run([str(self.dir / "없음.csv")])[0], 2)


if __name__ == "__main__":
    unittest.main()

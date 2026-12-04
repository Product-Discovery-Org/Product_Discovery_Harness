import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "persona"


class PersonaReviewTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.study = self.folder / "study.json"
        self.use("concept")

    def use(self, mode):
        self.study.write_bytes((FIXTURES / f"{mode}.json").read_bytes())

    def cli(self, command, *args, ok=True):
        result = subprocess.run([sys.executable, str(ROOT / "scripts/persona_review.py"),
                                 "--state-dir", str(self.folder / "state"), command,
                                 str(self.study), *args], capture_output=True, text=True)
        if not ok:
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def answer(self, participant="P01"):
        key = self.cli("packet", participant)["study_key"]
        return dict(study_key=key, participant=participant, understanding="일정 확인",
                    choice="unknown", reason="수동 입력 여부를 모름", uncertainty="등록 방식",
                    customer_question="최근 받은 일정을 어디에 옮겼나요?")

    def save(self, response, **kwargs):
        path = self.folder / (response["participant"] + ".json")
        path.write_text(json.dumps(response))
        return self.cli("record", str(path), **kwargs)

    def test_independent_packets_resume_and_version(self):
        first = self.cli("packet", "P01")
        second = self.cli("packet", "P02")
        self.assertNotIn("공유 달력", json.dumps(second, ensure_ascii=False))
        self.assertEqual(second["source_observations"], {})
        self.assertIn("F1", first["source_observations"])
        answer = self.answer()
        self.assertEqual(self.save(answer)["pending"], ["P02"])
        self.assertEqual(self.save(answer)["received"], ["P01"])
        self.save(dict(answer, reason="changed"), ok=False)
        report = self.cli("report")
        self.assertEqual(report["responses"]["P01"], answer)
        self.assertTrue(report["synthetic"])
        self.assertEqual(report["level"], "E0")
        study = json.loads(self.study.read_text())
        study["round"] = 2
        self.study.write_text(json.dumps(study))
        self.save(answer, ok=False)
        self.assertEqual(self.cli("report")["pending"], ["P01", "P02"])

    def test_service_requires_observed_actions(self):
        self.use("service")
        packet = self.cli("packet", "P01")
        self.assertNotIn("brief", packet)
        answer = self.answer()
        self.save(answer, ok=False)
        answer.update(outcome="blocked", actions=[])
        self.save(answer, ok=False)
        self.assertEqual(self.cli("report")["received"], [])
        answer["actions"].append(dict(action="상세 열기", observed="빈 화면", locator="fixture:detail"))
        self.assertEqual(self.save(answer)["pending"], [])
        spec = self.cli("humanish", "P01", "study")
        persona = self.cli("humanish", "P01", "persona")
        self.assertEqual(spec["actor"]["persona"], persona["id"])
        self.assertEqual(spec["subject"]["appUrl"], packet["url"])
        self.assertEqual(spec["actor"]["mission"], packet["task"])
        self.assertEqual(json.loads(persona["background"])["assumptions"], packet["assumptions"])

    def test_invalid_sources_count_and_mode(self):
        study = json.loads(self.study.read_text())
        profile = study["personas"][0]
        for profiles in ([], [profile] * 11, [dict(profile, source_ids=["absent"])],
                         [dict(profile, source_ids=[], assumptions=[])]):
            self.study.write_text(json.dumps(dict(study, personas=profiles)))
            self.cli("report", ok=False)
        self.use("concept")
        answer = self.answer()
        self.save(dict(answer, actions=[]), ok=False)
        self.cli("humanish", "P01", "study", ok=False)

    def test_ten_participants_can_submit_concurrently(self):
        study = json.loads(self.study.read_text())
        study["personas"] *= 5
        self.study.write_text(json.dumps(study))
        answer = self.answer()
        participants = [f"P{i:02}" for i in range(1, 11)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            list(pool.map(self.save, [dict(answer, participant=p) for p in participants]))
        self.assertEqual(self.cli("report")["received"], participants)

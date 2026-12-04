import concurrent.futures
import json
import os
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
                                 str(self.study), *args], capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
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

    def save(self, response, *args, **kwargs):
        path = self.folder / (response["participant"] + ".json")
        path.write_text(json.dumps(response, ensure_ascii=False), encoding="utf-8")
        return self.cli("record", str(path), *args, **kwargs)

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
        study = json.loads(self.study.read_text(encoding="utf-8"))
        study["round"] = 2
        self.study.write_text(json.dumps(study), encoding="utf-8")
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
        self.save(answer, ok=False)
        self.cli("claim", "P01", "--target", "https://wrong.invalid", ok=False)
        claim = self.cli("claim", "P01", "--target", packet["url"], "--humanish-dir", str(self.folder))
        run = claim["run_id"]
        self.save(answer, "--run-id", "wrong", ok=False)
        self.assertEqual(self.cli("report")["active"], {"P01": run})
        self.assertEqual(self.save(answer, "--run-id", run)["pending"], [])
        self.assertEqual(self.save(answer)["active"], {})
        self.cli("claim", "P01", "--target", packet["url"], ok=False)
        bundle = claim["bundle"]
        files = Path(bundle["directory"]) / "humanish"
        filename = bundle["id"] + ".yaml"
        spec = json.loads((files / "studies" / filename).read_text(encoding="utf-8"))
        persona = json.loads((files / "personas" / filename).read_text(encoding="utf-8"))
        self.assertEqual(spec["mode"], "live")
        self.assertEqual(spec["actor"]["persona"], persona["id"])
        self.assertEqual(spec["subject"]["appUrl"], packet["url"])
        self.assertEqual(spec["actor"]["mission"], packet["task"])
        self.assertEqual(json.loads(persona["background"])["assumptions"], packet["assumptions"])

    def test_invalid_sources_count_and_mode(self):
        study = json.loads(self.study.read_text(encoding="utf-8"))
        profile = study["personas"][0]
        for profiles in ([], [profile] * 11, [dict(profile, source_ids=["absent"])],
                         [dict(profile, source_ids=[], assumptions=[])]):
            self.study.write_text(json.dumps(dict(study, personas=profiles)), encoding="utf-8")
            self.cli("report", ok=False)
        self.use("concept")
        answer = self.answer()
        self.save(dict(answer, actions=[]), ok=False)
        self.cli("humanish", "P01", "study", ok=False)

    def test_one_service_owner_and_explicit_recovery(self):
        self.use("service")
        target = self.cli("packet", "P01")["url"]
        def claim(_):
            try:
                return self.cli("claim", "P01", "--target", target)["run_id"]
            except AssertionError as exc:
                self.assertIn("이미 실행 중", str(exc))
                return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            started = [run for run in pool.map(claim, range(4)) if run]
        self.assertEqual(len(started), 1)
        self.assertEqual(self.cli("report")["pending"], [])
        self.cli("release", "P01", "--run-id", "stale", ok=False)
        self.cli("release", "P01", "--run-id", started[0])
        self.assertEqual(self.cli("report")["pending"], ["P01"])
        new_run = claim(None)
        self.assertTrue(new_run and new_run != started[0])
        self.cli("release", "P01", "--run-id", started[0], ok=False)
        self.assertEqual(self.cli("report")["active"], {"P01": new_run})

    def test_versioned_preview_and_interrupted_handoff(self):
        self.use("service")
        preview = self.cli("humanish", "P01", str(self.folder))
        self.assertEqual(preview["mode"], "dry-run")
        self.assertEqual(preview, self.cli("humanish", "P01", str(self.folder)))
        study = json.loads(self.study.read_text(encoding="utf-8"))
        study["task"] = "변경된 과업"
        self.study.write_text(json.dumps(study), encoding="utf-8")
        updated = self.cli("humanish", "P01", str(self.folder))
        self.assertNotEqual(preview["id"], updated["id"])
        self.assertNotEqual(preview["directory"], updated["directory"])
        self.assertEqual(self.cli("report")["active"], {})
        self.cli("claim", "P01", "--target", study["url"], "--humanish-dir", str(self.study), ok=False)
        report = self.cli("report")
        self.assertEqual(report["pending"], [])
        self.assertIn("P01", report["active"])

    def test_ten_participants_can_submit_concurrently(self):
        study = json.loads(self.study.read_text(encoding="utf-8"))
        study["personas"] *= 5
        self.study.write_text(json.dumps(study), encoding="utf-8")
        answer = self.answer()
        participants = [f"P{i:02}" for i in range(1, 11)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            list(pool.map(self.save, [dict(answer, participant=p) for p in participants]))
        self.assertEqual(self.cli("report")["received"], participants)

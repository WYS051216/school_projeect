"""面试自测 API 的最小状态机测试，不调用真实大模型。"""
import os
import tempfile
import unittest
from unittest.mock import patch

fd, db_path = tempfile.mkstemp(prefix="zhiji-interview-test-", suffix=".db")
os.close(fd)
os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
os.environ["DEEPSEEK_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from database import engine  # noqa: E402
from main import app  # noqa: E402


class InterviewApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)

    def question_stub(self, *args, **kwargs):
        self.question_number = getattr(self, "question_number", 0) + 1
        if kwargs.get("followup_context"):
            return {"question": "请继续说明这个方案在故障场景下的取舍。", "evidence": ["Python"]}
        return {
            "question": f"第 {self.question_number} 道测试题",
            "evidence": ["Python"],
        }

    def evaluation_stub(self, question, *args, **kwargs):
        return {
            "score": 72,
            "rating": "良好",
            "highlights": ["说明了基本思路"],
            "gaps": ["缺少故障场景"],
            "reference_answer": "参考答案",
            "should_followup": question.endswith("1 道测试题"),
        }

    def report_stub(self, *args, **kwargs):
        return {
            "overall_score": 72,
            "summary": "基础较好，故障处理仍需补强。",
            "strengths": ["基础回答完整"],
            "weaknesses": [
                {
                    "title": "故障处理",
                    "detail": "没有说明降级策略",
                    "suggestion": "完成一个失败重试 Demo",
                }
            ],
        }

    def test_user_api_key_settings(self):
        test_key = "sk-test-user-key"
        saved = self.client.put("/api/settings", json={"api_key": test_key})
        self.assertEqual(saved.status_code, 200)
        self.assertTrue(saved.json()["api_key_configured"])
        self.assertEqual(saved.json()["api_key_source"], "user")
        self.assertNotIn(test_key, saved.text)

        status = self.client.get("/api/system-status")
        self.assertTrue(status.json()["api_key_configured"])
        self.assertEqual(status.json()["api_key_source"], "user")
        self.assertNotIn(test_key, status.text)

        with patch("main.answer_from_snippets", return_value="ok"):
            tested = self.client.post("/api/system-status/test")
        self.assertEqual(tested.status_code, 200)
        self.assertTrue(tested.json()["ok"])

        cleared = self.client.put("/api/settings", json={"clear_api_key": True})
        self.assertEqual(cleared.status_code, 200)
        self.assertFalse(cleared.json()["api_key_configured"])
        self.assertEqual(cleared.json()["api_key_source"], "none")
        self.assertNotIn(test_key, cleared.text)

    def test_gap_analysis_cache_and_force_refresh(self):
        self.client.post(
            "/api/abilities",
            json={
                "kind": "skill",
                "name": "缓存测试技能",
                "description": "用于测试岗位分析缓存",
                "confirmed": True,
            },
        )
        gap_report = {
            "summary": "共识别 1 项岗位要求",
            "matched": [],
            "weak": [{"requirement": "测试要求", "evidence": "测试", "gap": "测试"}],
            "missing": [],
        }
        payload = {
            "jd_text": "熟悉缓存测试技能。",
            "target_position": "测试工程师",
        }
        with patch("main.analyze_gap", return_value=gap_report) as analyze_mock:
            first = self.client.post("/api/gap-analysis", json=payload)
            self.assertEqual(first.status_code, 200)
            self.assertFalse(first.json()["cached"])

            reused = self.client.post("/api/gap-analysis", json=payload)
            self.assertEqual(reused.status_code, 200)
            self.assertTrue(reused.json()["cached"])
            self.assertEqual(reused.json()["analysis_id"], first.json()["analysis_id"])
            self.assertEqual(analyze_mock.call_count, 1)

            refreshed = self.client.post(
                "/api/gap-analysis",
                json={**payload, "force_refresh": True},
            )
            self.assertEqual(refreshed.status_code, 200)
            self.assertFalse(refreshed.json()["cached"])
            self.assertEqual(analyze_mock.call_count, 2)

        history = self.client.get("/api/gap-analyses")
        self.assertEqual(history.status_code, 200)
        self.assertGreaterEqual(len(history.json()), 2)

    def test_dashboard_stats_and_task_status(self):
        created = self.client.post(
            "/api/tasks",
            json=[
                {
                    "title": "高优先级进行中任务",
                    "requirement": "Redis",
                    "output": "完成 Demo",
                    "status": "doing",
                    "priority": "high",
                },
                {
                    "title": "低优先级待开始任务",
                    "requirement": "Docker",
                    "output": "整理笔记",
                    "status": "todo",
                    "priority": "low",
                },
            ],
        )
        self.assertEqual(created.status_code, 201)
        first = created.json()[0]
        self.assertEqual(first["status"], "doing")
        self.assertFalse(first["done"])

        updated = self.client.put(
            f"/api/tasks/{first['id']}",
            json={"status": "done"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertTrue(updated.json()["done"])

        dashboard = self.client.get("/api/dashboard/stats")
        self.assertEqual(dashboard.status_code, 200)
        data = dashboard.json()
        self.assertEqual(len(data["ability_radar"]["categories"]), 8)
        self.assertGreaterEqual(data["summary"]["task_total"], 2)
        self.assertGreaterEqual(data["summary"]["task_done"], 1)
        self.assertGreaterEqual(data["task_progress"]["total"], 2)
        self.assertTrue(
            any(task["title"] == "低优先级待开始任务" for task in data["pending_tasks"])
        )

    def test_note_quiz_generation_and_grading(self):
        questions = [
            {
                "question": "测试回忆题",
                "reference": "测试参考答案",
                "source": "欢迎.md",
            }
        ]
        with (
            patch("main.generate_quiz", return_value=questions),
            patch(
                "main.grade_answer",
                return_value={
                    "score": 80,
                    "comment": "回答基本准确",
                    "correct": ["关键点"],
                    "missing": [],
                },
            ),
        ):
            generated = self.client.post(
                "/api/generate-quiz",
                json={"topic": "", "count": 3},
            )
            self.assertEqual(generated.status_code, 200)
            self.assertEqual(generated.json()["questions"][0]["question"], "测试回忆题")
            self.assertGreaterEqual(generated.json()["source_count"], 1)

            graded = self.client.post(
                "/api/grade-quiz-answer",
                json={
                    "question": "测试回忆题",
                    "answer": "我的回答",
                    "reference": "测试参考答案",
                },
            )
            self.assertEqual(graded.status_code, 200)
            self.assertEqual(graded.json()["score"], 80)

    def test_interview_flow_and_task_link(self):
        with (
            patch("main.generate_interview_question", side_effect=self.question_stub),
            patch("main.evaluate_interview_answer", side_effect=self.evaluation_stub),
            patch("main.generate_interview_report", side_effect=self.report_stub),
        ):
            created_ability = self.client.post(
                "/api/abilities",
                json={
                    "kind": "skill",
                    "name": "Python",
                    "description": "熟悉 Python 后端开发",
                    "confirmed": True,
                },
            )
            self.assertEqual(created_ability.status_code, 201)

            created = self.client.post(
                "/api/interviews",
                json={
                    "target_position": "Python 后端工程师",
                    "jd_text": "熟悉 Python、FastAPI 和故障处理。",
                    "focus": "fundamentals",
                    "question_count": 3,
                },
            )
            self.assertEqual(created.status_code, 201)
            session_id = created.json()["id"]
            self.assertGreaterEqual(len(created.json()["ability_snapshot"]), 1)

            first = self.client.post(f"/api/interviews/{session_id}/next-question")
            self.assertEqual(first.status_code, 201)
            first_id = first.json()["id"]
            duplicate = self.client.post(f"/api/interviews/{session_id}/next-question")
            self.assertEqual(duplicate.json()["id"], first_id)

            answered = self.client.post(
                f"/api/interviews/{session_id}/turns/{first_id}/answer",
                json={"answer": "我会用 FastAPI 实现接口并记录异常。"},
            )
            self.assertEqual(answered.status_code, 200)
            self.assertEqual(answered.json()["evaluation"]["score"], 72)
            self.assertEqual(
                self.client.post(f"/api/interviews/{session_id}/complete").status_code,
                400,
            )

            followup = self.client.post(
                f"/api/interviews/{session_id}/turns/{first_id}/followup"
            )
            self.assertEqual(followup.status_code, 201)
            followup_id = followup.json()["id"]
            self.assertEqual(
                self.client.post(
                    f"/api/interviews/{session_id}/turns/{followup_id}/answer",
                    json={"answer": "我会加入熔断和降级。"},
                ).status_code,
                200,
            )

            for _ in range(2):
                question = self.client.post(f"/api/interviews/{session_id}/next-question")
                self.assertEqual(question.status_code, 201)
                self.assertEqual(
                    self.client.post(
                        f"/api/interviews/{session_id}/turns/{question.json()['id']}/answer",
                        json={"answer": "完整回答测试。"},
                    ).status_code,
                    200,
                )

            completed = self.client.post(f"/api/interviews/{session_id}/complete")
            self.assertEqual(completed.status_code, 200)
            self.assertEqual(completed.json()["status"], "completed")
            self.assertEqual(completed.json()["report"]["overall_score"], 72)

            detail = self.client.get(f"/api/interviews/{session_id}")
            self.assertEqual(len(detail.json()["turns"]), 4)

            task = self.client.post(
                "/api/tasks",
                json=[
                    {
                        "title": "补强：故障处理",
                        "requirement": "故障处理",
                        "output": "完成一个失败重试 Demo",
                        "done": False,
                    }
                ],
            )
            self.assertEqual(task.status_code, 201)
            self.assertEqual(len(task.json()), 1)

            exported = self.client.get("/api/export-data").json()
            self.assertEqual(len(exported["interviews"]), 1)


if __name__ == "__main__":
    unittest.main()

import unittest

from fastapi.testclient import TestClient

from backend.config import MODELS, Settings
from backend.database import reader, ready
from backend.evaluate import evaluate
from backend.main import create_app
from backend.provider import Mock


class MongoTests(unittest.TestCase):
    def test_api(self):
        provider = Mock(
            {"outcome": "query", "query": {"metric": "net"}}, {"style": "statement"}
        )
        with TestClient(create_app(Settings(), provider)) as c:
            self.assertEqual(c.get("/api/health").status_code, 200)
            response = c.post(
                "/api/chat", json={"question": "Total recorded spend?"}
            ).json()
            self.assertEqual(response["model"], MODELS[0])
            self.assertTrue(response["mock"])
            self.assertTrue(response["conversation_id"])
            self.assertEqual(response["data"], [{"net": "151243580498.20"}])

    def test_conversation_mongo_mock(self):
        # Multi-turn follow-up and clarification resolution against real local MongoDB with Mock LLM
        provider = Mock(
            {
                "outcome": "query",
                "query": {
                    "metric": "orders",
                    "by": "all",
                    "filters": [
                        {"field": "creation_year", "op": "eq", "values": ["2014"]}
                    ],
                },
            },
            {"style": "statement", "focus": "orders"},
            {
                "outcome": "query",
                "query": {
                    "metric": "orders",
                    "by": "all",
                    "filters": [
                        {"field": "creation_year", "op": "eq", "values": ["2013"]}
                    ],
                },
            },
            {"style": "statement", "focus": "orders"},
            {
                "outcome": "clarify",
                "clarification": "Do you mean calendar year 2014 or a California fiscal year?",
            },
            {
                "outcome": "query",
                "query": {
                    "metric": "net",
                    "by": "all",
                    "filters": [
                        {
                            "field": "acquisition_type",
                            "op": "in",
                            "values": ["IT Goods", "IT Services"],
                        },
                        {"field": "creation_year", "op": "eq", "values": ["2014"]},
                    ],
                },
            },
            {"style": "statement", "focus": "net"},
        )
        with TestClient(create_app(Settings(), provider)) as c:
            r1 = c.post(
                "/api/chat",
                json={
                    "question": "How many purchase orders were created in calendar year 2014?"
                },
            ).json()
            cid = r1["conversation_id"]
            self.assertEqual(r1["data"], [{"orders": 70510}])

            # Follow-up with model switch retains conversation context
            r2 = c.post(
                "/api/chat",
                json={
                    "conversation_id": cid,
                    "question": "What about 2013?",
                    "model": MODELS[1],
                },
            ).json()
            self.assertEqual(r2["conversation_id"], cid)
            self.assertEqual(r2["model"], MODELS[1])
            self.assertTrue(r2["metadata"]["context_used"])
            self.assertEqual(r2["data"], [{"orders": 66541}])

            # Separate conversation for clarification resolution
            r3 = c.post(
                "/api/chat",
                json={"question": "What was the total IT spending in 2014?"},
            ).json()
            cid2 = r3["conversation_id"]
            self.assertNotEqual(cid2, cid)
            self.assertEqual(r3["status"], "clarify")

            r4 = c.post(
                "/api/chat",
                json={"conversation_id": cid2, "question": "Calendar year."},
            ).json()
            self.assertEqual(r4["status"], "success")
            self.assertTrue(r4["metadata"]["context_used"])
            self.assertEqual(r4["data"], [{"net": "1772860634.02"}])

            # Clear conversation
            deleted = c.delete(f"/api/conversations/{cid}").json()
            self.assertTrue(deleted["existed"])

    def test_evaluation(self):
        with reader() as client:
            ready(client.procurely)
            results = list(evaluate(client.procurely, Settings(), MODELS[0]))
            self.assertEqual(len(results), 24)
            for row in results:
                with self.subTest(case=row["id"]):
                    self.assertTrue(row["mock"] and row["passed"], row)

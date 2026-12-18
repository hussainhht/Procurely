"""Local scripted provider for the frontend walkthrough. No SDK calls."""

import json
from pathlib import Path

from backend.config import Settings
from backend.evaluate import IT, PLANS, f, q
from backend.main import create_app
from backend.query import Presentation

questions = json.loads(Path(__file__).with_name("questions.json").read_text("utf8"))
scripts = dict(zip(questions, [PLANS[1], PLANS[2], PLANS[3], PLANS[6]], strict=True))
scripts["Show spending by fiscal year."] = PLANS[4]
count = "How many orders in calendar year 2014?"
scripts[count] = q("orders", "all", f("creation_year", "2014"))


class Scripted:
    mock = True

    def generate(self, model, prompt, payload, schema):
        if schema is Presentation:
            return json.dumps({"style": "list"}), {}
        question = payload["question"]
        context = payload.get("context", {})
        plan = scripts.get(question)
        if (
            question == "What about 2013?"
            and context.get("last_query") == scripts[count]
        ):
            plan = q("orders", "all", f("creation_year", "2013"))
        if question == "IT spending in 2014?":
            return json.dumps(
                {
                    "outcome": "clarify",
                    "clarification": "Do you mean calendar year 2014 or a fiscal year?",
                }
            ), {}
        if (
            question == "Calendar year."
            and context.get("pending_clarification", {}).get("original_question")
            == "IT spending in 2014?"
        ):
            plan = q("net", "all", IT, f("creation_year", "2014"))
        result = (
            {"outcome": "query", "query": plan} if plan else {"outcome": "unsupported"}
        )
        return json.dumps(result), {}


app = create_app(Settings(live=False), Scripted())

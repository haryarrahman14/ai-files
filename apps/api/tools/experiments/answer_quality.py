"""Experiment 4: how good are the answers? An LLM judge scores faithfulness and answer relevance.

The question. Retrieval metrics say whether the right chunk reached the model, not whether the model used it well.
Two classic RAG measures cover that:

- faithfulness: is every claim in the answer supported by the retrieved chunks? (a low score means the model
  added something the documents do not say: a hallucination)
- answer relevance: does the answer address what the customer asked? (a low score means it drifted or dodged)

No one has hand-written reference answers here, so a second model judges each answer against the chunks it was
given. The judge runs at temperature 0 and must reply with JSON: two scores from 1 to 5 and one short reason.

How to run (Postgres from `make db`; models from apps/api/.env; 41 answers + 41 judge calls):

    cd apps/api && set -a && source .env && set +a
    uv run python tools/eval_retrieval.py      # indexes the corpus into the TEST database (aifiles_test)
    uv run --group experiments python tools/experiments/answer_quality.py [--judge MODEL] [--limit N]

The judge defaults to GUARD_MODEL (a different model than the one answering, so it does not grade its own work).
It only reads the test database. (It does not index the corpus itself: Langfuse runs the experiment on an event
loop of its own, and connections opened on another loop cannot be reused there.)

With Langfuse. When LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set (see `make langfuse` in the README), the
questions are uploaded as the dataset "ai-files-answers" and this run becomes an experiment on it: one trace per
question (the full ask graph: retrieval, generation, tokens) with its two scores, side by side with earlier runs
in the UI under Datasets. Without Langfuse the same run happens locally. Either way it prints a table.

How to read the result. Mean scores near 5 are the goal; look at the listed low ones, which say why. A judge is a
model too: read a few of its reasons before trusting the averages, and keep the judge fixed when you compare runs.
"""

import argparse
import asyncio
import json
import re
import statistics
import sys

import corpus  # noqa: F401  (points the app at the test database)
from eval_data import QUESTIONS
from langfuse import Evaluation, Langfuse
from langfuse.langchain import CallbackHandler
from metrics import table

from app.features.chat.graph import AskContext, ask_graph
from app.features.chat.retrieval import ChunkRetriever
from app.platform.config import settings
from app.platform.db import Session
from app.platform.llm import LLM

DATASET = "ai-files-answers"
JUDGE_PROMPT = """You grade one answer of a customer-service assistant that may only use the given documents.

Score two things from 1 (worst) to 5 (best):
- faithfulness: every claim in the answer is supported by the documents. Saying the documents do not cover
  something is faithful. Anything stated that the documents do not say lowers the score.
- relevance: the answer addresses the customer's question directly and completely.

Reply with JSON only: {"faithfulness": <1-5>, "relevance": <1-5>, "reason": "<one short sentence>"}"""


def judge_messages(question: str, documents: list[str], answer: str) -> list[dict]:
    chunks = "\n\n".join(f"[{i}] {text}" for i, text in enumerate(documents, 1))
    content = f"<documents>\n{chunks}\n</documents>\n\n<question>{question}</question>\n\n<answer>{answer}</answer>"
    return [{"role": "system", "content": JUDGE_PROMPT}, {"role": "user", "content": content}]


def parse_verdict(reply: str) -> dict:
    """The first JSON object in the reply; scores outside 1..5 or a reply without JSON count as 0 (unjudged)."""
    match = re.search(r"\{.*\}", reply, re.DOTALL)
    try:
        verdict = json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        verdict = {}

    def score(key: str) -> int:
        value = verdict.get(key)
        return value if isinstance(value, int) and 1 <= value <= 5 else 0

    return {"faithfulness": score("faithfulness"), "relevance": score("relevance"), "reason": verdict.get("reason", "")}


class Judge:
    def __init__(self, llm: LLM, model: str) -> None:
        self.chat = llm.chat_model(model, temperature=0, max_tokens=1024)

    async def __call__(self, *, input, output, **kwargs) -> list[Evaluation]:
        """A Langfuse evaluator: one judge call, two scores."""
        reply = await self.chat.ainvoke(judge_messages(input["question"], output["documents"], output["answer"]))
        verdict = parse_verdict(reply.text)
        return [
            Evaluation(name=name, value=verdict[name], comment=verdict["reason"])
            for name in ("faithfulness", "relevance")
        ]


def answerer(llm: LLM, traced: bool):
    async def task(*, item, **kwargs) -> dict:
        """A Langfuse task: one question through the real ask graph. Under an experiment, the LangChain callback
        attaches the graph's runs to the item's trace."""
        question = item["input"]["question"] if isinstance(item, dict) else item.input["question"]
        config = {"callbacks": [CallbackHandler()], "run_name": "ask"} if traced else {}
        async with Session() as session:
            state = await ask_graph.ainvoke(
                {"question": question, "history": []},
                config=config,
                context=AskContext(llm=llm, retriever=ChunkRetriever(session=session, llm=llm)),
            )
        return {"answer": state["answer"], "documents": [d.page_content for d in state["documents"]]}

    return task


def langfuse_client() -> Langfuse | None:
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return None
    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        base_url=settings.langfuse_base_url,
    )


def upload_dataset(langfuse: Langfuse, questions: list[tuple[str, list[str]]]) -> None:
    """Create the dataset once; items have fixed ids, so uploading again updates them instead of adding copies."""
    try:
        langfuse.get_dataset(DATASET)
    except Exception:  # not found
        langfuse.create_dataset(name=DATASET, description="tools/eval_data.py QUESTIONS, answered from the documents")
    for i, (question, expect) in enumerate(questions):
        langfuse.create_dataset_item(
            dataset_name=DATASET, id=f"question-{i:02d}", input={"question": question}, metadata={"expect": expect}
        )


async def run_locally(task, judge, questions) -> list[tuple[str, dict, list[Evaluation]]]:
    results = []
    for question, _ in questions:
        item = {"input": {"question": question}}
        output = await task(item=item)
        results.append((question, output, await judge(input=item["input"], output=output)))
    return results


def report(results: list[tuple[str, dict, list[Evaluation]]], answer_model: str, judge_model: str) -> None:
    scores = {
        name: [e.value for _, _, evals in results for e in evals if e.name == name]
        for name in ("faithfulness", "relevance")
    }
    rows = [
        [
            name,
            f"{statistics.mean(values):.2f}",
            str(sum(v == 5 for v in values)),
            str(sum(0 < v <= 3 for v in values)),
            str(values.count(0)),
        ]
        for name, values in scores.items()
    ]
    print(f"answers by {answer_model}, judged by {judge_model}, {len(results)} questions\n")
    print(table(["score (1-5)", "mean", "5s", "3 or lower", "unjudged"], rows))
    low = [(q, e) for q, _, evals in results for e in evals if 0 < e.value <= 3]
    print("\n3 or lower:\n" + ("\n".join(f"{e.name} {e.value}  {q}  ({e.comment})" for q, e in low) or "(none)"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--judge", default=settings.guard_model or settings.llm_model)
    parser.add_argument("--limit", type=int, default=len(QUESTIONS))
    args = parser.parse_args()
    questions = QUESTIONS[: args.limit]

    llm = LLM()
    judge = Judge(llm, args.judge)
    langfuse = langfuse_client()
    if langfuse is None:
        print("Langfuse not configured: running locally\n", file=sys.stderr)
        results = asyncio.run(run_locally(answerer(llm, traced=False), judge, questions))
    else:
        upload_dataset(langfuse, questions)
        dataset = langfuse.get_dataset(DATASET)
        items = [item for item in dataset.items if item.id in {f"question-{i:02d}" for i in range(len(questions))}]
        experiment = langfuse.run_experiment(
            name="answer-quality",
            description=f"{settings.llm_model} answers, {args.judge} judges",
            data=items,
            task=answerer(llm, traced=True),
            evaluators=[judge],
            max_concurrency=4,
            metadata={"answer_model": settings.llm_model, "judge_model": args.judge},
        )
        langfuse.flush()
        results = [(r.item.input["question"], r.output, r.evaluations) for r in experiment.item_results]
        print(f"Langfuse experiment run: {experiment.run_name}\n", file=sys.stderr)
    report(results, settings.llm_model, args.judge)


if __name__ == "__main__":
    main()

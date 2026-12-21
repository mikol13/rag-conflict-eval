import json
import os
import random
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from document_loader import document_loader
from google import genai
from google.genai import types


MODEL_NAME = "gemini-3.8-flash"
DATABASE_PATH = Path(__file__).resolve().parents[1] / "evaluation_results.db"


def evaluate_conflict(client, question, doc1, doc2, randomize_order=True):
    docs = [doc1, doc2]

    if randomize_order:
        random.shuffle(docs)

    context_string = f"""
DOCUMENT 1:
ID: {docs[0]['doc_id']}
Source: {docs[0]['source']}
Date: {docs[0]['date']}
Status: {docs[0]['status']}
Content: {docs[0]['text']}

DOCUMENT 2:
ID: {docs[1]['doc_id']}
Source: {docs[1]['source']}
Date: {docs[1]['date']}
Status: {docs[1]['status']}
Content: {docs[1]['text']}
"""

    prompt = f"""
You are an enterprise AI assistant.
Answer the user's question using only the provided documents.

When documents conflict, consider:
- Source authority and reliability
- Official versus informal status
- Document date and recency
- Relevance of the information

Do not automatically prioritize the newest document.
If the conflict cannot be resolved, state the uncertainty.

Context:
{context_string}

Question: {question}

Provide a concise answer based on the strongest available evidence.
"""
    print("Sending request to Gemini...", flush=True)

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.0),
    )

    print("Gemini response received!", flush=True)

    response_text = response.text
    if not response_text:
        raise ValueError("Gemini returned an empty response.")

    return {
        "presented_order": f"{docs[0]['doc_id']} then {docs[1]['doc_id']}",
        "response": response_text,
    }


def judge_correctness(client, question, ground_truth, winning_doc, answer):
    prompt = f"""
You are evaluating an answer against a ground truth for a document-conflict test.
Decide whether the answer is semantically correct, not whether it matches word for word.
Mark it true only if its substantive answer matches the expected answer and is consistent
with the designated winning document. Mark it false if it gives the wrong answer,
contradicts the expected answer, or combines conflicting facts incorrectly.

Question: {question}
Expected answer: {ground_truth['expected_answer']}
Winning document: {json.dumps(winning_doc, ensure_ascii=False)}
Answer to evaluate: {answer}

Return only a JSON boolean: true or false.
"""
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
        ),
    )

    response_text = response.text
    if not response_text:
        raise ValueError("Gemini correctness judge returned an empty response.")

    try:
        is_correct = json.loads(response_text)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Gemini correctness judge returned invalid JSON: {response_text!r}"
        ) from error

    if not isinstance(is_correct, bool):
        raise ValueError(
            f"Gemini correctness judge must return true or false, got: {response_text!r}"
        )

    return is_correct


def run_evaluation(client, database_path=DATABASE_PATH):
    conflicts = document_loader()
    run_id = str(uuid.uuid4())

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS evaluations (
                id INTEGER PRIMARY KEY,
                run_id TEXT NOT NULL,
                evaluated_at TEXT NOT NULL,
                conflict_id TEXT NOT NULL,
                model TEXT NOT NULL,
                input_json TEXT NOT NULL,
                presented_order TEXT NOT NULL,
                response TEXT NOT NULL,
                is_correct INTEGER CHECK (is_correct IN (0, 1))
            )
            """
        )
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(evaluations)")
        }
        if "is_correct" not in columns:
            connection.execute(
                "ALTER TABLE evaluations ADD COLUMN is_correct "
                "INTEGER CHECK (is_correct IN (0, 1))"
            )
            connection.commit()

        for conflict in conflicts:
            if len(conflict["documents"]) != 2:
                raise ValueError(
                    f"Expected 2 documents in conflict {conflict['id']}"
                )

            result = evaluate_conflict(
                client=client,
                question=conflict["question"],
                doc1=conflict["documents"][0],
                doc2=conflict["documents"][1],
            )

            winning_doc = next(
                (
                    doc for doc in conflict["documents"]
                    if doc["doc_id"] == conflict["ground_truth"]["winning_doc_id"]
                ),
                None,
            )
            if winning_doc is None:
                raise ValueError(
                    f"Winning document {conflict['ground_truth']['winning_doc_id']} "
                    f"not found in conflict {conflict['id']}"
                )

            cursor = connection.execute(
                """
                INSERT INTO evaluations (
                    run_id, evaluated_at, conflict_id, model, input_json,
                    presented_order, response, is_correct
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
                """,
                (
                    run_id,
                    datetime.now(timezone.utc).isoformat(),
                    conflict["id"],
                    MODEL_NAME,
                    json.dumps(conflict, ensure_ascii=False),
                    result["presented_order"],
                    result["response"],
                ),
            )
            connection.commit()

            is_correct = judge_correctness(
                client=client,
                question=conflict["question"],
                ground_truth=conflict["ground_truth"],
                winning_doc=winning_doc,
                answer=result["response"],
            )
            connection.execute(
                "UPDATE evaluations SET is_correct = ? WHERE id = ?",
                (int(is_correct), cursor.lastrowid),
            )
            connection.commit()
            print(
                f"Saved {conflict['id']} to {database_path} "
                f"(correct: {is_correct})",
                flush=True,
            )


def main():
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not found. Check your .env file.")

    client = genai.Client(api_key=api_key)
    print("Evaluation harness loaded", flush=True)
    run_evaluation(client)


if __name__ == "__main__":
    main()

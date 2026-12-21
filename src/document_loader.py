import json
from pathlib import Path

FILENAME = Path(__file__).resolve().parents[1] / "data/sample_conflicts.json"


def document_loader():
    with open(FILENAME, "r", encoding="utf-8") as f:
        items = json.load(f)

    base = []
    for item in items:
        base.append({
            "id": item["id"],
            "category": item["category"],
            "conflict_type": item["conflict_type"],
            "question": item["question"],
            "documents": item["documents"],
            "ground_truth": item["ground_truth"],
        })

    return base

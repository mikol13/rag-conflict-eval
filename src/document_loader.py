import json

def document_loader():
    with open("data/sample_conflicts.json", "r", encoding="utf-8") as f:
        return json.load(f)

print(document_loader())
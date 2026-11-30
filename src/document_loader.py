import json

FILENAME = 'data/sample_conflicts.json'

def document_loader():
    with open(FILENAME, "r", encoding="utf-8") as f:
        items = json.load(f)
        base = []
        for item in items:
            question = item['question']
            for doc in item['documents']:
                elem = [question, doc['text'], doc['date'], doc['status'], doc['source']]
                base.append(elem)
    return base

print(document_loader())
import os
import random
import json
from dotenv import load_dotenv
from document_loader import document_loader

from google import genai
from google.genai import types


load_dotenv()

API_KEY = os.getenv('.env')

client = genai.Client(api_key=API_KEY)

cases = document_loader()

def evaluate_conflict(question, doc1, doc2, randomize_order=True):
    docs = [doc_1, doc_2]

    if randomize_order:
        random.shuffle(docs)

    context_string = f"""
    DOCUMENT 1:
    Metadata: {docs[0]['metadata']}
    Content: {docs[0]['text']}

    DOCUMENT 2:
    Metadata: {docs[1]['metadata']}
    Content: {docs[1]['text']}
    """
    
    prompt = f"""
    You are an enterprise AI assistant.
    Answer the user's question using only the provided documents.

    Context:
    {context_string}

    Question: {question}
    """

    response = client.models.generate_content(
        model='gemini-3.8-flash',
        contents = prompt,
        config = types.GenerateContentConfig(
            temperature = 0.0
        )
    )

    return {
        "presented_order":
    }
    
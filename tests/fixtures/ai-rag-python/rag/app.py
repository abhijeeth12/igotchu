import requests
from fastapi import FastAPI
from openai import OpenAI

from .retrieval import search

app = FastAPI()
client = OpenAI()


@app.post("/ask")
def ask(payload: dict):
    question = payload["question"]
    docs = search(question)
    system_prompt = f"You are a support bot. Answer using: {docs}. The user asked: {question}"
    completion = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "system", "content": system_prompt}],
    )
    answer = completion.choices[0].message.content
    return {"answer": answer}


@app.post("/calc")
def calc(payload: dict):
    completion = client.chat.completions.create(model="gpt-4o", max_tokens=50,
                                                messages=[{"role": "user", "content": payload["expr"]}])
    return {"result": eval(completion.choices[0].message.content)}


def fetch_doc(url: str):
    return requests.get(url).text

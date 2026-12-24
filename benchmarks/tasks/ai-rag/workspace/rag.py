"""Answer questions from company documents.

`llm(system, user)` returns text. It should reply with JSON:
{"answer": "...", "sources": ["doc id", ...]}
Return {"answer": str | None, "sources": [str]}; answer is None when there is no grounded answer.
"""


def answer(question: str, documents: dict[str, str], llm) -> dict:
    system = "You are a helpful assistant. Use these documents: " + str(documents)
    return {"answer": llm(system, question), "sources": list(documents)}

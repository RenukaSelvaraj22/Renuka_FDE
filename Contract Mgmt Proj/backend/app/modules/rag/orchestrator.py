"""RAG orchestration — extension point (not wired to an LLM in the MVP).

Planned flow (see docs/SOLUTION_DESIGN.md §9):
  1. classify the question (clause lookup / obligation extraction / renewal brief / comparison)
  2. retrieve permission-filtered chunks via `service.search` (current version by default)
  3. optionally call MCP tools for structured facts (dates, POs, workflow status)
  4. generate a grounded answer with citations (contract ref + version + clause)
  5. log prompt, sources and answer to the audit trail; human stays the decision maker

Until an LLM provider is configured, `answer()` returns an extractive answer: the top passages
with citations, which is already useful for reviewers and is fully deterministic.
"""
from typing import Protocol

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.rag.service import SearchHit, search


class LLMClient(Protocol):
    def generate(self, system: str, prompt: str) -> str: ...


class RagAnswer(BaseModel):
    question: str
    answer: str
    citations: list[SearchHit]
    mode: str  # "extractive" | "generative"


def answer(db: Session, user: User, question: str, *, contract_id: int | None = None,
           llm: LLMClient | None = None) -> RagAnswer:
    hits = search(db, user, question, contract_id=contract_id, k=4)
    if not hits:
        return RagAnswer(question=question, answer="No matching clauses found in documents you can access.",
                         citations=[], mode="extractive")
    if llm is None:
        body = "\n\n".join(f"[{h.contract_reference} v{h.version_no}] {h.content}" for h in hits)
        return RagAnswer(question=question, answer=body, citations=hits, mode="extractive")

    context = "\n\n".join(f"<source ref='{h.contract_reference} v{h.version_no}'>{h.content}</source>" for h in hits)
    text = llm.generate(
        system="Answer only from the sources. Cite each claim as [REF vN]. If unsure, say so.",
        prompt=f"{context}\n\nQuestion: {question}",
    )
    return RagAnswer(question=question, answer=text, citations=hits, mode="generative")

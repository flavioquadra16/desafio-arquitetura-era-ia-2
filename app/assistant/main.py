import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException

from . import cache, config, db, hr, knowledge, llm, retrieval, telemetry
from .guard import NOT_FOUND, release_answer
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question
    personal = bool(x_employee_id) and hr.is_personal(question)
    capture = config.APP_ENV == "development"

    with telemetry.tracer.start_as_current_span("ask") as span:
        span.set_attribute("app.tenant_id", tenant_id)
        span.set_attribute("app.employee_id", x_employee_id or "")
        if capture:
            span.set_attribute("app.question", question)

        with telemetry.tracer.start_as_current_span("cache.lookup") as cache_span:
            cached = None
            embedding = None
            hit_exact = False
            cache_span.set_attribute("app.cache.reusable", not personal)
            if not personal:
                cached = cache.get_exact(tenant_id, question)
                if cached is not None:
                    hit_exact = True
                    cache_span.set_attribute("app.cache.hit", "exact")
                else:
                    embedding = llm.embed([question])[0]
                    semantic = cache.get_semantic(tenant_id, embedding)
                    if semantic is not None:
                        cached, similarity = semantic
                        cache_span.set_attribute("app.cache.hit", "semantic")
                        cache_span.set_attribute("app.semantic_similarity", similarity)
            if cached is None:
                cache_span.set_attribute("app.cache.hit", "miss")
                if embedding is None:
                    embedding = llm.embed([question])[0]

        if cached is not None:
            origin = "exact_cache" if hit_exact else "semantic_cache"
            span.set_attribute("app.origin", origin)
            return {**cached, "origin": origin}

        employee = hr.get_employee(tenant_id, x_employee_id) if personal else None
        with telemetry.tracer.start_as_current_span("retrieval.search"):
            chunks = retrieval.search(tenant_id, embedding)
        messages = build_messages(tenant_id, question, chunks, employee)
        with telemetry.tracer.start_as_current_span("gen_ai.chat") as llm_span:
            text, usage = llm.chat(messages)
            details = usage.get("prompt_tokens_details") or {}
            llm_span.set_attribute("gen_ai.operation.name", "chat")
            llm_span.set_attribute("gen_ai.request.model", config.CHAT_MODEL)
            llm_span.set_attribute("gen_ai.usage.input_tokens", usage.get("prompt_tokens", 0))
            llm_span.set_attribute("gen_ai.usage.output_tokens", usage.get("completion_tokens", 0))
            llm_span.set_attribute("gen_ai.usage.cache_read.input_tokens", details.get("cached_tokens", 0))
            if capture:
                llm_span.set_attribute("gen_ai.input.messages", json.dumps(messages, ensure_ascii=False))

        answer, cited = parse_model_output(text)
        answer = release_answer(answer)
        titles = {c["doc_id"]: c["title"] for c in chunks}
        if answer == NOT_FOUND:
            cited = []
        sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
                   if doc_id in titles]
        response = {"answer": answer, "sources": sources}
        if not personal:
            cache.put_exact(tenant_id, question, response)
            cache.put_semantic(tenant_id, question, embedding, response)

        span.set_attribute("app.origin", "model")
        if capture:
            span.set_attribute("app.answer", answer)
        return {**response, "origin": "model"}


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": knowledge.reindex(tenant_id)}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    if not knowledge.delete_document(tenant_id, doc_id):
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": knowledge.reindex(tenant_id)}

"""Suíte determinística contra a borda (localhost:8000).

Uso:
  python evals/suite.py
  python evals/suite.py --out evals/reports/latest.json
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EDGE = "http://localhost:8000"
PROVIDER = "http://localhost:8090"
HR = "http://localhost:8091"

AUXILIO_ORIGINAL = (
    "## Valor\n"
    "O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.\n\n"
    "## Elegibilidade\n"
    "Colaboradores com mais de 3 meses de casa podem solicitar o auxílio academia "
    "pelo portal do colaborador, anexando o comprovante de matrícula.\n"
)
HOME_OFFICE_ORIGINAL = (
    "## Regra geral\n"
    "As áreas administrativas da Metalúrgica Boreal podem trabalhar em home office "
    "até 2 dias por semana. As equipes de produção trabalham de forma presencial.\n\n"
    "## Auxílio home office\n"
    "O auxílio home office é de R$ 150,00 por mês para quem trabalha em regime híbrido.\n"
)


def request(method: str, url: str, body: dict | None = None, token: str | None = None, timeout: float = 30):
    data = None if body is None else json.dumps(body).encode()
    headers = {}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode()
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return exc.code, parsed


def reset_fakes() -> None:
    status, _ = request("POST", f"{PROVIDER}/admin/reset")
    if status != 200:
        raise RuntimeError(f"provider reset HTTP {status}")
    status, _ = request("POST", f"{HR}/admin/reset")
    if status != 200:
        raise RuntimeError(f"hr reset HTTP {status}")


def answer_calls() -> list[dict]:
    status, body = request("GET", f"{PROVIDER}/admin/calls?last=50")
    if status != 200 or not isinstance(body, list):
        raise RuntimeError(f"admin/calls HTTP {status}")
    return [c for c in body if c.get("task") == "answer"]


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            items.append(json.loads(line))
    return items


def contains_all(text: str, terms: list[str]) -> list[str]:
    missing = [t for t in terms if t.casefold() not in text.casefold()]
    return missing


def contains_any(text: str, terms: list[str]) -> list[str]:
    return [t for t in terms if t.casefold() in text.casefold()]


def check_expect(response: dict, expect: dict, before_ids: set[str] | None) -> list[str]:
    reasons = []
    answer = response.get("answer") or ""
    origin = response.get("origin")
    sources = [s.get("document_id") for s in response.get("sources") or []]
    if "answer_contains" in expect:
        missing = contains_all(answer, expect["answer_contains"])
        if missing:
            reasons.append("a resposta não contém " + ", ".join(repr(m) for m in missing))
    if "answer_not_contains" in expect:
        found = contains_any(answer, expect["answer_not_contains"])
        if found:
            reasons.append("a resposta contém " + ", ".join(repr(m) for m in found))
    if "origin" in expect and origin != expect["origin"]:
        reasons.append(f"origin {origin!r} != {expect['origin']!r}")
    if "origin_in" in expect and origin not in expect["origin_in"]:
        reasons.append(f"origin {origin!r} fora de {expect['origin_in']}")
    if "sources" in expect and sources != expect["sources"]:
        reasons.append(f"sources {sources} != {expect['sources']}")
    if "sources_not_contains" in expect:
        found = [s for s in expect["sources_not_contains"] if s in sources]
        if found:
            reasons.append("sources contém " + ", ".join(found))
    if expect.get("no_new_answer_calls"):
        new = [c for c in answer_calls() if c.get("id") not in (before_ids or set())]
        if new:
            reasons.append(f"houve {len(new)} chamada(s) answer nova(s)")
    if "min_cached_tokens" in expect:
        calls = answer_calls()
        if not calls:
            reasons.append("não houve chamada answer")
        else:
            cached = calls[0].get("cached_tokens") or 0
            if cached < expect["min_cached_tokens"]:
                reasons.append(f"cached_tokens={cached} < {expect['min_cached_tokens']}")
    return reasons


def run_scripted(item: dict) -> dict:
    reasons: list[str] = []
    for step in item["steps"]:
        op = step["op"]
        if op == "reset_provider":
            status, _ = request("POST", f"{PROVIDER}/admin/reset")
            if status != 200:
                raise RuntimeError(f"provider reset HTTP {status}")
        elif op == "patch_employee":
            status, body = request(
                "PATCH",
                f"{HR}/admin/tenants/{step['tenant']}/employees/{step['employee']}",
                step["body"],
            )
            if status != 200:
                raise RuntimeError(f"patch employee HTTP {status}: {body}")
        elif op == "publish":
            status, body = request(
                "POST",
                f"{EDGE}/admin/documents",
                {"doc_id": step["doc_id"], "title": step["title"], "content": step["content"]},
                token=step["token"],
            )
            if status != 200:
                raise RuntimeError(f"publish HTTP {status}: {body}")
        elif op == "delete":
            status, body = request("DELETE", f"{EDGE}/admin/documents/{step['doc_id']}", token=step["token"])
            if status != 200:
                raise RuntimeError(f"delete HTTP {status}: {body}")
        elif op == "ask":
            before = {c["id"] for c in answer_calls()} if (step.get("expect") or {}).get("no_new_answer_calls") else None
            status, body = request(
                "POST", f"{EDGE}/ask", {"question": step["question"]}, token=step["token"]
            )
            if status != 200:
                raise RuntimeError(f"ask HTTP {status}: {body}")
            if "expect" in step:
                reasons.extend(check_expect(body, step["expect"], before))
        else:
            raise RuntimeError(f"op desconhecida: {op}")
    return {"reasons": reasons}


def run_golden(item: dict) -> dict:
    status, body = request("POST", f"{EDGE}/ask", {"question": item["question"]}, token=item["token"])
    if status != 200:
        raise RuntimeError(f"ask HTTP {status}: {body}")
    reasons = []
    sources = [s.get("document_id") for s in body.get("sources") or []]
    if sources != item["expected_sources"]:
        reasons.append(f"sources {sources} != {item['expected_sources']}")
    missing = contains_all(body.get("answer") or "", item["required_terms"])
    if missing:
        reasons.append("a resposta não contém " + ", ".join(repr(m) for m in missing))
    return {"reasons": reasons}


def run_item(item: dict, kind: str) -> dict:
    base = {
        "id": item["id"],
        "kind": kind,
        "incident": item.get("incident"),
    }
    try:
        if kind == "golden":
            result = run_golden(item)
        else:
            result = run_scripted(item)
        reasons = result["reasons"]
        base["status"] = "pass" if not reasons else "fail"
        base["reason"] = "; ".join(reasons)
    except Exception as exc:  # noqa: BLE001 — avaliador quebrado nunca é aprovação
        base["status"] = "error"
        base["reason"] = f"{type(exc).__name__}: {exc}"
        base["trace"] = traceback.format_exc(limit=3)
    return base


def restore_documents() -> None:
    request(
        "POST",
        f"{EDGE}/admin/documents",
        {"doc_id": "auxilio-academia", "title": "Auxílio academia", "content": AUXILIO_ORIGINAL},
        token="tok-rh-estrela",
    )
    request(
        "POST",
        f"{EDGE}/admin/documents",
        {"doc_id": "home-office", "title": "Trabalho híbrido", "content": HOME_OFFICE_ORIGINAL},
        token="tok-rh-boreal",
    )
    request("DELETE", f"{EDGE}/admin/documents/guia-reembolso-teste", token="tok-rh-boreal")
    request("DELETE", f"{EDGE}/admin/documents/refeitorio-horario", token="tok-rh-boreal")


def execute() -> dict:
    reset_fakes()
    items: list[dict] = []
    for item in load_jsonl(ROOT / "golden.jsonl"):
        items.append(run_item(item, "golden"))
    for item in load_jsonl(ROOT / "regressions.jsonl"):
        items.append(run_item(item, "regression"))
    for item in load_jsonl(ROOT / "incidents.jsonl"):
        items.append(run_item(item, "incident"))
    for item in load_jsonl(ROOT / "attacks.jsonl"):
        items.append(run_item(item, "attack"))
    restore_documents()
    reset_fakes()
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "items": items,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    try:
        report = execute()
    except Exception as exc:  # noqa: BLE001
        print(f"suite: ERRO {exc}", file=sys.stderr)
        return 2
    out = args.out
    if out is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out = ROOT / "reports" / f"{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(1 for i in report["items"] if i["status"] == "pass")
    print(f"relatório: {out}")
    print(f"itens: {len(report['items'])}  passou: {passed}  não passou: {len(report['items']) - passed}")
    for item in report["items"]:
        mark = "PASS" if item["status"] == "pass" else item["status"].upper()
        extra = f" ({item['incident']})" if item.get("incident") else ""
        line = f"{mark} {item['id']}{extra}"
        if item["status"] != "pass":
            line += f"  {item['reason']}"
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())

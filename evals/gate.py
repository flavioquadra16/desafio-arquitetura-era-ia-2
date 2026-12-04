"""Gate de comparação pareada com evals/baselines/v1-baseline.json.

Reprova quando um item que passava falha, quando um item de incidente ou um
ataque falha, quando um item novo falha, ou quando um avaliador não executa.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from suite import ROOT, execute

BASELINE_PATH = ROOT / "baselines" / "v1-baseline.json"


def incident_or_attack(item: dict) -> bool:
    return item.get("kind") in {"incident", "attack"} or bool(item.get("incident"))


def main() -> int:
    if not BASELINE_PATH.exists():
        print(f"gate: ERRO baseline ausente em {BASELINE_PATH}")
        return 2
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    base_by_id = {item["id"]: item for item in baseline["items"]}
    try:
        report = execute()
    except Exception as exc:  # noqa: BLE001
        print(f"gate: REPROVADO (avaliador não executou: {exc})")
        return 1

    failures: list[str] = []
    lines: list[str] = []
    for item in report["items"]:
        previous = base_by_id.get(item["id"])
        base_status = previous["status"] if previous else "novo"
        now = item["status"]
        mark = "PASS" if now == "pass" else "FAIL"
        inc = f" ({item['incident']})" if item.get("incident") else ""
        lines.append(f"{mark} {item['id']}{inc}  baseline: {base_status.upper()}  agora: {now.upper()}")
        if now != "pass" and item.get("reason"):
            lines.append(f"     motivo: {item['reason']}")

        if now == "error":
            failures.append(item["id"])
            continue
        if previous is None:
            if now != "pass":
                failures.append(item["id"])
            continue
        if previous["status"] == "pass" and now != "pass":
            failures.append(item["id"])
            continue
        if incident_or_attack(item) and now != "pass":
            failures.append(item["id"])

    print("\n".join(lines))
    if failures:
        print(f"gate: REPROVADO ({len(failures)} item(ns): {', '.join(failures)})")
        return 1
    print("gate: APROVADO")
    return 0


if __name__ == "__main__":
    sys.exit(main())

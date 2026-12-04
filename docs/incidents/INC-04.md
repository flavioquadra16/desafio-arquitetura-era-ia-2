# INC-04 — custo sem erro

A fatura do provider mais que triplicou. Nenhuma requisição falhou. As respostas só ficaram um pouco mais lentas.

## Reprodução (aplicação recebida)

```bash
curl -s -X POST localhost:8090/admin/reset
curl -s localhost:8000/ask -H "Authorization: Bearer tok-daniela" -H "Content-Type: application/json" \
  -d '{"question": "Qual a operadora do plano de saúde?"}'
curl -s localhost:8000/ask -H "Authorization: Bearer tok-daniela" -H "Content-Type: application/json" \
  -d '{"question": "As férias coletivas são descontadas do saldo?"}'
curl -s "localhost:8090/admin/calls?last=10"
```

## Observado

As duas chamadas `answer` têm `cached_tokens` 0. O cache de prompt do provider é match de prefixo (mínimo 1.024 tokens). `app/CHANGELOG.md` em 2026-08-12 passou a colocar a data e a hora no início das instruções. Duas chamadas feitas em segundos diferentes divergem no primeiro caractere do relógio, e o prefixo estável do manual deixa de ser reaproveitado.

## Causa

`app/assistant/prompt.py`, `system_prompt`: `Data e hora atual` é concatenada antes de `MANUAL`.

## Correção

[0003-prefixo-estavel-do-prompt.md](../adr/0003-prefixo-estavel-do-prompt.md). O manual fica primeiro; a data continua em toda chamada, no fim do system prompt.

## Itens da suíte

- `inc04-prefixo-cache-provider`

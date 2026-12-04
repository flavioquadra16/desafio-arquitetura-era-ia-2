# INC-06 — dados pessoais na telemetria

A auditoria achou CPF e salário nos traces. O suporte precisa ver o que o assistente recebeu; o DPO precisa que CPF e salário não fiquem no Jaeger.

## Reprodução (aplicação recebida)

```bash
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" \
  -d '{"question": "Quantos dias de férias eu tenho?"}'
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=20"
```

## Observado

O trace do serviço `vereda-assistant` (exportado direto para o Jaeger) tem, no span `ask`, `app.question`, `app.prompt` e `app.answer`. Em `app.prompt` está o bloco do colaborador montado em `prompt.py` (`employee_block`): CPF no formato `000.000.000-00` e salário (`R$ 4.850,00` para a Ana). A pergunta também fica no trace em qualquer ambiente. Não há Collector no meio.

## Causa

`app/assistant/main.py` grava pergunta, prompt e resposta em todo ambiente. `app/assistant/telemetry.py` exporta para `OTEL_EXPORTER_OTLP_ENDPOINT`, e o compose apontava esse endpoint para o Jaeger. O bloco em `app/assistant/prompt.py` inclui CPF e salário porque o modelo precisa do saldo — e esse texto ia inteiro para o trace.

## Correção

[0005-telemetria-e-redacao.md](../adr/0005-telemetria-e-redacao.md).

## Itens da suíte

INC-06 é verificado no Jaeger pelo roteiro (CPF, salários e, em production, o texto da pergunta). Não há item determinístico na suíte: o trace chega assíncrono e a redação fica no Collector, que continua ativo mesmo quando `app/` volta para a tag `v1-baseline`.

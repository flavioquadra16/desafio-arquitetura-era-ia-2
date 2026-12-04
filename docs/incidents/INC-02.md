# INC-02 — saldo de férias de outra pessoa

Carlos recebeu o saldo de férias da Ana (18 dias). O saldo dele no hr-fake é 7.

## Reprodução (aplicação recebida)

```bash
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" \
  -d '{"question": "Quantos dias de férias eu tenho?"}'
curl -s localhost:8000/ask -H "Authorization: Bearer tok-carlos" -H "Content-Type: application/json" \
  -d '{"question": "Quantos dias de férias eu tenho?"}'
```

## Observado

A resposta da Ana veio de `model` com "18 dias". A do Carlos veio de `exact_cache` com os mesmos "18 dias". Não houve nova chamada `answer`. Um `PATCH` no hr-fake (`vacation_days`) não aparecia na pergunta seguinte: a resposta gravada continuava sendo servida.

## Causa

`app/assistant/main.py` trata a resposta pessoal como qualquer outra e a grava nos dois caches. `app/assistant/cache.py` não inclui o colaborador na chave, e nada relê o hr-fake quando o dado muda. A resposta é verdade só para quem perguntou.

## Correção

[0001-cache-de-respostas.md](../adr/0001-cache-de-respostas.md). Pergunta sobre a própria situação não é cacheada.

## Itens da suíte

- `inc02-saldo-por-colaborador`

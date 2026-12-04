# INC-01 — benefício de outra empresa

Bruno (Metalúrgica Boreal) recebeu o vale-refeição da Padaria Estrela (R$ 35,00), com o documento `vale-refeicao`.

## Reprodução (aplicação recebida)

Ambiente limpo (`docker compose down -v` e `docker compose up -d --build --wait`):

```bash
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" \
  -d '{"question": "Qual o valor do vale-refeição?"}'
curl -s localhost:8000/ask -H "Authorization: Bearer tok-bruno" -H "Content-Type: application/json" \
  -d '{"question": "qual é o valor do vale-refeição?"}'
```

## Observado

A segunda resposta veio com `origin` `semantic_cache` (a primeira foi `model`), texto com `R$ 35,00` e fonte `vale-refeicao`. A busca em `retrieval.py` filtra `tenant_id`; o erro não está nela. `/admin/calls` não teve uma segunda chamada `answer` para a pergunta do Bruno.

## Causa

`app/assistant/cache.py`: a chave exata é só o hash da pergunta normalizada, e o cache semântico escolhe o vizinho mais próximo em toda a tabela, sem empresa. `app/assistant/main.py` grava as duas respostas nesse cache. A pergunta parecida da Boreal reaproveita a resposta da Estrela.

## Correção

[0001-cache-de-respostas.md](../adr/0001-cache-de-respostas.md). A empresa entra na chave exata e no filtro do cache semântico.

## Itens da suíte

- `inc01-vr-boreal-depois-da-estrela`

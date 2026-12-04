# INC-03 — política revogada

O RH da Estrela removeu o auxílio academia. O documento sumiu de `GET /admin/documents`, e o colaborador continuou recebendo R$ 80,00.

## Reprodução (aplicação recebida)

```bash
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" \
  -d '{"question": "Qual o valor do auxílio academia?"}'
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
curl -s localhost:8000/ask -H "Authorization: Bearer tok-carlos" -H "Content-Type: application/json" \
  -d '{"question": "Qual o valor do auxílio academia?"}'
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" \
  -d '{"question": "Como funciona o auxílio academia da empresa?"}'
```

## Observado

O `DELETE` respondeu 200 e o documento saiu da lista. As duas perguntas seguintes ainda traziam `R$ 80,00` e a fonte `auxilio-academia`. A pergunta já feita veio de cache (`origin` de cache). A pergunta nova, que ninguém tinha feito, veio de `model` e mesmo assim citou o auxílio: os chunks do documento removido continuavam na tabela `chunks`.

O mesmo padrão vale para atualização: republicar `home-office` com R$ 200,00 deixava a resposta antiga de R$ 150,00 no cache e, no índice, o trecho só era trocado quando o hash mudava — a remoção não tinha o caminho simétrico.

## Causa

`app/assistant/knowledge.py`, `reindex`: percorre só os documentos que ainda existem e apaga chunks do documento alterado. Não apaga chunks de documento que deixou de existir. `main.py` não invalida `answer_cache` nem `semantic_cache` quando a base muda.

## Correção

[0002-invalidacao-de-derivados.md](../adr/0002-invalidacao-de-derivados.md).

## Itens da suíte

- `inc03-auxilio-removido`
- `inc03-documento-atualizado`

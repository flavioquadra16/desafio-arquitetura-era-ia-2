# 0002. Apagar chunks órfãos e invalidar o cache da empresa ao reindexar

- Status: aceita
- Data: 2026-12-03
- Nível: solução

## Contexto

INC-03: o `DELETE` respondia 200 e o documento saía da lista, mas a pergunta nova ainda citava R$ 80,00 (`origin: model`) e a pergunta já feita vinha do cache. `reindex` só regravava documentos cujo hash mudou. Chunks e respostas são estado derivado da base.

## Opções consideradas

1. TTL curto no cache. A resposta revogada continua válida até expirar.
2. Reindexar só o documento alterado e esquecer a remoção. Foi o comportamento que gerou o incidente.
3. Na reindexação, apagar chunks cujo `doc_id` não está mais em `documents` e, se algo foi indexado ou removido, apagar os dois caches daquela empresa.

## Decisão

A opção 3. Reindexar continua idempotente para documento sem mudança de hash. Remoção e versão nova invalidam o derivado da empresa.

## Consequências

A primeira pergunta depois de publicar ou revogar chama o modelo de novo. Documento inalterado não reembedda.

## Evidência

INC-03, itens `inc03-auxilio-removido` e `inc03-documento-atualizado`. Depois do `DELETE`, nem a pergunta já feita nem uma frase nova citam R$ 80,00 ou `auxilio-academia`. Depois de publicar o home office a R$ 200,00, a pergunta já feita deixa de trazer R$ 150,00.

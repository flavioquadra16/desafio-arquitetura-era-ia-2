# 0003. Manter o manual estável no prefixo e a data no fim

- Status: aceita
- Data: 2026-12-03
- Nível: software

## Contexto

INC-04: duas chamadas `answer` seguidas tinham `cached_tokens` 0. O provider faz cache por prefixo, a partir de 1.024 tokens. Em 12/08 a data e a hora passaram a abrir o system prompt. O manual tem 5.759 caracteres (mais de 1.024 tokens a 4 caracteres por token), mas deixou de ser prefixo comum porque o relógio muda a cada chamada.

## Opções consideradas

1. Tirar a data. Quebra a feature de 12/08.
2. Mandar a data num segundo request. Dobra a chamada.
3. Manual estável primeiro; `Data e hora atual` no fim do system prompt, em toda chamada.

## Decisão

A opção 3. O que muda entre chamadas fica depois do bloco que o provider já viu.

## Consequências

Perguntas diferentes que chegam ao modelo reaproveitam o prefixo. O relógio continua visível no trace em development, dentro de `gen_ai.input.messages`.

## Evidência

INC-04, item `inc04-prefixo-cache-provider`: a segunda chamada `answer` tem `cached_tokens` >= 1024. Em development, a mensagem de system no Jaeger contém `Data e hora atual`.

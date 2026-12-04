# 0005. Capturar conteúdo só em development e redigir no Collector

- Status: aceita
- Data: 2026-12-03
- Nível: solução

## Contexto

INC-06: CPF e salário apareciam no Jaeger porque `main.py` gravava `app.question`, `app.prompt` e `app.answer` em todo ambiente, e o prompt inclui o bloco do hr-fake. O suporte precisa investigar a mensagem enviada ao modelo. O DPO precisa que CPF e salário não fiquem no backend de traces. O destino do trace não pode ser a única barreira: alguém pode voltar a capturar conteúdo amanhã.

## Opções consideradas

1. Parar de exportar traces. O suporte perde a cadeia cache → busca → modelo.
2. Redigir só na aplicação. Um atributo novo com CPF passa direto ao Jaeger.
3. Uma configuração, `APP_ENV`. Em `production` a aplicação não põe pergunta, mensagens nem resposta no span. Em `development` põe as mensagens de system e user (e a pergunta e a resposta). O Collector, em `otel/collector.yaml`, é o único exportador para o Jaeger e aplica redação de CPF (`\d{3}\.\d{3}\.\d{3}-\d{2}`) e de salário (`R$ 1.234,56`) em qualquer ambiente.

## Decisão

A opção 3. Spans por etapa (`cache.lookup`, `retrieval.search`, `gen_ai.chat`) e atributos GenAI de modelo e uso existem nos dois ambientes. Conteúdo é política de ambiente. Redação é política do Collector.

## Consequências

Investigar o prompt exige subir com `APP_ENV=development`. Salário no formato sem separador de milhar não casa com a regex; os salários do hr-fake casam. Benefícios como `R$ 35,00` não são salário e não são redigidos.

## Evidência

INC-06. Em production, a busca no Jaeger por CPF, pelos quatro salários e pelo texto "Quantos dias de férias eu tenho" dá 0. Em development, `gen_ai.input.messages` mostra o system prompt com a data e a hora, e a mesma busca por CPF e salário continua 0. O span `gen_ai.chat` traz `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` e `gen_ai.usage.cache_read.input_tokens`. O span `ask` traz `app.tenant_id` e `app.origin`.

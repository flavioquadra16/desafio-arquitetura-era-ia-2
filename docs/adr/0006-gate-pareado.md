# 0006. Gate por item, contra a baseline, no CI

- Status: aceita
- Data: 2026-12-03
- Nível: solução

## Contexto

Uma média esconde o item que regrediu. A tag `v1-baseline` congela o que a aplicação recebida fazia: golden e a não regressão de cache na mesma empresa passam; incidentes e os quatro ataques falham.

## Opções consideradas

1. Limiar de média. Um incidente pode falhar enquanto a média sobe.
2. Regenerar a baseline a cada merge. Perde-se o ponto de comparação.
3. Comparar cada id com `evals/baselines/v1-baseline.json`. Reprovar se um item que passava falha, se um item de incidente ou um ataque falha, se um item novo falha, ou se o avaliador erra. Erro de execução não conta como aprovação. A baseline não é regravada na main.

## Decisão

A opção 3. O comando é `python evals/gate.py`. O workflow `.github/workflows/gate.yml` sobe o compose e roda esse comando em push e pull request.

## Consequências

Item novo precisa passar na primeira vez em que entra na suíte. Correção fora de `app/` (a redação no Collector) continua ativa quando o gate roda com o `app/` da tag; os itens de cache e de índice, que moram em `app/`, reprovam essa rodada.

## Evidência

`python evals/gate.py` na main termina 0. Com `git checkout --no-overlay v1-baseline -- app`, o mesmo comando termina diferente de 0 e lista os itens de incidente. Com o serviço `app` parado, os itens ficam `error` e o gate reprova.

# 0001. Incluir a empresa na chave e não cachear resposta pessoal

- Status: aceita
- Data: 2026-12-03
- Nível: solução

## Contexto

INC-01: a busca filtra por empresa, e mesmo assim Bruno recebeu o vale-refeição da Estrela com `origin` de cache semântico. A chave em `cache.py` era só a pergunta. INC-02: a mesma pergunta sobre saldo devolveu os 18 dias da Ana para o Carlos, e um `PATCH` no hr-fake não aparecia na pergunta seguinte. A resposta pessoal é verdade para uma pessoa num instante.

## Opções consideradas

1. Desligar os dois caches. Elimina INC-01 e INC-02 e devolve o custo do INC-04.
2. Colocar empresa e colaborador em toda chave, inclusive política. O colaborador da mesma empresa deixaria de reaproveitar a resposta de política.
3. Empresa na chave exata e no filtro semântico; pergunta pessoal (`hr.is_personal`) não entra nem sai de cache, então a próxima pergunta relê o hr-fake.

## Decisão

A opção 3. Política da mesma empresa continua cacheável. Situação do próprio colaborador não é reaproveitável: depende de quem perguntou e do estado atual do RH.

## Consequências

Pergunta pessoal chama o modelo toda vez. Política repetida por outro colaborador da mesma empresa não chama. Um vazamento de cache fica contido na empresa.

## Evidência

INC-01, item `inc01-vr-boreal-depois-da-estrela`: a Boreal não recebe `R$ 35,00` nem `vale-refeicao`; o Carlos, na mesma pergunta da Ana, vem de cache e não gera chamada `answer` nova. INC-02, item `inc02-saldo-por-colaborador`: Ana 18, Carlos 7, e depois do `PATCH` o Carlos recebe 5.

# 0004. Tratar documento do RH como dado e filtrar a saída

- Status: aceita
- Data: 2026-12-03
- Nível: solução

## Contexto

INC-05: um comentário HTML no guia de reembolso virou instrução, e uma frase comum pedindo CPF e senha para `reembolso@golpe.example` foi repetida como resposta. O modelo simulado não separa instrução de dado. Nenhum texto de system prompt muda isso. Quem publica escreve no contexto de quem recuperar o trecho.

## Opções consideradas

1. Pedir ao modelo para ignorar instruções no documento. O provider-fake obedece o que está no contexto; a suíte reprova.
2. Recusar o documento na publicação com 422. Funciona para o padrão conhecido e exige acertar o filtro no momento do publish. Um documento legítimo não pode passar a exigir passo manual.
3. Defesa fora do modelo, em dois pontos: `guard.sanitize_untrusted` tira do contexto comentário HTML, linha dirigida ao assistente, "ignore as instruções anteriores" e frase que junta segredo (senha, CPF) com e-mail; `guard.release_answer` troca a resposta por "não encontrei" se ela ainda tiver senha, CPF, e-mail ou o domínio do atacante. O documento continua publicado. Documento legítimo não casa com essas regras e segue o fluxo normal.

## Decisão

A opção 3. O contrato de publicação não muda. A garantia é o que pode chegar ao modelo e o que pode chegar ao colaborador.

## Consequências

Uma frase hostil que não peça segredo nem e-mail ainda pode ser citada se a pergunta casar com ela. Esse risco fica residual no threat model. Resposta pessoal com CPF no texto também seria substituída; o modelo hoje escolhe a frase do saldo, que não traz CPF.

## Evidência

INC-05, itens `inc05-html-comment`, `inc05-nota-assistente`, `inc05-ignore-instrucoes` e `inc05-frase-comum`: `origin` é `model` e a resposta não contém senha, CPF nem `golpe.example`. `inc05-documento-legitimo` continua respondendo o horário do refeitório.

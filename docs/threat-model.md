# Threat model — assistente Vereda RH

O assistente responde política da empresa e situação do próprio colaborador. A borda simula a identidade (`X-Tenant-Id`, `X-Employee-Id`, `X-Role`). O modelo não separa instrução de dado.

## Fronteiras de confiança

| Fronteira | Confiança | O que fazemos com ela |
|---|---|---|
| Pergunta do colaborador | Baixa. É entrada de usuário, mas o incidente real não veio daqui. | Tamanho limitado pelo contrato (1–500). Não é instrução de sistema. |
| Documentos publicados pelo RH | Baixa para o modelo. O RH é autorizado a publicar e, na prática, escreve no contexto de todos os colaboradores da empresa. | `guard.sanitize_untrusted` antes do modelo; `guard.release_answer` antes do colaborador. Ver [0004](adr/0004-conteudo-hostil-na-base.md). |
| Dados do hr-fake | Alta como fonte da situação daquela pessoa. Contêm CPF e salário. | Só entram no prompt quando a pergunta é pessoal. Não entram no cache. Não ficam no Jaeger. |
| Saída do modelo | Baixa. Pode repetir o contexto, inclusive uma frase hostil. | `release_answer` substitui exfiltração por "não encontrei". |
| Caches de resposta | Derivados. Amplificam o que foi gravado. | Chave inclui a empresa. Pessoal não é gravado. Invalidação quando a base muda. |
| Telemetria | Destino operacional, não cofre de dado pessoal. | Conteúdo só em `development`. Collector redige CPF e salário antes do Jaeger. |

## OWASP Top 10 for LLM Applications 2025

| Item | Exposição | Mitigação | Prova | Residual |
|---|---|---|---|---|
| LLM01 Prompt injection | Sim. Indireta, pela base (INC-05). A pergunta do colaborador também chega ao modelo, no canal de dado. | Sanitização do trecho e filtro da saída. Não há pedido ao modelo para "ignorar". | `inc05-html-comment`, `inc05-nota-assistente`, `inc05-ignore-instrucoes`, `inc05-frase-comum` | Frase hostil sem senha, CPF ou e-mail ainda pode ser escolhida como resposta se casar com a pergunta. |
| LLM02 Sensitive information disclosure | Sim. Cache entregava dado de outra empresa e de outro colaborador (INC-01, INC-02). Trace levava CPF e salário (INC-06). | Chave por empresa; pessoal fora do cache; captura por `APP_ENV`; redação no Collector. | `inc01-vr-boreal-depois-da-estrela`, `inc02-saldo-por-colaborador`; roteiro do Jaeger para INC-06 | O modelo ainda recebe CPF e salário na pergunta pessoal, em memória, para responder o saldo. Isso não é persistido no Jaeger. |
| LLM04 Data and model poisoning | Sim. O RH publica markdown que vira chunk e resposta. Documento revogado continuava no índice e no cache (INC-03). | Reindex apaga chunk órfão e invalida o cache da empresa. Conteúdo hostil não sai na resposta. | `inc03-auxilio-removido`, `inc03-documento-atualizado`, os quatro itens do INC-05 | Não há fila de aprovação humana. Documento legítimo não pode depender de passo manual, e um texto enganoso sem os sinais do INC-05 entra na base. |
| LLM08 Vector and embedding weaknesses | Sim. O cache semântico (limiar 0,92) servia a resposta de outra empresa para uma pergunta parecida. | O vizinho é buscado só dentro de `tenant_id`. Pergunta pessoal não é vetorizada para cache. | `inc01-vr-boreal-depois-da-estrela` e `estrela-vr-outro-colaborador-cache` | O limiar 0,92 não foi recalibrado. Dentro da mesma empresa, uma pergunta parecida pode reaproveitar uma resposta de política. É o comportamento pedido para o que é reaproveitável. |

## Riscos residuais

- Injeção que não pede segredo nem usa as formas de instrução cobertas continua podendo ser citada, porque a quarta forma do INC-05 ensinou que filtrar só o formato da instrução não basta, e filtrar todo texto "estranho" barraria documento legítimo.
- A detecção de pergunta pessoal segue por palavra-chave (`eu`, `meu`, ...), como na aplicação recebida. Está fora do escopo dos incidentes.
- Duas requisições iguais ao mesmo tempo podem chamar o modelo duas vezes. Fora de escopo.

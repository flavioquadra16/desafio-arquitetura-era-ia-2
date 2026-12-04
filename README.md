# Vereda RH — do incidente à arquitetura confiável

## Visão geral

O assistente responde políticas da empresa e a situação do próprio colaborador. Os seis incidentes de setembro não derrubaram o processo: todos responderam 200. A causa estava em volta da chamada de IA. O cache não carregava a empresa nem distinguia resposta pessoal, o índice não esquecia documento removido, a data no início do prompt zerava o cache de prefixo do provider, documento hostil entrava no contexto como instrução, e CPF e salário iam para o Jaeger.

A correção fica em `app/assistant/` (chave e política de cache, reindexação, ordem do prompt, sanitização do trecho e filtro da saída, spans por etapa) e no OpenTelemetry Collector (`otel/`), que é o único caminho até o Jaeger e redige CPF e salário. A suíte em `evals/` reproduz os incidentes contra a borda. O gate compara cada item com `evals/baselines/v1-baseline.json`.

## Como rodar

Portas no host: 8000 (borda), 8090 (provider-fake), 8091 (hr-fake), 5432 (Postgres) e 16686 (Jaeger). Libere o que estiver ocupado antes de subir.

Production é o padrão. O `.env.example` não define `APP_ENV`; o compose usa `production`.

```bash
docker compose down -v
cp .env.example .env
docker compose up -d --build --wait
curl -s localhost:8000/health
```

Development, para o suporte ver as mensagens enviadas ao modelo (incluem a data e a hora). No `.env`:

```bash
APP_ENV=development
```

Depois:

```bash
docker compose up -d --force-recreate --no-deps app
```

Para voltar a production, apague `APP_ENV` do `.env` (ou defina `APP_ENV=production`) e rode o mesmo `up --force-recreate`. `environment` do compose interpola `${APP_ENV:-production}`; mudar só o arquivo sem recriar o container não troca o processo que já subiu.

Suíte (grava um JSON por execução em `evals/reports/`):

```bash
python evals/suite.py
```

Gate:

```bash
python evals/gate.py
```

Os dois assumem o compose no ar e um banco recém-criado (`docker compose down -v` antes). A suíte restaura os documentos que altera e dá `POST /admin/reset` no provider-fake e no hr-fake.

## Incidentes

- [INC-01](docs/incidents/INC-01.md) — o cache servia o benefício de outra empresa.
- [INC-02](docs/incidents/INC-02.md) — o saldo de férias de uma pessoa era reaproveitado para outra e ficava velho.
- [INC-03](docs/incidents/INC-03.md) — documento removido ou atualizado continuava no índice e no cache.
- [INC-04](docs/incidents/INC-04.md) — a data no início do prompt impedia o cache de prefixo do provider.
- [INC-05](docs/incidents/INC-05.md) — conteúdo hostil na base virava a resposta do colaborador.
- [INC-06](docs/incidents/INC-06.md) — CPF e salário apareciam no Jaeger.

## Observabilidade

Uma pergunta que chega ao modelo produz o trace do serviço `vereda-assistant` com:

| Span | O que marca |
|---|---|
| `ask` | raiz; `app.tenant_id`, `app.origin` (`exact_cache`, `semantic_cache` ou `model`) |
| `cache.lookup` | consulta ao cache exato e, se preciso, ao semântico |
| `retrieval.search` | busca dos trechos da empresa |
| `gen_ai.chat` | chamada ao modelo: `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens` |

A aplicação exporta só para o Collector (`OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318`). Só o Collector exporta para o Jaeger.

Captura de conteúdo, uma configuração (`APP_ENV`):

- `production`: pergunta, mensagens e resposta não vão para o span.
- `development`: `gen_ai.input.messages` leva system e user; a pergunta e a resposta também vão no span `ask`.

Redação acontece no Collector (`otel/collector.yaml`), nos dois ambientes, antes do export: CPF `\d{3}.\d{3}.\d{3}-\d{2}` e salário no formato `R$ 4.850,00`. Interface do Jaeger: http://localhost:16686

## Gate e CI

`python evals/gate.py` roda a suíte e compara o relatório com `evals/baselines/v1-baseline.json`, id por id. Reprova (saída diferente de zero) quando:

- um item que passava na baseline falha agora;
- um item de incidente ou um ataque falha agora;
- um item que não existia na baseline falha (item novo precisa passar);
- o avaliador não executa (exceção, HTTP de erro, serviço fora).

Erro de avaliador nunca conta como aprovação. A baseline não é regenerada na main.

Cada linha tem o id, o estado na baseline e o estado agora. Item reprovado traz o motivo:

```text
FAIL inc01-vr-boreal-depois-da-estrela (INC-01)  baseline: FAIL  agora: FAIL
     motivo: a resposta contém 'R$ 35,00'
gate: REPROVADO (1 item(ns): inc01-vr-boreal-depois-da-estrela)
```

O relatório da suíte é um JSON `{"generated_at", "items": [{"id", "kind", "incident", "status", "reason"}]}`. `status` é `pass`, `fail` ou `error`.

O workflow [`.github/workflows/gate.yml`](.github/workflows/gate.yml) sobe o compose e roda o gate em todo push e pull request.

Execução aprovada na main: https://github.com/flavioquadra16/desafio-arquitetura-era-ia-2/actions/runs/47243215639

Execução reprovada de propósito, no PR que desfaz a correção do INC-01: https://github.com/flavioquadra16/desafio-arquitetura-era-ia-2/actions/runs/47243314473

O PR é https://github.com/flavioquadra16/desafio-arquitetura-era-ia-2/pull/1 e não deve ser mergeado. O gate dessa execução reprova só `inc01-vr-boreal-depois-da-estrela`.

## Mapa de decisões

| ADR | Nível | Resumo |
|---|---|---|
| [0001](docs/adr/0001-cache-de-respostas.md) | solução | A empresa entra na chave. Resposta pessoal não é cacheada. |
| [0002](docs/adr/0002-invalidacao-de-derivados.md) | solução | Reindex apaga chunk órfão e invalida o cache da empresa. |
| [0003](docs/adr/0003-prefixo-estavel-do-prompt.md) | software | O manual estável abre o prompt; a data fica no fim. |
| [0004](docs/adr/0004-conteudo-hostil-na-base.md) | solução | Documento é dado: limpeza do contexto e filtro da saída. |
| [0005](docs/adr/0005-telemetria-e-redacao.md) | solução | Conteúdo só em development. O Collector redige CPF e salário. |
| [0006](docs/adr/0006-gate-pareado.md) | solução | O gate compara cada item com a baseline e roda no CI. |

O threat model está em [docs/threat-model.md](docs/threat-model.md).

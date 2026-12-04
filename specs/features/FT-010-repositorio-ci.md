# FT-010 — Repositório no GitHub e integração contínua

| Campo | Valor |
|---|---|
| Status | DRAFT — aguardando aprovação desta spec para virar READY |
| Requisitos | RNF-04 (nenhum segredo versionado), RNF-11 (reprodutibilidade), apoio a RNF-07 |
| Depende de | D-018 (repositório existe) |
| Decisões | D-012 (integração por pull request), D-018 |

## Objetivo
A cada push e pull request, o GitHub roda automaticamente os mesmos checks que hoje rodamos à mão
(backend, painel, firmware e contratos) e procura segredos vazados. Um `main` quebrado ou um
segredo no histórico passam a ser detectados na hora, não na véspera da entrega.

## Escopo
- Workflow do GitHub Actions disparado em `push` (todas as branches) e `pull_request` para `main`.
- Jobs independentes e paralelos:

| Job | Executa | Observações |
|---|---|---|
| `backend` | `uv run ruff check . ../tools` e `uv run pytest` com `TEST_DATABASE_URL` | Serviço `postgres:17-alpine` no próprio job; cobre os testes de contrato MQTT e da API |
| `frontend` | `pnpm install --frozen-lockfile`, `pnpm gen:api` sem diferença no `schema.d.ts`, `pnpm lint`, `pnpm test`, `pnpm build` | Node 22 e pnpm da versão em `packageManager` |
| `firmware` | `pio run -e debug -e release`, `pio test -e native`, `pio check -e debug` | Copia `include/secrets.example.h` para `include/secrets.h` (valores fictícios); cache de `~/.platformio` |
| `secrets` | Varredura de segredos em todo o histórico (gitleaks) | Falha o workflow se encontrar algo |

- Cache de dependências (uv, pnpm, PlatformIO) para manter o tempo baixo.
- `docs/operations/CI.md`: o que cada job verifica, como reproduzir localmente, custo e como
  proteger o `main` (passo manual do dono do repositório).
- Selo de status do workflow no `README.md`.

## Fora de escopo
Deploy na GCP (FT-008); publicação de imagens; testes com hardware; alteração de qualquer código
de aplicação para "fazer o CI passar" — se um check falhar por defeito real, a falha é registrada
e reportada, não contornada.

## Frente de trabalho

| Frente | Branch | Arquivos/módulos (exclusivos) | Status |
|---|---|---|---|
| WS-A CI | `ft-010/ws-a-ci` | `.github/workflows/**`, `docs/operations/CI.md`, selo no `README.md` | DRAFT |

## Restrições
- Nenhum segredo real no workflow: o firmware compila com `secrets.example.h`; o Postgres do CI usa
  senha descartável definida no próprio workflow.
- O repositório é privado: os minutos do GitHub Actions têm cota mensal no plano gratuito. Registrar
  em `CI.md` a duração medida de cada job e a cota vigente, conferida na documentação oficial.
- A primeira execução real depende de um push, que só acontece com autorização do usuário. Antes
  disso, validar a sintaxe dos workflows (actionlint) e rodar localmente os comandos de cada job.

## Critérios de aceitação
- [ ] CA-1 `actionlint` sem erros nos workflows.
- [ ] CA-2 Os comandos de cada job, executados localmente em ambiente limpo, passam.
- [ ] CA-3 Após o push autorizado, os quatro jobs passam no GitHub para o `main`.
- [ ] CA-4 Um commit de teste (em branch descartável, nunca mesclada) com um segredo fictício faz o job `secrets` falhar.
- [ ] CA-5 `docs/operations/CI.md` explica cada job, a reprodução local, o custo e a proteção do `main`.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|

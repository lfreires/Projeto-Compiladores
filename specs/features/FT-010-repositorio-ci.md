# FT-010 — Repositório no GitHub e integração contínua

| Campo | Valor |
|---|---|
| Status | IN_REVIEW |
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
| WS-A CI | `ft-010/ws-a-ci` | `.github/workflows/**`, `docs/operations/CI.md`, selo no `README.md` | IN_REVIEW |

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
| 2026-12-04 | WS-A CI | `git switch -c ft-010/ws-a-ci main`; base local `e9f0155`, com esta spec presente | Branch criada; nenhuma publicação remota |
| 2026-12-04 | WS-A CI | `docker run --rm -v "${PWD}:/repo:ro" -w /repo rhysd/actionlint:1.7.7 .github/workflows/ci.yml` | Exit 0; workflow sem erros de sintaxe ou ShellCheck (CA-1) |
| 2026-12-04 | WS-A CI | Clone independente limpo; contêiner Python 3.13, uv 0.11.8 e PostgreSQL 17 descartável; `uv sync --locked`; `uv run ruff check . ../tools`; `uv run pytest` com `TEST_DATABASE_URL` | Exit 0; Ruff aprovado; 44 testes passaram em 15,91 s, sem integração ignorada; job local aproximadamente 1 min 49 s |
| 2026-12-04 | WS-A CI | Clone limpo; contêiner Node 22/pnpm 10.14.0; `pnpm install --frozen-lockfile`; `pnpm gen:api`; `git diff --exit-code -- src/api/schema.d.ts`; `pnpm lint`; `pnpm test`; `pnpm build` | Exit 0; schema sem diferença, formatação e ESLint aprovados, 60 testes passaram e build concluído; job local aproximadamente 5 min 19 s |
| 2026-12-04 | WS-A CI | Clone limpo; contêiner Python 3.12/PlatformIO 6.1.18; cópia de `secrets.example.h`; `pio run -e debug -e release`; `pio test -e native`; `pio check -e debug --fail-on-defect high --fail-on-defect medium --fail-on-defect low` | Exit 0; debug/release compilados, 21 testes nativos aprovados e cppcheck sem defeitos; job local aproximadamente 6 min 20 s |
| 2026-12-04 | WS-A CI | Gitleaks 8.24.2 em clone com histórico completo: `git --redact --no-banner --log-opts="--all" /repo` | Exit 0; nenhum achado; varredura local aproximadamente 21 s |
| 2026-12-04 | WS-A CI | Controle negativo em outro clone, branch `ci-secret-self-test`, commit apenas com token sintético; mesmo comando Gitleaks | Exit 1 esperado; 1 achado em 8,29 s; commit isolado, sem publicação ou merge. Prova hospedada de CA-4 permanece pendente |
| 2026-12-04 | WS-A CI | Revisão de `docs/operations/CI.md`, selo no README e documentação oficial de cobrança/proteção de branches | Jobs, reprodução, durações, estimativa de consumo e proteção manual documentados (CA-5). CA-2 validado localmente em contêineres Linux no Windows; actions de preparação e runners Ubuntu ainda não executados |
| 2026-12-04 | WS-A CI | Pendências para publicação autorizada | CA-3: quatro jobs no GitHub/main; CA-4: falha do job hospedado com segredo sintético em branch descartável; confirmar selo, durações reais, saldo da cota e proteção de main conforme o plano. Sem push, merge ou PR nesta entrega |
| 2026-12-04 | WS-A CI | Revisão: `git ls-remote --exit-code --tags https://github.com/astral-sh/setup-uv.git refs/tags/v10.4.2`; consulta separada a `refs/tags/v10` | Tag completa encontrada em `36300bab3f61b84e19f32b6bd26b7897f3c7e951`; tag abreviada sem referência. Workflow corrigido para `astral-sh/setup-uv@v10.4.2` |
| 2026-12-04 | WS-A CI | `git ls-remote --exit-code --tags` com consulta individual ao repositório e à referência de cada outra action | Todas encontradas: `actions/checkout@v7` (`3d3c42e`), `actions/setup-node@v7` (`8fccf15`), `actions/setup-python@v6` (`ece7cb0`), `actions/cache@v4` (`0057852`), `pnpm/action-setup@v6` (`f53f522`) |
| 2026-12-04 | WS-A CI | Após a correção: `docker run --rm -v "${PWD}:/repo:ro" -w /repo rhysd/actionlint:1.7.7 .github/workflows/ci.yml` | Exit 0; sintaxe e ShellCheck aprovados novamente (CA-1). Resolução das referências verificada separadamente por `git ls-remote` |
| 2026-12-04 | WS-A CI | Revisão de `docs/operations/CI.md`, seção Frontend, e diff do workflow | Registrada integração conjunta do OpenAPI v0.2 da FT-002 com `schema.d.ts` regenerado pela WS-C; check mantido. Gatilhos `push` e `pull_request` preservados; validação hospedada segue pendente |

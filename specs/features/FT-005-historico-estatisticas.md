# FT-005 — Histórico filtrável e estatísticas

| Campo | Valor |
|---|---|
| Status | IN_PROGRESS |
| Requisitos | RF-21, RF-23, RF-24, RF-31 (funções do backend) |
| Contratos | [API v0.4 — Histórico e estatísticas](../../contracts/api/README.md#histórico-e-estatísticas-ft-005) e fixtures em `contracts/api/examples/stats/` |
| Depende de | FT-001, FT-003 (rotas com sessão) |
| Decisões | D-023 (disparo = incidente), D-024 (testes fora por padrão), D-025 (período e intervalos) |

## Objetivo
Estatísticas verificáveis por zona e período, com e sem eventos de teste, que também servirão
de funções para o agente de IA (FT-007).

## Regras

| Situação | Resultado |
|---|---|
| Disparo | Um incidente aberto no período (D-023); por zona, cada incidente que incluiu a zona |
| `include_test` omitido | `false`: testes fora (RF-24, D-024); `hidden_test_triggers` conta o que ficou de fora |
| Período omitido | Últimos 7 dias até agora |
| `start ≥ end`, data sem fuso ou período > 366 dias | 422 |
| Período ≤ 48 h | Série por hora; acima, por dia; fronteiras no fuso de São Paulo (D-025) |
| Tempo degradado / em falha | Do retrato que ativa até o que desativa (`condition_changes`); recortado no período |
| Tempo offline | Entre `device_offline` e `device_online`; independe de zona e de teste |
| `end` no futuro | Tempos contam só até agora |
| Filtro por zona | Disparos e `by_zone` só da zona; tempos da central (degradado, offline) inalterados |
| Histórico | `GET /api/events` com `zone`, `type`, `start`, `end` e `include_test` |

Cada número tem a consulta SQL equivalente em [STATISTICS.md](../../docs/architecture/STATISTICS.md).

## Frentes de trabalho

| Frente | Branch | Arquivos/módulos (exclusivos) | Status |
|---|---|---|---|
| WS-A Backend | `ft-005/ws-a-backend` | `backend/**` (módulo `stats`, filtros de `events`, viradas no `ingest`, migração `0004`), `contracts/api/**`, `docs/architecture/{BACKEND,DATA_MODEL,STATISTICS}.md` | IN_PROGRESS |
| WS-C Painel | `ft-005/ws-c-frontend` | `frontend/**`, `docs/architecture/FRONTEND.md` | IN_REVIEW |

- **WS-A:** `consultar_eventos` e `calcular_estatisticas`; `GET /api/stats`; filtros novos em
  `GET /api/events`; tabela `condition_changes` alimentada pelo `state`; documentação das consultas.
- **WS-C:** tela **Estatísticas** (`/estatisticas`) com atalhos 24 h / 7 dias / 30 dias e intervalo
  livre, filtro de zona, chave "Incluir testes" (desligada) e aviso quando só há dados de teste;
  cartões (disparos, % degradados, tempo degradado, tempo offline), gráfico de disparos por
  intervalo e tabela/gráfico por zona; filtros de zona, tipo e período no **Histórico**.

## Critérios de aceitação
- [ ] CA-1 Com um histórico conhecido, `GET /api/stats` devolve disparos, degradados, proporção, tempos e série iguais aos calculados à mão (teste de integração).
- [ ] CA-2 Cada número confere com a consulta SQL documentada em STATISTICS.md, rodada no banco local.
- [ ] CA-3 Sem `include_test`, incidentes e viradas de teste ficam de fora e `hidden_test_triggers` informa quantos disparos foram ocultados; com `include_test=true`, entram.
- [ ] CA-4 Degradação ou falha que só muda no retrato `state` gera uma linha em `condition_changes`; retrato igual não gera.
- [ ] CA-5 Período inválido → 422; central inexistente → 404; rota sem sessão → 401.
- [ ] CA-6 O painel mostra as estatísticas da central escolhida, troca de período e de zona sem recarregar e avisa quando só há dados de teste, com atalho para incluí-los.
- [ ] CA-7 O Histórico filtra por zona, tipo e período, e o resultado bate com a API.
- [ ] CA-8 Com o simulador, um disparo novo aparece nas estatísticas do dia (com "Incluir testes") após o aviso SSE, sem recarregar.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-05 | WS-C | Branch `ft-005/ws-c-frontend` criada de `7d71844`; `pnpm install`; `pnpm gen:api` e comparação SHA-256 antes/depois da geração final | Tipos e filtros da API v0.4 presentes; geração idempotente (SHA-256 `8E2D941935F3BBC63E5AB7933B53A8A7EC29C721DB972F11ACDC63D2333F413F`); contratos preservados. |
| 2026-12-05 | WS-C | `cd frontend`; `pnpm lint` | Aprovado: Prettier e ESLint, sem avisos. |
| 2026-12-05 | WS-C | `cd frontend`; `pnpm test` | Aprovado: 170 testes em 12 arquivos. Cobertura de parâmetros, fuso, milissegundos em janelas móveis, testes ocultos e botão de inclusão, proporção nula, durações, série horária/diária, URL do Histórico e invalidação SSE. |
| 2026-12-05 | WS-C | `cd frontend`; `pnpm build` | Aprovado. JS principal 507,94 kB (162,49 kB gzip); Estatísticas sob demanda 373,28 kB (112,03 kB gzip); CSS 47,36 kB (9,41 kB gzip). Permanece aviso de chunk principal acima de 500 kB; limite não alterado. |
| 2026-12-05 | WS-C | `VITE_USE_FIXTURES=true`; `pnpm dev --port 5175 --strictPort`; navegador com admin e morador | Exemplos week (5 disparos, 20%), zona 1 (3, 33,33%) e 24 h sem testes (0, proporção nula, 4 ocultos); botão liga a chave; intervalo invertido exibe 422 no formulário. Números e metadados fixos dos exemplos preservados, podendo diferir dos filtros; essa limitação é informada na tela e no README. Histórico aplica filtros aos exemplos. |
| 2026-12-05 | WS-C | Inspeção de Estatísticas e Histórico em 375 px e 1440 px, temas claro e escuro | Filtros, cartões, menu móvel, gráfico e tabela alternativa legíveis; tabelas permitem rolagem local no celular. Sem transbordamento horizontal da página em 375 px. |
| 2026-12-05 | WS-C | `VITE_USE_FIXTURES=false`; `pnpm dev --port 5176 --strictPort`; API local v0.4.0; contas de teste admin/morador; simulador da pasta principal | CA-6 verificado: central selecionada compartilhada com Painel/Histórico, zona e períodos 24 h / 30 dias / livre trocados sem recarregar; padrão de 7 dias sem testes, aviso de ocultos e botão funcionando; 422 real de intervalo invertido no formulário. |
| 2026-12-05 | WS-C | Histórico e `GET /api/events` autenticado com `device_id=central-sim`, `zone=1`, `type=zone_state_changed`, `start=2026-12-05T17:23:00-03:00`, `end=2026-12-05T17:25:00-03:00`, `include_test=true`, `limit=50`; reabertura do link completo | CA-7 verificado: quatro registros iguais e na mesma ordem (IDs 283, 279, 274, 271; AL_NORMAL, VIGIA, MONITORA, AL_NORMAL). Desligar testes resulta em lista vazia tanto no painel como na API. Datas, zona, tipo e central recuperados da URL. |
| 2026-12-05 | WS-C | `uv run "D:\CamelCaseSolutions\Projetos\Projeto Newton\tools\simulate_device.py"`; `press 1`, `press 2`, `disarm`, `arm`, `degraded on/off`, `offline` e reconexão | CA-8 verificado: atalho 24 h com testes passa de 1 para 2 disparos e depois de 2 para 3 por SSE, sem recarregar. Consulta do dia conferida com a API: 2 disparos, 1 degradado, 50%, 24 s degradado; zonas 1 e 2 com 2 disparos cada. Tempo offline do dia após reconexão: 62604 s na API, apresentado como 17 h 23 min. Corrigido durante o ensaio o truncamento de milissegundos do fim da janela, que excluía disparos do mesmo segundo; teste de regressão incluído. |
| 2026-12-05 | WS-C | Encerramento da validação | Sessões próprias encerradas, simulador desarmado e encerrado, sem ensaio físico na ESP32. CA-1 a CA-5 são da WS-A e não foram revalidados nesta frente; sem incorporar commits posteriores do backend. |

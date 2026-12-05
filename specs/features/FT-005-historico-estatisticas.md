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
| WS-C Painel | `ft-005/ws-c-frontend` | `frontend/**`, `docs/architecture/FRONTEND.md` | TODO |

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

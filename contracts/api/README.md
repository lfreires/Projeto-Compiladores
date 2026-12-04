# Contrato da API (REST + SSE) — v0.1

**Status:** estável para a FT-001 · **Especificação formal:** [`openapi.json`](openapi.json) · **Exemplos/fixtures:** [`examples/`](examples/)

Consumido pelo painel React. O `openapi.json` é **gerado pelo backend** e versionado como contrato:
mudanças nele exigem coordenação (regra R2 de `docs/engineering/ENGINEERING_GUIDELINES.md`) e regeneração dos tipos do front.

```powershell
# Regenerar (na pasta backend)
uv run python -c "import json; from app.main import app; open('../contracts/api/openapi.json','w',encoding='utf-8').write(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + '\n')"
```

## Endpoints (FT-001)

Base: `/api`. Sem autenticação até a FT-003 (somente ambiente local).

| Método e rota | Retorno | Uso no painel |
|---|---|---|
| `GET /api/health` | `{status, mqtt_connected, rejected_messages}` | Indicador "backend ↔ broker" |
| `GET /api/devices` | `DeviceOverview[]` | Seleção da central e painel |
| `GET /api/devices/{id}` | `DeviceOverview` (404 se não existe) | Painel |
| `GET /api/events?device_id=&include_test=true&limit=50` | `EventOut[]` (mais recente primeiro; `limit` ≤ 500) | Eventos recentes e histórico |
| `GET /api/incidents?device_id=&include_test=true&limit=20` | `IncidentOut[]` (mais recente primeiro) | Histórico de disparos |
| `GET /api/stream` | `text/event-stream` | Atualização em tempo real |

## Semântica que o painel precisa respeitar

### `DeviceOverview`

| Campo | Significado |
|---|---|
| `online` | Último `status` recebido (LWT ⇒ `false`) |
| `stale` | `true` se offline ou sem nenhuma mensagem há mais de 75 s. **Calculado pelo backend no momento da consulta** — o painel deve rebuscar periodicamente (a cada 15 s) além de reagir ao SSE, senão nunca perceberá que ficou desatualizado. |
| `last_seen_at` | Última mensagem de qualquer tipo — base do texto "atualizado há X" |
| `central_state`, `degraded`, `zones` | Último **retrato reportado pela central** (nunca o desejado). `null`/vazio se a central ainda não reportou. |
| `zones[]` | 0 ou 4 itens, ordenados por `zone`. `sensor_a/b` podem ser `null` (não informado). |
| `state_origin`, `state_test` | Origem do retrato (`debug`/`fpga`) e se é ensaio → selo `TESTE` |
| `open_incident` | Disparo em andamento, ou `null` |
| `diag` | Último `diag` do gateway (formato do contrato MQTT) ou `null` |

Valores de domínio (`zone_state`, `central_state`) e seus significados: [contrato MQTT, seção 4](../mqtt/README.md#4-valores-de-domínio).

### `EventOut.type`

| Valor | Origem | Descrição |
|---|---|---|
| `zone_state_changed` | central | Zona mudou de estado (`zone`, `zone_state`) |
| `central_state_changed` | central | Central mudou de estado (`central_state`) |
| `fault` | central | Falha ativada/desativada (`fault_code`) |
| `device_online` | backend | Gateway conectou (`reason` = motivo do último reset) |
| `device_offline` | backend | Gateway caiu (`reason = "lwt"`) |

### Stream SSE

Cada mensagem tem `event` ∈ {`event`, `state`, `status`, `diag`} e `data` = `{"kind": "...", "device_id": "..."}`.
É apenas um **aviso**: ao receber, invalide as consultas daquele dispositivo (overview, eventos,
incidentes). Pings de manutenção a cada 15 s. Se a conexão SSE cair, o `EventSource` reconecta
sozinho; o painel deve indicar "tempo real indisponível" enquanto isso.

## Fixtures

| Arquivo | Cenário |
|---|---|
| `device.alarm.json` | Armada, incidente aberto com Z1 confirmada e Z2 aguardando confirmação, Z3 isolada (degradado), teste |
| `device.offline_stale.json` | Gateway offline após reset por watchdog, dados desatualizados |
| `device.never_reported.json` | Gateway online que ainda não enviou retrato (`zones` vazio) |
| `events.list.json` | Eventos de zona, online e offline |
| `incidents.list.json` | Um incidente aberto e um fechado |
| `health.json` | Backend conectado ao broker |

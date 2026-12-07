# Contrato da API (REST + SSE) — v0.5

**Status:** v0.5 = FT-001 + comandos (FT-002) + autenticação (FT-003) + histórico e estatísticas (FT-005) + falhas e manutenção (FT-004) · **Especificação formal:** [`openapi.json`](openapi.json) · **Exemplos/fixtures:** [`examples/`](examples/)

Consumido pelo painel React. O `openapi.json` é **gerado pelo backend** e versionado como contrato:
mudanças nele exigem coordenação (regra R2 de `docs/engineering/ENGINEERING_GUIDELINES.md`) e regeneração dos tipos do front.

```powershell
# Regenerar (na pasta backend)
uv run python -c "import json; from app.main import app; open('../contracts/api/openapi.json','w',encoding='utf-8').write(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + '\n')"
```

## Endpoints (FT-001)

Base: `/api`. Desde a v0.3 todas as rotas exigem sessão, exceto `health`, `auth/login` e `auth/logout`
(ver [Autenticação](#autenticação-ft-003)). Sem sessão válida: **401** `{"detail": "não autenticado"}`.

| Método e rota | Retorno | Uso no painel |
|---|---|---|
| `GET /api/health` | `{status, mqtt_connected, rejected_messages}` | Indicador "backend ↔ broker" |
| `GET /api/devices` | `DeviceOverview[]` | Seleção da central e painel |
| `GET /api/devices/{id}` | `DeviceOverview` (404 se não existe) | Painel |
| `GET /api/events?device_id=&zone=&type=&start=&end=&include_test=true&limit=50` | `EventOut[]` (mais recente primeiro; `limit` ≤ 500). Filtros opcionais desde a v0.4: `zone` 1–4, `type` (ver `EventOut.type`), `received_at` em [`start`, `end`) | Eventos recentes e histórico |
| `GET /api/incidents?device_id=&include_test=true&limit=20` | `IncidentOut[]` (mais recente primeiro) | Histórico de disparos |
| `GET /api/stream` | `text/event-stream` (**401** sem sessão) | Atualização em tempo real |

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
| `diag` | Último `diag` do gateway (formato do contrato MQTT) ou `null`. **Sempre `null` para o papel `morador`** (D-022) |

Valores de domínio (`zone_state`, `central_state`) e seus significados: [contrato MQTT, seção 4](../mqtt/README.md#4-valores-de-domínio).

### `EventOut.type`

| Valor | Origem | Descrição |
|---|---|---|
| `zone_state_changed` | central | Zona mudou de estado (`zone`, `zone_state`) |
| `central_state_changed` | central | Central mudou de estado (`central_state`) |
| `fault` | central | Falha ativada (`fault_active: true`) ou encerrada (`false`), com `fault_code` e `zone`. `fault_active` só existe neste tipo (v0.5); nos demais é `null` |
| `device_online` | backend | Gateway conectou (`reason` = motivo do último reset) |
| `device_offline` | backend | Gateway caiu (`reason = "lwt"`) |

### Stream SSE

Cada mensagem tem `event` ∈ {`event`, `state`, `status`, `diag`, `command`} e `data` = `{"kind": "...", "device_id": "..."}`
(em `command`, também `cmd_id`).
Exige sessão; o cookie vai sozinho no `EventSource` (mesma origem). É apenas um **aviso**: ao receber, invalide as consultas daquele dispositivo (overview, eventos,
incidentes). Pings de manutenção a cada 15 s. Se a conexão SSE cair, o `EventSource` reconecta
sozinho; o painel deve indicar "tempo real indisponível" enquanto isso.

O backend confere a sessão a cada 60 s e fecha o stream se ela acabou (Sair, expiração, conta
desativada). A reconexão recebe **401**, e o `EventSource` desiste (fica `CLOSED`): nesse erro o
painel deve consultar `GET /api/auth/me` e, se vier 401, ir para o login.

## Comandos (FT-002)

Spec e regras: [FT-002](../../specs/features/FT-002-comandos.md). Decisões D-015 a D-017.

| Método e rota | Corpo | Respostas |
|---|---|---|
| `POST /api/devices/{id}/commands` | `CommandCreate` | **201** `CommandOut` criado · **200** `CommandOut` já existente com o mesmo `cmd_id` (idempotente) · **403** senha errada no desarme (`{"detail": "Senha incorreta."}`, nada criado) · **404** central inexistente · **409** outro comando pendente (`detail`, `pending_cmd_id`) ou `cmd_id` já usado para outro pedido · **422** corpo inválido, `DISARM` sem `confirm: true` ou sem `password` · **429** muitas senhas erradas (`TooManyAttempts`) · **503** broker indisponível (nada criado) |
| `GET /api/devices/{id}/commands?limit=10` | — | `CommandOut[]` (mais recente primeiro; `limit` ≤ 100) |
| `GET /api/commands/{cmd_id}` | — | `CommandOut` · **404** |

`CommandCreate`: `{cmd_id (UUID gerado pelo painel), type: "ARM" | "DISARM", confirm: bool, password?: string}`.
No `DISARM`, `password` é a senha do **próprio usuário logado** (D-021), conferida antes de
qualquer outra regra; no `ARM` é ignorada. O backend nunca guarda nem registra a senha. Em um
reenvio do mesmo `cmd_id` o painel manda a senha de novo.
O painel gera o `cmd_id` uma vez por clique e o reutiliza em novas tentativas: assim um reenvio
nunca cria um segundo comando (RF-19).

`CommandOut`:

| Campo | Significado |
|---|---|
| `cmd_id`, `device_id`, `type` | Identidade do pedido |
| `status` | Ver tabela abaixo |
| `terminal` | `true` quando o status não muda mais |
| `reason` | Motivo informado (`debug_refused`, `clock_not_synced`, `central_silent`, `gateway_silent`…) ou `null` |
| `requested_by` | Usuário que pediu (`username`). Comandos anteriores à FT-003 mostram `painel` |
| `issued_at`, `expires_at` | Criação e validade (`issued_at + 15 s`, D-015) |
| `forwarded_at`, `completed_at` | Recebimento pelo gateway e resultado final, ou `null` |
| `central_state` | Estado efetivo informado pela central no resultado, ou `null` |

| `status` | Origem | Terminal | Texto sugerido no painel |
|---|---|---|---|
| `PENDING` | Backend publicou o comando | não | Enviando… |
| `FORWARDED` | `cmd_result RECEIVED/FORWARDED` | não | Aguardando a central… |
| `CONFIRMED` | `cmd_result COMPLETED/CONFIRMED` | sim | Confirmado |
| `REFUSED` | `cmd_result COMPLETED/REFUSED` | sim | Recusado |
| `EXPIRED` | `cmd_result RECEIVED/EXPIRED` | sim | Expirado antes de chegar |
| `INVALID` | `cmd_result RECEIVED/INVALID` | sim | Recusado pelo gateway |
| `NO_RESPONSE` | `cmd_result COMPLETED/NO_RESPONSE` (`central_silent`) ou validade vencida sem resultado (`gateway_silent`) | sim | Sem confirmação |

`RECEIVED/DUPLICATE` não altera o comando: o backend nunca reenvia um `cmd_id`, então essa
resposta só confirma que o gateway não executou de novo.

O estado da central exibido **não** muda por causa do comando: só pelo `state` reportado pela
central (desejado ≠ confirmado).

## Autenticação (FT-003)

Spec e regras: [FT-003](../../specs/features/FT-003-autenticacao.md). Decisões D-019 a D-022.

| Método e rota | Corpo | Respostas |
|---|---|---|
| `POST /api/auth/login` | `LoginIn` `{username, password}` | **200** `UserOut` + cookie de sessão · **401** `{"detail": "Usuário ou senha inválidos."}` (mesma mensagem para usuário inexistente, senha errada ou conta desativada) · **422** corpo inválido · **429** `TooManyAttempts` |
| `POST /api/auth/logout` | — | **204** sempre; encerra a sessão do cookie (se houver) e apaga o cookie |
| `GET /api/auth/me` | — | **200** `UserOut` · **401** |
| `GET /api/audit?limit=50` | — | **200** `AuditOut[]` (mais recente primeiro; `limit` ≤ 500) · **401** · **403** se não for `admin` |

`UserOut`: `{username, display_name, role}` com `role` ∈ {`admin`, `morador`}.

`TooManyAttempts` (429, também com cabeçalho `Retry-After`): `{detail, retry_after_s}`. Vale para o
login e para a senha do desarme: 5 falhas em 15 min para o mesmo usuário ou o mesmo IP bloqueiam
até a falha mais antiga sair da janela.

**Cookie de sessão** `perimeter_session`: `HttpOnly` (o JavaScript não lê), `SameSite=Strict`,
`Path=/api`, `Max-Age` 12 h, `Secure` fora do ambiente local. A validade é renovada pelo uso (no
máximo uma vez por minuto, com novo `Set-Cookie`) e acaba após 12 h sem uso.

Regras para o painel:
- O painel **não** guarda token nem senha: o navegador envia o cookie sozinho (mesma origem; no
  desenvolvimento, pelo proxy do Vite). Use `fetch` com `credentials: "same-origin"` (padrão).
- **401** em qualquer chamada (fora o próprio login) = sessão acabou: limpar o cache de consultas e ir
  para `/login`, voltando depois à página pedida.
- **403** em `/api/audit` = papel sem acesso; **403** no comando = senha errada no desarme.
- Na tela de login não diferenciar "usuário não existe" de "senha errada".

`AuditOut`: `{id, at, username, action, target, success, source_ip, detail}`.

| `action` | Quando | `target` / `detail` |
|---|---|---|
| `login` / `login_failed` / `login_blocked` | Login certo, errado ou recusado por excesso de tentativas | — / `{retry_after_s}` no bloqueio |
| `logout` | Sair | — |
| `command` | Comando criado | `device_id` / `{type, cmd_id}` |
| `disarm_password_failed` | Senha errada no desarme | `device_id` / `{cmd_id}` |

Contas: só pelo script `python -m app.cli` (ver [ambiente local](../../docs/operations/LOCAL_ENVIRONMENT.md)).

## Estados de manutenção e diagnóstico (FT-004)

Nada novo no `DeviceOverview`: o painel combina os campos que já existem, sempre como **reportados
pela central** (a FPGA decide; o painel só mostra).

| Situação | Como reconhecer | Texto sugerido |
|---|---|---|
| Zona isolada | `zones[].state = "ISOLADA"` | "Isolada" (cobertura reduzida) |
| Zona em falha | `zones[].fault = true` | "Em falha" |
| Zona degradada | `zones[].deg = true` (inclui `AL_DEG` e isolada) | "Degradada" |
| Central em modo degradado | `degraded = true` (`MODO_DEGRADADO`) | "Modo degradado: há zona isolada, em falha ou degradada" |
| Saúde do gateway | `diag` (só admin, D-022): `free_heap`, `min_free_heap`, `wifi_rssi`, `outbox_depth`, `outbox_dropped`, `mqtt_reconnects`, `uptime_ms`, `ts`; mais `fw_version`, `boot_id`, `reset_reason`, `online_changed_at`, `last_seen_at` | Tela Diagnóstico |

`fault_code` conhecidos: `zone_fault` (falha de zona, sinal `F_Z` da central). Código desconhecido
deve ser mostrado como veio.

## Histórico e estatísticas (FT-005)

`GET /api/stats?device_id=central-01&zone=&start=&end=&include_test=false` → `StatsOut`
(`calcular_estatisticas`, RF-31). O histórico filtrável é o `GET /api/events` acima (`consultar_eventos`).

| Parâmetro | Regra |
|---|---|
| `device_id` | Obrigatório. Central inexistente → **404** |
| `zone` | Opcional, 1–4. Filtra disparos e `by_zone`; não muda `degraded_s` nem `offline_s` (são da central) |
| `start`, `end` | ISO-8601 **com fuso**. Padrão: últimos 7 dias até agora. `start ≥ end`, sem fuso ou período > 366 dias → **422** |
| `include_test` | Padrão **`false`** (D-024, RF-24): eventos e incidentes de teste ficam de fora |

| Campo | Significado |
|---|---|
| `triggers` | Disparos = **incidentes** abertos em [`start`, `end`) (D-023). Vários alarmes no mesmo episódio contam 1 |
| `degraded_triggers`, `degraded_ratio` | Disparos degradados e a proporção (`null` sem disparos), arredondada em 4 casas |
| `by_zone[]` | Por zona: disparos que incluíram a zona, quantos degradados e `fault_s` (segundos com a zona em falha) |
| `top_zones` | Zonas com disparos, da mais frequente para a menos; empate: menor número |
| `degraded_s` | Segundos com a central em modo degradado (`degraded` do retrato) |
| `offline_s` | Segundos offline (entre `device_offline` e `device_online`). Não depende de `include_test` |
| `bucket`, `series[]` | `hour` se o período tem até 48 h, senão `day`; fronteiras no fuso de `timezone` (`America/Sao_Paulo`, D-025). `series` traz **todos** os intervalos, inclusive zerados; o primeiro começa no início da hora/dia que contém `start` |
| `hidden_test_triggers` | Disparos de teste deixados de fora (0 quando `include_test=true`). Se `triggers = 0` e este campo > 0, o painel avisa e oferece incluir os testes |

Tempos contam só até o momento da consulta (um `end` no futuro não soma tempo). A degradação e a falha
de cada zona valem a partir do retrato que as mudou até o próximo retrato que as desfaz. A consulta
SQL de cada número está em [`docs/architecture/STATISTICS.md`](../../docs/architecture/STATISTICS.md).

## Fixtures

| Arquivo | Cenário |
|---|---|
| `device.alarm.json` | Armada, incidente aberto com Z1 confirmada e Z2 aguardando confirmação, Z3 isolada (degradado), teste |
| `device.offline_stale.json` | Gateway offline após reset por watchdog, dados desatualizados |
| `device.never_reported.json` | Gateway online que ainda não enviou retrato (`zones` vazio) |
| `events.list.json` | Eventos de zona, online e offline |
| `incidents.list.json` | Um incidente aberto e um fechado |
| `health.json` | Backend conectado ao broker |
| `commands/create.disarm.request.json` | Corpo do `POST` de desarme (com `confirm`) |
| `commands/command.forwarded.json` | Comando entregue ao gateway, aguardando a central |
| `commands/command.confirmed.json` | Arme confirmado pela central |
| `commands/command.refused.json` | Desarme recusado (`debug_refused`) |
| `commands/command.no_response.json` | Sem confirmação: gateway não respondeu na validade |
| `commands/commands.list.json` | Histórico curto da central |
| `commands/error.conflict_pending.json` | 409: outro comando pendente |
| `commands/error.wrong_password.json` | 403: senha errada no desarme |
| `auth/login.request.json` | Corpo do login |
| `auth/me.admin.json` / `auth/me.morador.json` | Usuário logado em cada papel |
| `auth/error.unauthenticated.json` | 401 em qualquer rota protegida |
| `auth/error.invalid_credentials.json` | 401 no login |
| `auth/error.too_many_attempts.json` | 429: muitas tentativas |
| `auth/audit.list.json` | Auditoria (visão do admin) |
| `device.maintenance.json` | Armada em modo degradado: Z2 em falha, Z3 isolada, Z4 em `AL_DEG` com incidente aberto, `diag` com fila e reconexões, último reset por watchdog |
| `events.faults.json` | Falha ativada na Z2, falha encerrada na Z1, isolamento e alarme degradado |
| `stats/stats.week.json` | 7 dias, intervalos por dia, com testes, disparos em 3 zonas, falha na zona 3 |
| `stats/stats.zone.json` | Mesmo período filtrado pela zona 1 |
| `stats/stats.only_test.json` | 24 h por hora, sem testes: nenhum disparo e 4 de teste ocultos |

Todas as fixtures são validadas pelos modelos de resposta do backend (`tests/test_api_examples.py`).

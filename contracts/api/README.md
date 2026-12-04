# Contrato da API (REST + SSE) — v0.3

**Status:** v0.3 = FT-001 + comandos (FT-002) + autenticação (FT-003) · **Especificação formal:** [`openapi.json`](openapi.json) · **Exemplos/fixtures:** [`examples/`](examples/)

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
| `GET /api/events?device_id=&include_test=true&limit=50` | `EventOut[]` (mais recente primeiro; `limit` ≤ 500) | Eventos recentes e histórico |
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
| `fault` | central | Falha ativada/desativada (`fault_code`) |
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

Todas as fixtures são validadas pelos modelos de resposta do backend (`tests/test_api_examples.py`).

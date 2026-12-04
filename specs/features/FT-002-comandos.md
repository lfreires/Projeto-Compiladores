# FT-002 — Comandos de arme e desarme

| Campo | Valor |
|---|---|
| Status | DRAFT — aguardando aprovação desta spec e do contrato v0.2 para virar READY |
| Requisitos | RF-13 (nenhum comando antigo após reboot), RF-18, RF-19, RF-20 (confirmação no painel; autenticação na FT-003) |
| Contratos | [MQTT v1](../../contracts/mqtt/README.md) `cmd` e `cmd_result` (motivos padronizados na seção 5.6) · [API v0.2 — Comandos](../../contracts/api/README.md#comandos-ft-002) e fixtures em `contracts/api/examples/commands/` |
| Depende de | FT-001 |
| Decisões | D-015 (validade 15 s), D-016 (sem relógio → recusa), D-017 (resposta simulada no console) |

## Objetivo
Do painel, armar ou desarmar e acompanhar *pendente → confirmado | recusado | sem confirmação*,
com a resposta simulada do Debug Source no lugar da Basys 3. O estado exibido continua sendo
sempre o reportado pela central (desejado ≠ confirmado).

## Regras

| Situação | Quem decide | Resultado |
|---|---|---|
| Payload inválido | Gateway | `RECEIVED/INVALID` (`bad_payload`) |
| Relógio do gateway não sincronizado | Gateway | `RECEIVED/INVALID` (`clock_not_synced`) — D-016 |
| `expires_at` no passado | Gateway | `RECEIVED/EXPIRED`, nada executado |
| `cmd_id` já visto | Gateway | `RECEIVED/DUPLICATE`, nada reexecutado |
| Válido | Gateway | `RECEIVED/FORWARDED` e repasse à central |
| Central aceita / recusa | Central (debug: `reply accept\|refuse`) | `COMPLETED/CONFIRMED` + novo `state` / `COMPLETED/REFUSED` |
| Central não responde em 3 s | Gateway (debug: `reply silent`) | `COMPLETED/NO_RESPONSE` (`central_silent`) |
| Nenhum resultado até `expires_at` | Backend | Status `NO_RESPONSE` (`gateway_silent`) |
| Novo comando com outro pendente | Backend | HTTP 409 |
| Mesmo `cmd_id` enviado de novo pelo painel | Backend | Devolve o comando existente (idempotente) |
| `DISARM` sem `confirm: true` | Backend | HTTP 422 |
| Broker indisponível | Backend | HTTP 503, comando não criado |

O `cmd_id` (UUID) é gerado pelo painel, o que torna o POST idempotente. `cmd` nunca é retido no broker.

## Frentes de trabalho

| Frente | Branch | Arquivos/módulos (exclusivos) | Status |
|---|---|---|---|
| WS-A Backend + simulador | `ft-002/ws-a-backend` | `backend/**` (módulo `commands`), `tools/simulate_device.py`, `contracts/api/**` | READY após aprovação |
| WS-B Firmware | `ft-002/ws-b-firmware` | `firmware/esp32/**` | READY após aprovação |
| WS-C Painel | `ft-002/ws-c-frontend` | `frontend/**` | READY após o contrato da API |

- **WS-A:** tabela `commands`; `POST /api/devices/{id}/commands`, `GET /api/devices/{id}/commands`,
  `GET /api/commands/{cmd_id}`; publicação MQTT; ingestão de `cmd_result`; varredura de expiração;
  aviso SSE `command`; simulador responde a comandos com os mesmos modos `reply`.
- **WS-B:** assinatura de `cmd`; decodificação e validação puras (testáveis no `native`); memória dos
  últimos 16 `cmd_id`; canal de comandos na `event_source` (gateway → origem → resultado);
  `reply accept|refuse|silent` no console; `cmd_result` pela outbox.
- **WS-C:** botões Armar/Desarmar, diálogo de confirmação no desarme, indicação de pendência,
  histórico curto de comandos, invalidação pelo aviso SSE `command`.

## Critérios de aceitação
- [ ] CA-1 Armar pelo painel: pendente → confirmado em até 3 s; central reporta `ARMADA`.
- [ ] CA-2 Desarmar exige confirmação no painel; a API recusa `DISARM` sem `confirm` (422).
- [ ] CA-3 `reply refuse` → *recusado* com motivo; estado da central inalterado.
- [ ] CA-4 `reply silent` → *sem confirmação* (`central_silent`) em ~3 s.
- [ ] CA-5 Gateway offline → *sem confirmação* (`gateway_silent`) em 15 s; ao voltar, nada é executado.
- [ ] CA-6 Mesmo `cmd_id` duas vezes → um único comando e uma única execução.
- [ ] CA-7 Comando vencido publicado direto no broker → `EXPIRED`, nada executado.
- [ ] CA-8 Relógio não sincronizado → `INVALID` (`clock_not_synced`) — teste unitário + bancada após boot.
- [ ] CA-9 Segundo comando com outro pendente → 409.
- [ ] CA-10 Após reset pelo watchdog, nenhum comando anterior é executado.
- [ ] CA-11 Nenhuma mensagem retida no tópico `cmd`.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|

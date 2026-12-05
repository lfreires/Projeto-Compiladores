# FT-004 — Eventos artificiais avançados e diagnóstico

| Campo | Valor |
|---|---|
| Status | IN_PROGRESS |
| Requisitos | RF-06 e RF-07 (lado do painel), RF-15, RF-25 |
| Contratos | [API v0.5 — Estados de manutenção e diagnóstico](../../contracts/api/README.md#estados-de-manutenção-e-diagnóstico-ft-004), evento `fault` do [MQTT v1](../../contracts/mqtt/README.md) |
| Depende de | FT-001, FT-003 (diagnóstico só para admin) |
| Decisões | D-026 (cenários só pelo console serial) |

## Objetivo
Exercitar, sem FPGA, todos os estados que a central poderá reportar: degradação, falhas,
isolamento, alarmes simultâneos, recuperação e perda de conexão, e mostrá-los no painel.

## Regras

| Situação | Resultado |
|---|---|
| `fault <z> on` / `fault <z> off` no console | Flag `fault` da zona muda; o gateway publica evento `fault` (`zone_fault`, `fault_active`) e o retrato |
| `isolate <z>` / `isolate <z> off` | Zona `ISOLADA` (cobertura reduzida, `deg`) ou de volta ao estado normal da central |
| `scenario simultaneous` | Zonas 1 e 2 em `AL_NORMAL` no mesmo retrato: dois eventos, um incidente |
| `scenario degraded <z>` | Zona em `AL_DEG` (alarme degradado) |
| `recover` | Sem falhas nem isolamentos; zonas no estado normal da central; `degraded` falso |
| Qualquer zona isolada, degradada ou em falha | `degraded` (MODO_DEGRADADO) verdadeiro no retrato simulado |
| Perda de conexão | Comandos já existentes: `hang` (watchdog) e o simulador (`offline`) |
| Painel | Isolada, em falha, degradada e modo degradado visíveis; tela Diagnóstico (só admin) com `diag`, firmware, boot e motivo do reset |

Os botões físicos continuam sendo as zonas 1–4 (D-026). Todo retrato simulado é `origin=debug`, `test=true`.

## Frentes de trabalho

| Frente | Branch | Arquivos/módulos (exclusivos) | Status |
|---|---|---|---|
| WS-A Backend | `ft-004/ws-a-backend` | `backend/**` (`fault_active` no `EventOut`), `contracts/api/**`, `contracts/mqtt/README.md` | IN_REVIEW |
| WS-B Firmware | `ft-004/ws-b-firmware` | `firmware/esp32/**` (`debug_source`, `report_diff`, `codec`), `tools/simulate_device.py` | IN_REVIEW |
| WS-C Painel | `ft-004/ws-c-frontend` | `frontend/**`, `docs/architecture/FRONTEND.md` | TODO |

## Critérios de aceitação
- [x] CA-1 `fault 2 on` gera evento `fault` (`zone_fault`, `fault_active=true`, zona 2) aceito pelo backend; `fault 2 off` gera o de encerramento.
- [x] CA-2 `isolate 3` reporta a zona 3 `ISOLADA` com `deg` e a central com `degraded=true`; `recover` desfaz tudo.
- [x] CA-3 `scenario simultaneous` abre um único incidente com as zonas 1 e 2.
- [x] CA-4 `scenario degraded 4` reporta `AL_DEG` e o incidente sai marcado como degradado.
- [ ] CA-5 O painel mostra zona isolada, em falha e degradada e o aviso de modo degradado, sem confundir com alarme.
- [ ] CA-6 A tela Diagnóstico (admin) mostra memória, sinal Wi-Fi, fila, reconexões, firmware, boot e motivo do reset; o morador não a vê.
- [ ] CA-7 O Histórico mostra "Falha ativada/encerrada" com a zona; `GET /api/events?type=fault` devolve `fault_active`.
- [x] CA-8 Testes nativos do firmware cobrem o evento `fault` (diferença de retratos e JSON) e os comandos novos não quebram os antigos.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-05 | WS-A | `uv run ruff check . ../tools`; `uv run pytest` com `TEST_DATABASE_URL`; OpenAPI regenerado (v0.5.0) | ruff limpo; 186 testes. Novos: `fault_active` guardado e devolvido em `fault` (início e fim), fixtures `device.maintenance.json` e `events.faults.json` validadas |
| 2026-12-05 | WS-B | `tools/test_firmware_native.ps1`; `pio run -e debug -e release`; `pio check -e debug` (branch `ft-004/ws-b-firmware`) | CA-8: 48 testes Unity, novos: falha de zona com mudança própria (início e fim), pior caso de 9 mudanças em ordem, evento `fault` no JSON (`zone_fault`, `fault_active`, sem `zone_state`); builds sem avisos; cppcheck sem defeitos |
| 2026-12-05 | WS-B | Simulador (`tools/simulate_device.py`) com os mesmos cenários, backend da `ft-004/ws-a-backend` no Docker | `fault`, `isolate`, `scenario simultaneous`/`degraded`, `recover` aceitos; incidente único com zonas 1, 2 e 4 (degradado) |
| 2026-12-05 | WS-B | Bancada: ESP32 com o firmware `debug` da `ft-004/ws-b-firmware`; console serial; backend do Docker | CA-1: `fault 2 on`/`off` → eventos `fault` Z2 `zone_fault` com `fault_active` true/false · CA-2: `isolate 3` → Z3 `ISOLADA` e `degraded=1`; `recover` → `degraded=0` · CA-3: `scenario simultaneous` → incidente #11 com zonas {1, 2} · CA-4: `scenario degraded 4` → `AL_DEG` e incidente #12 degradado · 0 mensagens rejeitadas |

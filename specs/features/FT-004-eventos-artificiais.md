# FT-004 — Eventos artificiais avançados e diagnóstico

| Campo | Valor |
|---|---|
| Status | DONE |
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
| WS-A Backend | `ft-004/ws-a-backend` | `backend/**` (`fault_active` no `EventOut`), `contracts/api/**`, `contracts/mqtt/README.md` | DONE |
| WS-B Firmware | `ft-004/ws-b-firmware` | `firmware/esp32/**` (`debug_source`, `report_diff`, `codec`), `tools/simulate_device.py` | DONE |
| WS-C Painel | `ft-004/ws-c-frontend` | `frontend/**`, `docs/architecture/FRONTEND.md` | DONE |

## Critérios de aceitação
- [x] CA-1 `fault 2 on` gera evento `fault` (`zone_fault`, `fault_active=true`, zona 2) aceito pelo backend; `fault 2 off` gera o de encerramento.
- [x] CA-2 `isolate 3` reporta a zona 3 `ISOLADA` com `deg` e a central com `degraded=true`; `recover` desfaz tudo.
- [x] CA-3 `scenario simultaneous` abre um único incidente com as zonas 1 e 2.
- [x] CA-4 `scenario degraded 4` reporta `AL_DEG` e o incidente sai marcado como degradado.
- [x] CA-5 O painel mostra zona isolada, em falha e degradada e o aviso de modo degradado, sem confundir com alarme.
- [x] CA-6 A tela Diagnóstico (admin) mostra memória, sinal Wi-Fi, fila, reconexões, firmware, boot e motivo do reset; o morador não a vê.
- [x] CA-7 O Histórico mostra "Falha ativada/encerrada" com a zona; `GET /api/events?type=fault` devolve `fault_active`.
- [x] CA-8 Testes nativos do firmware cobrem o evento `fault` (diferença de retratos e JSON) e os comandos novos não quebram os antigos.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-07 | WS-C | Ajustes da revisão; `cd frontend`; `pnpm lint`; `pnpm test`; `pnpm build` | Aprovados: Prettier/ESLint sem avisos, 212 testes em 14 arquivos e build. Diagnóstico vazio informa envio a cada 30 segundos. Histórico, Auditoria e Diagnóstico carregados sob demanda, com fallback e proteções preservadas; testes aguardam as telas e conferem papel, central e filtros. JS principal de 515,87 para 504,22 kB (161,65 kB gzip); arquivos separados de Histórico 2,68 kB, Auditoria 2,14 kB e Diagnóstico 6,00 kB. O aviso de chunk acima de 500 kB permanece, sem alterar o limite. Sem nova dependência ou alteração de contrato. |
| 2026-12-05 | WS-A | `uv run ruff check . ../tools`; `uv run pytest` com `TEST_DATABASE_URL`; OpenAPI regenerado (v0.5.0) | ruff limpo; 186 testes. Novos: `fault_active` guardado e devolvido em `fault` (início e fim), fixtures `device.maintenance.json` e `events.faults.json` validadas |
| 2026-12-05 | WS-B | `tools/test_firmware_native.ps1`; `pio run -e debug -e release`; `pio check -e debug` (branch `ft-004/ws-b-firmware`) | CA-8: 48 testes Unity, novos: falha de zona com mudança própria (início e fim), pior caso de 9 mudanças em ordem, evento `fault` no JSON (`zone_fault`, `fault_active`, sem `zone_state`); builds sem avisos; cppcheck sem defeitos |
| 2026-12-05 | WS-B | Simulador (`tools/simulate_device.py`) com os mesmos cenários, backend da `ft-004/ws-a-backend` no Docker | `fault`, `isolate`, `scenario simultaneous`/`degraded`, `recover` aceitos; incidente único com zonas 1, 2 e 4 (degradado) |
| 2026-12-05 | WS-B | Bancada: ESP32 com o firmware `debug` da `ft-004/ws-b-firmware`; console serial; backend do Docker | CA-1: `fault 2 on`/`off` → eventos `fault` Z2 `zone_fault` com `fault_active` true/false · CA-2: `isolate 3` → Z3 `ISOLADA` e `degraded=1`; `recover` → `degraded=0` · CA-3: `scenario simultaneous` → incidente #11 com zonas {1, 2} · CA-4: `scenario degraded 4` → `AL_DEG` e incidente #12 degradado · 0 mensagens rejeitadas |
| 2026-12-05 | WS-C | Branch `ft-004/ws-c-frontend` criada de `7d3be56`; `cd frontend`; `pnpm install`; `pnpm gen:api` e comparação SHA-256 antes/depois da geração final | `EventOut.fault_active` presente, API v0.5; geração idempotente (SHA-256 `22CDA081F22F5E12BCD9CDCCCB1D2EDF8CABFE83F5E847685B9610F1738E5945`). Sem dependências novas nem alterações de contrato. |
| 2026-12-05 | WS-C | `cd frontend`; `pnpm lint` | Aprovado: Prettier e ESLint, sem avisos. |
| 2026-12-05 | WS-C | `cd frontend`; `pnpm test` | Aprovado: 211 testes em 14 arquivos. Combinações de estado/flags, isolamento com falha, AL_DEG, aviso reportado, fault_active verdadeiro/falso/nulo/ausente, código desconhecido, formatação de diagnóstico, resets, diag nulo, menus e rota por papel, parâmetros compartilhados dos links. |
| 2026-12-05 | WS-C | `cd frontend`; `pnpm build` | Aprovado. JS principal 515,87 kB (164,81 kB gzip); Estatísticas 373,28 kB (112,03 kB gzip); CSS 47,53 kB (9,43 kB gzip). Permanece aviso do chunk principal acima de 500 kB; limite preservado. |
| 2026-12-05 | WS-C | `VITE_USE_FIXTURES=true`; `pnpm dev --port 5175 --strictPort`; `?fixture=maintenance`, admin e morador | CA-5: zona 2 em falha/degradada, zona 3 isolada/degradada e zona 4 com alarme degradado, cumulativos, sem transformar manutenção em alarme. Aviso com texto do contrato. CA-7: falha ativada na zona 2 e encerrada na zona 1, com código amigável. Diagnóstico: 176,9/151,2 kB, −71 dBm Regular, fila 2, descartes 0, reconexões 3, 1 h 10 min 10 s, reset Watchdog de tarefa. |
| 2026-12-05 | WS-C | Navegador em 375 px e 1440 px, temas claro/escuro: Painel, Histórico e Diagnóstico; `?fixture=empty`; acesso direto de morador | Cartões, selos, tabelas/eventos móveis e menus legíveis, sem transbordamento horizontal da página. Estado vazio explica a espera por diag. Morador sem item Diagnóstico e com "Sem permissão" no acesso direto. Menus eliminam filtros do Histórico e mantêm apenas central/parâmetros de fixtures. |
| 2026-12-05 | WS-C | `VITE_USE_FIXTURES=false`; `pnpm dev --port 5176 --strictPort`; API local v0.5.0; contas teste-admin/teste-morador | CA-6: Diagnóstico da ESP32 `central-01`, boot 72, firmware 0.1.0, reset POWERON → Ligação da alimentação; memória livre 180,9 kB, mínima 165,4 kB, fila/descartes 0 e reconexões 1. Horário e tempo ligado atualizados de 20:01:32 / 16 min 6 s para 20:02:32 / 17 min 6 s sem recarregar. Central compartilhada com as demais telas. Morador real recebe "Sem permissão"; API devolve diag nulo. |
| 2026-12-05 | WS-C | Histórico da ESP32 e `GET /api/events?device_id=central-01&type=fault&include_test=true&limit=2` autenticado | CA-7 conferido com registros reais existentes: IDs 337 (fault_active=false) e 336 (true), ambos zona 2, mostrados como Falha encerrada/ativada e Falha de zona. Não foram geradas novas falhas físicas nesta frente. |
| 2026-12-05 | WS-C | `uv run "D:\CamelCaseSolutions\Projetos\Projeto Newton\tools\simulate_device.py"`; `degraded on`, `press 1`, `zone 3 ISOLADA`, `zone 4 AL_DEG`, `disarm`, `arm`, `degraded off`, `offline` | API real + SSE: aviso de modo degradado, alarme confirmado, isolamento e alarme degradado aparecem sem recarregar; recuperação limpa as flags reportadas; Diagnóstico mantém últimos dados e mostra Offline/Desatualizado após LWT. Simulador encerrado. |
| 2026-12-05 | WS-C | Limites e encerramento | A ESP32 estava transmitindo diag em release, conforme registro da bancada; COM3 aberta sem reset/gravação e sem resposta ao help. Cenários novos de fault/isolate/scenario/recover não repetidos na placa; simulador disponível na pasta principal ainda sem esses comandos, usado com zone/degraded. Falha ativa do cartão validada por fixtures. Sessões e servidores próprios encerrados, viewport restaurado; sem incorporar commits posteriores do backend, push, merge ou PR. |
| 2026-12-08 | Integração | Merge no `main` de FT-004 (WS-A, WS-B, WS-C), FT-009 e FT-011; checks repetidos no `main` | Conflitos só em specs/decisões (linhas acrescentadas). Backend 186 testes; painel 212 testes, lint e build; firmware 65 testes nativos, debug/release e cppcheck; FPGA 5 testbenches e síntese GHDL; vetores em dia |

# FT-002 — Comandos de arme e desarme

| Campo | Valor |
|---|---|
| Status | DONE — as três frentes no `main`; critérios validados com o simulador e na ESP32 |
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
| WS-A Backend + simulador | `ft-002/ws-a-backend` | `backend/**` (módulo `commands`), `tools/simulate_device.py`, `contracts/api/**` | DONE |
| WS-B Firmware | `ft-002/ws-b-firmware` | `firmware/esp32/**` | DONE |
| WS-C Painel | `ft-002/ws-c-frontend` | `frontend/**` | DONE |

- **WS-A:** tabela `commands`; `POST /api/devices/{id}/commands`, `GET /api/devices/{id}/commands`,
  `GET /api/commands/{cmd_id}`; publicação MQTT; ingestão de `cmd_result`; varredura de expiração;
  aviso SSE `command`; simulador responde a comandos com os mesmos modos `reply`.
- **WS-B:** assinatura de `cmd`; decodificação e validação puras (testáveis no `native`); memória dos
  últimos 16 `cmd_id`; canal de comandos na `event_source` (gateway → origem → resultado);
  `reply accept|refuse|silent` no console; `cmd_result` pela outbox.
- **WS-C:** botões Armar/Desarmar, diálogo de confirmação no desarme, indicação de pendência,
  histórico curto de comandos, invalidação pelo aviso SSE `command`.

## Critérios de aceitação
- [x] CA-1 Armar pelo painel: pendente → confirmado em até 3 s; central reporta `ARMADA`.
- [x] CA-2 Desarmar exige confirmação no painel; a API recusa `DISARM` sem `confirm` (422).
- [x] CA-3 `reply refuse` → *recusado* com motivo; estado da central inalterado.
- [x] CA-4 `reply silent` → *sem confirmação* (`central_silent`) em ~3 s.
- [x] CA-5 Gateway offline → *sem confirmação* (`gateway_silent`) em 15 s; ao voltar, nada é executado.
- [x] CA-6 Mesmo `cmd_id` duas vezes → um único comando e uma única execução.
- [x] CA-7 Comando vencido publicado direto no broker → `EXPIRED`, nada executado.
- [x] CA-8 Relógio não sincronizado → `INVALID` (`clock_not_synced`) — teste unitário + bancada após boot.
- [x] CA-9 Segundo comando com outro pendente → 409.
- [x] CA-10 Após reset pelo watchdog, nenhum comando anterior é executado.
- [x] CA-11 Nenhuma mensagem retida no tópico `cmd`.

CA-1, CA-3, CA-4, CA-7, CA-8 e CA-10 verificados na ESP32; os demais, com o simulador no lugar da placa.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-04 | WS-A | `uv run ruff check . ../tools`; `uv run pytest` com `TEST_DATABASE_URL` | ruff limpo; 83 testes (ciclo de vida, contrato `cmd`/`cmd_result`, fixtures v0.2, validação do POST, 11 de integração do serviço) |
| 2026-12-04 | WS-A | Migração `0002` aplicada no backend do Docker | Tabela `commands` com índice único parcial de pendência |
| 2026-12-04 | WS-A | API + simulador `reply accept` | CA-1: `CONFIRMED`, central `ARMADA` em < 1 s · CA-6: mesmo `cmd_id` → 200 com o mesmo comando · CA-2: `DISARM` sem `confirm` → 422 |
| 2026-12-04 | WS-A | Simulador `reply refuse` | CA-3: `REFUSED` (`debug_refused`), central inalterada (`ARMADA`) |
| 2026-12-04 | WS-A | Simulador `reply silent` | `FORWARDED` → CA-4: `NO_RESPONSE` (`central_silent`) ~3 s depois · CA-9: segundo pedido → 409 com o `pending_cmd_id` certo |
| 2026-12-04 | WS-A | Sem gateway conectado | CA-5: `PENDING` → `NO_RESPONSE` (`gateway_silent`) após 15 s |
| 2026-12-04 | WS-A | Assinante novo no tópico `cmd` após vários comandos | CA-11: nenhuma mensagem retida |
| 2026-12-04 | WS-A | `openapi.json` regenerado (v0.2.0) | Endpoints, respostas 200/201/404/409/422/503 e campos de `CommandOut` iguais ao README do contrato; **o painel precisa rodar `pnpm gen:api` na WS-C** |
| 2026-12-04 | WS-B | `pio run -e debug -e release` | Compilam sem avisos do projeto; debug RAM 20,1% / flash 77,1% |
| 2026-12-04 | WS-B | `tools/test_firmware_native.ps1` | 34 testes Unity: guarda de comandos (validade, repetido, sem relógio, histórico limitado), ISO-8601, decodificação do `cmd` do contrato, `cmd_result` |
| 2026-12-04 | WS-B | `pio check -e debug` | Sem defeitos |
| 2026-12-04 | WS-B | Gravação na ESP32 para ensaio de bancada | **Pendente:** placa fora do alcance; firmware com comandos ainda não gravado. Falta validar na placa CA-1, CA-3, CA-4, CA-7, CA-8 e CA-10 |
| 2026-12-04 | WS-A | Revisão cruzada, item 1: resposta do gateway antes do `commit` | Reproduzido (teste de publicador que responde na hora: resposta descartada no código antigo). Correção: grava e confirma antes de publicar; falha do broker remove o registro (503) |
| 2026-12-04 | WS-A | Revisão cruzada, item 4: dois pedidos simultâneos com o mesmo `cmd_id` | Teste com barreira (os dois passam das verificações antes de gravar): o código antigo caía no caminho de 409; o corrigido devolve o mesmo comando ao perdedor, publicação única |
| 2026-12-04 | WS-A | `uv run pytest tests/integration/test_commands_service.py` (com `TEST_DATABASE_URL`) | 14 passando |
| 2026-12-04 | WS-B | Revisão cruzada, item 2: `cmd` entregue em fragmentos | Novo módulo puro `message_assembler` (buffer fixo de 512 bytes); 7 testes: inteiro, dois fragmentos, fora de ordem, sem início, grande demais, reinício, além do total |
| 2026-12-04 | WS-B | Revisão cruzada, item 3: campos obrigatórios e datas | `issued_at` e `requested_by` exigidos; 31/02, 29/02 em ano comum e 29/02/2100 recusados; 29/02/2000 e 2028 aceitos |
| 2026-12-04 | WS-B | Revisão cruzada, item 5: UUID em maiúsculas | `cmd_id` normalizado na decodificação e comparado em minúsculas no guarda: o mesmo UUID em caixa alta é `DUPLICATE` |
| 2026-12-04 | WS-B | `tools/test_firmware_native.ps1` antes e depois | Com o `codec`/`command_guard` antigos a suíte falha (saída 1); com as correções, 45 testes passando |
| 2026-12-04 | WS-B | `pio run -e debug -e release`; `pio check -e debug` | Builds ok sem avisos do projeto; cppcheck sem defeitos |
| 2026-12-04 | Integração | Merge no `main`; `pnpm gen:api` regenerando `frontend/src/api/schema.d.ts` com a API v0.2 | Tipos dos comandos incluídos; `pnpm lint`, 60 testes e build do painel passando |
| 2026-12-04 | WS-C | `git switch -c ft-002/ws-c-frontend main`, base `9dd8ce1`; conferir `CommandOut` e `CommandCreate` no schema | Branch criada a partir do main integrado; tipos presentes antes da implementação |
| 2026-12-04 | WS-C | `VITE_USE_FIXTURES=true`; ciclo local com exemplos de comandos; Vitest para confirmação, recusa e silêncio | PENDING → FORWARDED → resultado; nenhum fetch; overview preservado durante a pendência e novo retrato simulado somente após confirmação. Reenvio mantém o UUID; desarme sem confirmação é impedido |
| 2026-12-04 | WS-C | Backend local e `uv run "D:\CamelCaseSolutions\Projetos\Projeto Newton\tools\simulate_device.py"`; selecionar `central-sim`; `reply accept`; clicar Armar | CA-1: painel mostrou CONFIRMED e overview ARMADA em até 0,73 s, limite superior medido do clique até a leitura da interface. Durante a pendência, a ação ficou desabilitada e o estado reportado foi preservado |
| 2026-12-04 | WS-C | Abrir e cancelar o diálogo de Desarmar; repetir e confirmar; POST direto sem `confirm: true` | CA-2: cancelar não criou pedido; confirmar enviou DISARM e mostrou DESARMADA/CONFIRMED em até 0,63 s. API recusou o corpo sem confirmação com HTTP 422 |
| 2026-12-04 | WS-C | Simulador `reply refuse`; desarmar pelo painel com confirmação | CA-3: REFUSED com motivo `debug_refused` explicado; overview permaneceu ARMADA |
| 2026-12-04 | WS-C | Simulador `reply silent`; enviar pelo painel e acompanhar até o resultado | CA-4: FORWARDED com ação bloqueada → NO_RESPONSE/`central_silent`; 3,06 s entre emissão e conclusão no backend. Motivo visível e overview ARMADA preservado |
| 2026-12-04 | WS-C | Intermediário HTTP local de teste segura o POST iniciado online; comando `offline` no simulador; liberar POST para o backend real e acompanhar no painel | CA-5: offline visível, controles bloqueados, último estado ARMADA preservado; PENDING → NO_RESPONSE/`gateway_silent` em 15,67 s no backend. Ao reiniciar o simulador, nenhum desarme antigo executado; comando continuou terminal e central reportou ARMADA |
| 2026-12-04 | WS-C | Intermediário HTTP local injeta um pedido concorrente antes de encaminhar o POST do painel; backend e simulador reais, `reply silent` | CA-9: backend devolveu HTTP 409 com `pending_cmd_id`; painel avisou sobre a pendência, acompanhou o pedido existente até NO_RESPONSE e liberou o controle. Segundo clique normal permanece bloqueado durante pendência; nenhum código do backend alterado |
| 2026-12-04 | WS-C | `pnpm gen:api`; `git diff --exit-code -- src/api/schema.d.ts`; `pnpm lint`; `pnpm test`; `pnpm build` | Todos exit 0; schema sem diferença, formatação/ESLint sem avisos, 106 testes em 8 arquivos aprovados e build concluído (JS 153,48 kB gzip). HTTP 200/201/404/409/422/503, falha de rede, UUID no reenvio e polling sem SSE cobertos com respostas simuladas |
| 2026-12-04 | WS-C | Chrome Device Toolbar em 375 px e 1440 px, temas claro e escuro; inspecionar painel, diálogo e histórico; fechar diálogo por Escape | Quatro combinações visuais conferidas, sem corte dos controles ou overflow horizontal observado; diálogo legível nos dois tamanhos/temas; Escape fecha e restaura foco. Histórico dos cinco pedidos com status, motivo, horário e solicitante conferido |
| 2026-12-04 | WS-C | Encerramento da frente | IN_REVIEW; revisão cruzada pendente. Integração feita com simulador, sem acionar ou gravar a ESP32; os ensaios físicos da WS-B continuam pendentes. Nenhum push, merge ou PR |
| 2026-12-04 | WS-C | Revisão cruzada do painel | Aprovado sem achados bloqueantes |
| 2026-12-04 | Integração | `git merge --no-ff ft-002/ws-c-frontend` no `main` | Sem conflitos; checks do painel repetidos no `main` |
| 2026-12-05 | WS-B | `pio run -e debug -t upload` (firmware do `main`, `4411f97`) na ESP32 pela COM3; backend local com autenticação (FT-003) | Placa conectada ao broker por TLS (`boot_id=63`); comandos enviados pela API autenticada, `requested_by` = usuário |
| 2026-12-05 | WS-B | Bancada: DISARM e ARM com `reply accept` | CA-1: `CONFIRMED` em 0,42 s (ARMADA → DESARMADA) e 0,34 s (DESARMADA → ARMADA) |
| 2026-12-05 | WS-B | Bancada: `reply refuse` no console e DISARM | CA-3: `REFUSED` (`debug_refused`) em 0,30 s; central continuou ARMADA |
| 2026-12-05 | WS-B | Bancada: `reply silent` no console e DISARM | CA-4: `NO_RESPONSE` (`central_silent`) em 3,45 s; central continuou ARMADA |
| 2026-12-05 | WS-B | Bancada: DISARM com `expires_at` 9 min no passado publicado direto no broker (usuário `backend`) | CA-7: `cmd_result` `RECEIVED/EXPIRED`; nada executado, central ARMADA |
| 2026-12-05 | WS-B | Bancada: reinício pela serial e ARM válido publicado 0,3 s após a inscrição em `cmd`, antes do NTP | CA-8: `RECEIVED/INVALID` (o único `INVALID` do guarda é `clock_not_synced`); nada executado |
| 2026-12-05 | WS-B | Bancada: `hang` no console e DISARM pela API durante o travamento | DISARM → `NO_RESPONSE` (`gateway_silent`) em 15,55 s; reset `TASK_WDT` (`boot_id=64`), reconexão e inscrição sem receber nem executar o DISARM antigo. CA-10: central ARMADA |

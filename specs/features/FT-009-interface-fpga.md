# FT-009 — Interface FPGA ↔ ESP32 (contrato + Hardware Source)

| Campo | Valor |
|---|---|
| Status | IN_PROGRESS |
| Requisitos | RF-12, RF-13 (reler estado após reboot), RNF-01 |
| Contratos | [contracts/fpga](../../contracts/fpga/README.md) v1 e [`test-vectors.json`](../../contracts/fpga/test-vectors.json) |
| Depende de | FT-001, FT-002 (comandos) |
| Decisões | D-027 (UART + GPIOs dedicados) |

## Objetivo
Especificar o protocolo físico e lógico com a Basys 3 e implementar o `fpga_source` no firmware,
testável sem a placa por vetores de teste e por um adaptador USB-serial.

## Regras

| Situação | Resultado |
|---|---|
| `STATE` válido diferente do anterior | Retrato entregue ao gateway (`origin=fpga`, `test` do bit 3); igual ao anterior não gera nada |
| Boot da ESP32 | `STATE_REQUEST` a cada 500 ms; nada publicado antes do primeiro `STATE` (invariante 5) |
| Nenhum quadro por 3 s | Enlace parado: mantém o último retrato e volta a pedir `STATE` |
| Lixo, CRC errado ou tamanho > 16 | Quadro descartado; volta a procurar `0xA5` |
| Comando do gateway | `CMD` com etiqueta 1..255; sem `CMD_ACK` em 200 ms, reenvia a mesma etiqueta (até 3 envios) |
| `CMD_RESULT` | Vira `cmd_result` `COMPLETED` com motivo e estado efetivo; resultado repetido é ignorado |
| `HEARTBEAT` | Alterna a cada 250 ms; o FPGA pulsa `EN_RESET` sem bordas por 2 s |
| Pino `MODO_DEGRADADO` diferente do `STATE` por 1 s | Só registro no log (o quadro vale) |

## Frentes de trabalho

| Frente | Branch | Arquivos/módulos (exclusivos) | Status |
|---|---|---|---|
| WS-B Firmware | `ft-009/ws-b-firmware` | `firmware/esp32/**` (`fpga_link`, `fpga_source`, `main`, `app_config`), `contracts/fpga/**`, `tools/fpga_protocol.py`, `tools/fpga_emulator.py`, `tools/test_firmware_native.ps1`, `.github/workflows/ci.yml`, `docs/hardware/ESP32_PINOUT.md`, `docs/architecture/FIRMWARE.md` | IN_REVIEW |

VHDL fica para a Etapa 2 e deve usar os mesmos vetores.

## Critérios de aceitação
- [x] CA-1 Contrato com ligações, quadro, tabela de bits, CRC, tempos, comandos e exemplos.
- [x] CA-2 Vetores gerados por implementação independente (`tools/fpga_protocol.py`); o firmware decodifica e codifica todos iguais (testes nativos), e o CI confere que os vetores estão em dia.
- [x] CA-3 O receptor acha exatamente os quadros válidos em fluxos com lixo, CRC errado, `0xA5` dentro dos dados e tamanho inválido; payloads fora do protocolo são recusados.
- [x] CA-4 Comando sem confirmação é reenviado com a mesma etiqueta (3 envios) e depois abandonado; confirmado, espera o resultado; resultado repetido não gera segundo `cmd_result`.
- [x] CA-5 Build `release` com `fpga_source` compila sem avisos e passa no cppcheck; o `debug` continua sem ele.
- [x] CA-6 Bancada com adaptador USB-serial no lugar da FPGA (`tools/fpga_emulator.py`): `STATE` vira `state` MQTT; `CMD` → `CMD_ACK` → `CMD_RESULT` vira `cmd_result`; sem confirmação, 3 envios com a mesma etiqueta; sem quadros por 3 s, `STATE_REQUEST`.
- [ ] CA-7 `HEARTBEAT` medido em 250 ms e `EN_RESET` reiniciando a ESP32 (precisa de instrumento ou da Basys 3; Etapa 2).

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-05 | WS-B | `uv run tools/fpga_protocol.py --check` | Vetores em dia; CRC-8/SMBUS confere com o valor de checagem padrão (`123456789` → `F4`) |
| 2026-12-05 | WS-B | `tools/test_firmware_native.ps1` (agora monta o repositório inteiro para ler `contracts/fpga`) | 55 testes Unity; `test_fpga_link` com 10: CRC, 3 `STATE` com todos os campos, `CMD_ACK`, 2 `CMD_RESULT`, 3 quadros da ESP32 byte a byte, 5 fluxos, 4 payloads inválidos e tabela de etiquetas (retransmissão, abandono, limite, etiqueta 0 pulada) |
| 2026-12-05 | WS-B | `pio run -e debug -e release`; `pio check -e debug` e `-e release` | Builds sem avisos do projeto (release: flash 73,2%, RAM 20,3%); cppcheck sem defeitos nos dois. CI passa a analisar também o release e conferir os vetores |
| 2026-12-05 | WS-B | Bancada: ESP32 com `release` (COM3) + adaptador CH340 em 3,3 V (COM4: TXD→GPIO16, RXD→GPIO17, GND) rodando `tools/fpga_emulator.py`; backend do Docker | Boot com o emulador mudo: `STATE_REQUEST` a cada ~500 ms e nenhum `state`/evento publicado antes do primeiro `STATE` (invariante 5); no primeiro `STATE`, retrato com `origin=fpga`, `test=true` |
| 2026-12-05 | WS-B | Bancada: `press 1` no emulador; DISARM e ARM pela API autenticada | `zone_state_changed` Z1 `AL_NORMAL` `origin=fpga` · DISARM: `CMD` etiqueta 1 → `CMD_ACK` → `STATE` → `CMD_RESULT`, `cmd_result` `CONFIRMED` em 0,39 s, central DESARMADA; ARM `CONFIRMED` em 0,33 s |
| 2026-12-05 | WS-B | Bancada: emulador em `reply noack`; DISARM pela API | `CMD` etiqueta 3 enviado 3 vezes (4,783 s, 4,984 s, 5,187 s: ~200 ms) e abandonado; gateway respondeu `NO_RESPONSE` (`central_silent`) em 3,34 s; central inalterada |
| 2026-12-05 | WS-B | Bancada: emulador `mute` por 6 s | Último quadro em 10,05 s; `STATE_REQUEST` a partir de 13,07 s (3 s) a cada 500 ms; ao voltar, `STATE` respondido e enlace restabelecido |
| 2026-12-05 | WS-B | `HEARTBEAT` (GPIO 4) e `EN_RESET` | **Não medidos:** o adaptador não tem entrada livre e não há instrumento na bancada; fica para a Etapa 2 com a Basys 3 (CA-7) |
| 2026-12-08 | Integração | Merge no `main` de FT-004 (WS-A, WS-B, WS-C), FT-009 e FT-011; checks repetidos no `main` | Conflitos só em specs/decisões (linhas acrescentadas). Backend 186 testes; painel 212 testes, lint e build; firmware 65 testes nativos, debug/release e cppcheck; FPGA 5 testbenches e síntese GHDL; vetores em dia |

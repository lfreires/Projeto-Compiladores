# Pinagem da ESP32 (WROOM-32 DevKit)

Fonte de verdade em código: `firmware/esp32/include/app_config.h`. Este documento explica as escolhas.
Ligação com a Basys 3, sensores e atuadores: [BASYS3_PINOUT.md](BASYS3_PINOUT.md).
Modelo exato do DevKit (30 ou 38 pinos) e do chip: confirmar ao conectar a placa (a gravação com
`pio run -t upload` imprime a linha `Chip is ESP32-...`).

| GPIO | Uso | Direção | Etapa | Observação |
|---|---|---|---|---|
| 32 | Botão Z1 (debug) | Entrada, pull-up interno, ativo em 0 | E1 | Botão entre o pino e GND |
| 33 | Botão Z2 (debug) | Entrada, pull-up interno | E1 | |
| 25 | Botão Z3 (debug) | Entrada, pull-up interno | E1 | |
| 26 | Botão Z4 (debug) | Entrada, pull-up interno | E1 | |
| 2 | LED de status | Saída | E1 | LED da placa na maioria dos DevKits; pino de strapping, seguro como saída após o boot |
| 16 / 17 | UART2 RX / TX com a Basys 3 | Entrada / saída | E2 (firmware pronto, FT-009) | 115200 8N1 ([contrato](../../contracts/fpga/README.md), D-027) |
| 4 | `HEARTBEAT` para o FPGA | Saída | E2 (firmware pronto, FT-009) | Alterna a cada 250 ms |
| 34 | `MODO_DEGRADADO` do FPGA | Entrada | E2 (firmware pronto, FT-009) | Só entrada, sem pull-up interno (ok: sinal ativo do FPGA) |
| EN | Reset externo pelo FPGA | — | E2 (só hardware) | Via transistor/coletor aberto; nunca ligar saída direto |

## Pinos a evitar

| Pinos | Motivo |
|---|---|
| 6–11 | Ligados à memória flash interna |
| 0, 2, 5, 12, 15 | Strapping: definem o modo de boot (usar só com cuidado) |
| 34–39 | Somente entrada e sem pull-up interno (inadequados para botões sem resistor externo) |
| 1, 3 | UART0 (USB/console serial) |

## Níveis elétricos

GPIOs da ESP32 e da Basys 3 trabalham em 3,3 V (RNF-09). Ligações diretas entre as duas placas
devem compartilhar GND. Sinais de 5 V (ex.: ECHO do HC-SR04) exigem adaptação de nível.

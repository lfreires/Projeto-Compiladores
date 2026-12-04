# Contrato FPGA ↔ ESP32 — rascunho

**Status:** DRAFT — aguarda a decisão **P-02** (UART, GPIO paralelo ou UART + GPIOs dedicados).
**Feature:** [FT-009](../../specs/features/FT-009-interface-fpga.md).

Este documento fixa **o que** a interface precisa transportar, para que a Etapa 2 não exija
mudanças no gateway, no contrato MQTT, no backend ou no painel. O **como** (pinos, frames, bits)
será especificado após a decisão, com tabelas de bits, exemplos de frames e vetores de teste
reproduzíveis em `contracts/test-vectors/`.

## 1. Invariantes

1. A Basys 3 é a autoridade: a ESP32 nunca deduz estado, apenas repassa.
2. O alarme local não depende da interface: falha na ligação com a ESP32 não altera a decisão do FPGA.
3. **Recebimento ≠ execução:** o FPGA confirma que recebeu um pedido e, separadamente, informa o resultado (aceito/recusado + estado efetivo).
4. Pedido com identificador repetido devolve o resultado já conhecido, sem nova execução.
5. Após reinício da ESP32, ela pede o estado completo ao FPGA antes de publicar qualquer `state`.

## 2. Informação a transportar

| Informação | Direção | Mapeia para |
|---|---|---|
| Estado de cada zona (6 estados) | FPGA → ESP | `CentralReport.zones[n].state` → MQTT `zone_state` |
| `AL_Z[3:0]`, `DEG_Z[3:0]`, `F_Z[3:0]` | FPGA → ESP | `al`, `deg`, `fault` |
| Sensores qualificados A/B por zona (opcional) | FPGA → ESP | `sensors.a/b` |
| `MODO_DEGRADADO` | FPGA → ESP | `degraded` |
| Estado da central (`DESARMADA`, `ARMADA`, `ATRASO`, `DISPARO`) | FPGA → ESP | `central_state` |
| Modo de teste/injeção de falha ativo | FPGA → ESP | `test` |
| Pedido de arme/desarme (+ identificador curto) | ESP → FPGA | MQTT `cmd` |
| Confirmação de recebimento do pedido | FPGA → ESP | `cmd_result` `RECEIVED` |
| Resultado (aceito/recusado, motivo, estado efetivo) | FPGA → ESP | `cmd_result` `COMPLETED` |
| Pedido de estado completo (resincronização) | ESP → FPGA | após boot/reconexão |
| Heartbeat da ESP32 | ESP → FPGA | supervisão externa (PDF-19) |
| Reset da ESP32 via EN | FPGA → ESP | recuperação externa, com prazo de boot e limite de tentativas |

## 3. Alternativas em avaliação (P-02)

| Alternativa | Pinos | Prós | Contras |
|---|---|---|---|
| UART pura | 2 | Fácil de depurar (analisador/USB-serial), extensível | Heartbeat e reset ainda exigem GPIOs; protocolo com CRC e ACK em VHDL |
| GPIO paralelo (como no PDF-18) | ~16+ | Literal ao material; latência mínima | Muitos fios na maquete; difícil de evoluir; handshake REQ/ACK manual |
| **UART + GPIOs dedicados** | 2 + 3 (`HEARTBEAT`, `EN_RESET`, `MODO_DEGRADADO`) | Dados ricos pela UART e sinais críticos independentes do protocolo | Um pouco mais de fiação que UART pura |

Recomendação preliminar: **UART + GPIOs dedicados** — preserva heartbeat, reset externo e
`MODO_DEGRADADO` mesmo se o protocolo serial falhar. Decisão final na rodada de comunicação.

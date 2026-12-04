# FT-009 — Interface FPGA ↔ ESP32 (contrato + Hardware Source)

| Campo | Valor |
|---|---|
| Status | DRAFT |
| Requisitos | RF-12, RF-13 (reler estado após reboot), RNF-01 |
| Contratos | [contracts/fpga](../../contracts/fpga/README.md) (rascunho) |
| Depende de | FT-001; decisão **P-02** |

## Objetivo
Especificar o protocolo físico e lógico com a Basys 3 e implementar o `fpga_source` no firmware,
testável sem a placa por meio de vetores de teste enviados de um adaptador USB-serial.

## Escopo preliminar
- Protocolo: baud rate, frames, delimitação, versão, tipos, CRC, ACK/NACK, timeout, retransmissão,
  deduplicação, ressincronização; tabelas de bits; exemplos; vetores em `contracts/test-vectors/`.
- GPIOs dedicados (heartbeat, reset via EN, `MODO_DEGRADADO`), conforme P-02.
- `fpga_source` produz `CentralReport` — sem mudanças em gateway, MQTT, backend ou painel.

## Fora de escopo
VHDL (Etapa 2).

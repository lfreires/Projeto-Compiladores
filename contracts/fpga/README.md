# Contrato FPGA ↔ ESP32 — v1

**Status:** v1 (D-027: UART + GPIOs dedicados) · **Feature:** [FT-009](../../specs/features/FT-009-interface-fpga.md)
· **Vetores de teste:** [`test-vectors.json`](test-vectors.json), gerados por
[`tools/fpga_protocol.py`](../../tools/fpga_protocol.py) (referência independente do firmware).

A interface leva à ESP32 o retrato completo da central e devolve à Basys 3 os pedidos de
arme/desarme, sem exigir mudanças no gateway, no contrato MQTT, no backend ou no painel.

## 1. Invariantes

1. A Basys 3 é a autoridade: a ESP32 nunca deduz estado, apenas repassa.
2. O alarme local não depende da interface: falha na ligação com a ESP32 não altera a decisão do FPGA.
3. **Recebimento ≠ execução:** o FPGA confirma que recebeu um pedido (`CMD_ACK`) e, separadamente,
   informa o resultado (`CMD_RESULT`: aceito/recusado + estado efetivo).
4. Pedido com etiqueta repetida devolve o resultado já conhecido, sem nova execução.
5. Após reinício da ESP32, ela pede o estado completo (`STATE_REQUEST`) e só publica `state`
   depois do primeiro `STATE` do FPGA.

## 2. Ligações físicas

Níveis de 3,3 V nas duas placas (RNF-09). Pinos da ESP32 em
[`docs/hardware/ESP32_PINOUT.md`](../../docs/hardware/ESP32_PINOUT.md); lado da Basys 3 e diagramas de
ligação em [`docs/hardware/BASYS3_PINOUT.md`](../../docs/hardware/BASYS3_PINOUT.md). Implementação em VHDL:
[`fpga/basys3`](../../fpga/basys3/README.md).

| Sinal | ESP32 | Sentido | Regra |
|---|---|---|---|
| `UART_TX` (dados do FPGA) | GPIO 16 (RX2) | FPGA → ESP | 115200 baud, 8N1, sem controle de fluxo |
| `UART_RX` (dados da ESP) | GPIO 17 (TX2) | ESP → FPGA | idem |
| `HEARTBEAT` | GPIO 4 | ESP → FPGA | A ESP32 alterna o nível a cada 250 ms. Sem nenhuma borda por **2 s**, o FPGA pulsa `EN_RESET` |
| `EN_RESET` | EN | FPGA → ESP | Coletor/dreno aberto (transistor), nunca saída direta. Pulso baixo de ≥ 10 ms. Depois de um reset, o FPGA espera **10 s** de partida antes de voltar a supervisionar, e para após **3 resets seguidos** sem `HEARTBEAT` |
| `MODO_DEGRADADO` | GPIO 34 | FPGA → ESP | Nível alto = modo degradado. Canal independente do protocolo; a ESP32 só registra divergência com o `STATE` |
| GND comum | GND | — | Obrigatório |

## 3. Quadro

```text
| SYNC 0xA5 | TIPO | TAMANHO (0..16) | DADOS (TAMANHO bytes) | CRC |
```

- **CRC:** CRC-8/SMBUS (polinômio 0x07, valor inicial 0x00, sem reflexão, sem XOR final), calculado
  sobre `TIPO`, `TAMANHO` e `DADOS`. Valor de checagem: `"123456789"` → `0xF4`.
- Não há escape: o receptor usa o `TAMANHO`. Depois de `TAMANHO` > 16 ou CRC errado, ele descarta o
  quadro e volta a procurar `0xA5` no byte seguinte. A perda é coberta pelo `STATE` periódico e pela
  retransmissão de comandos.
- Bits numerados do menos significativo (bit 0) para o mais significativo. Nos campos por zona, o
  bit 0 é a zona 1 e o bit 3 é a zona 4.

| Tipo | Código | Sentido | Tamanho |
|---|---|---|---|
| `STATE` | `0x01` | FPGA → ESP | 9 |
| `CMD_ACK` | `0x02` | FPGA → ESP | 1 |
| `CMD_RESULT` | `0x03` | FPGA → ESP | 4 |
| `CMD` | `0x81` | ESP → FPGA | 2 |
| `STATE_REQUEST` | `0x82` | ESP → FPGA | 0 |

### 3.1 `STATE` — retrato completo

Enviado a **cada mudança** e, sem mudanças, **a cada 1 s**; também em resposta a `STATE_REQUEST`.

| Byte | Bits | Campo |
|---|---|---|
| 0 | 7..0 | Versão do protocolo = `1` (outra versão é descartada) |
| 1 | 1..0 | Estado da central: 0 `DESARMADA`, 1 `ARMADA`, 2 `ATRASO`, 3 `DISPARO` |
| 1 | 2 | `MODO_DEGRADADO` |
| 1 | 3 | Modo de teste/injeção de falha ativo (vira `test` no MQTT) |
| 2 | 3..0 / 7..4 | Estado da zona 1 / zona 2 |
| 3 | 3..0 / 7..4 | Estado da zona 3 / zona 4 |
| 4 | 3..0 / 7..4 | `AL_Z[4:1]` / `DEG_Z[4:1]` |
| 5 | 3..0 | `F_Z[4:1]` (falha por zona; bits 7..4 = 0) |
| 6 | 3..0 / 7..4 | Sensor A: leitura válida por zona / valor (1 = ativo) |
| 7 | 3..0 / 7..4 | Sensor B: idem |
| 8 | 7..0 | Contador de quadros do FPGA (0..255, informativo) |

Estado da zona: 0 `ISOLADA`, 1 `MONITORA`, 2 `VIGIA`, 3 `CONFIRMA`, 4 `AL_NORMAL`, 5 `AL_DEG`
(códigos 6..15 tornam o quadro inválido). Leitura de sensor inválida (bit de válido = 0) vira
`null` no MQTT.

### 3.2 Comandos

| Quadro | Dados |
|---|---|
| `CMD` | byte 0 = etiqueta (1..255; 0 não é usada) · byte 1 = 0 `ARM`, 1 `DISARM` |
| `CMD_ACK` | byte 0 = etiqueta recebida |
| `CMD_RESULT` | byte 0 = etiqueta · byte 1 = 1 `CONFIRMED`, 2 `REFUSED` · byte 2 = motivo · byte 3 = estado efetivo da central (código da tabela acima) |

Motivo: 0 nenhum, 1 `already_in_state`, 2 `not_allowed`, 3 `busy` (o texto segue para o
`cmd_result` MQTT).

- O FPGA responde `CMD_ACK` em até **100 ms**. Sem confirmação em **200 ms**, a ESP32 reenvia o
  mesmo quadro (mesma etiqueta), no máximo **3 envios**. Depois disso desiste; o gateway já informa
  `NO_RESPONSE` pelo prazo de 3 s da FT-002.
- O FPGA lembra as **4 últimas etiquetas** com o resultado: etiqueta repetida recebe de novo
  `CMD_ACK` e o mesmo `CMD_RESULT`, sem executar outra vez (invariante 4).
- A mudança de estado causada pelo comando sai também num `STATE`, como qualquer outra mudança.

### 3.3 Enlace

- A ESP32 considera o enlace parado sem nenhum quadro válido por **3 s**. Ela mantém o último retrato
  conhecido (não inventa estado) e manda `STATE_REQUEST` a cada 500 ms até voltar.
- No boot, a ESP32 manda `STATE_REQUEST` a cada 500 ms até o primeiro `STATE` (invariante 5).

## 4. Exemplos

| Quadro | Bytes |
|---|---|
| `STATE`: armada, quatro zonas em `VIGIA`, contador 7 | `A5 01 09 01 01 22 22 00 00 00 00 07 30` |
| `STATE`: disparo, degradado, teste; Z1 `AL_NORMAL`, Z2 `CONFIRMA`, Z3 `ISOLADA` com falha, Z4 `AL_DEG` | `A5 01 09 01 0F 34 50 CB 04 33 9B C8 AD` |
| `CMD` `ARM`, etiqueta 1 | `A5 81 02 01 00 E4` |
| `CMD_ACK` etiqueta 42 | `A5 02 01 2A 15` |
| `CMD_RESULT` 42 confirmado, central `DESARMADA` | `A5 03 04 2A 01 00 00 CD` |
| `STATE_REQUEST` | `A5 82 00 9C` |

Todos os vetores, inclusive fluxos com lixo, CRC errado e quadros inválidos, estão em
`test-vectors.json`. O firmware os confere nos testes nativos (`test_fpga_link`); a bancada de
testes do VHDL (Etapa 2) deve usar os mesmos.

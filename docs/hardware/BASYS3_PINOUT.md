# Ligações da Basys 3 — sensores, ESP32 e atuadores

Guia de montagem da central (FT-011). Pinos definidos em
[`fpga/basys3/constraints/basys3.xdc`](../../fpga/basys3/constraints/basys3.xdc); lado da ESP32 em
[`ESP32_PINOUT.md`](ESP32_PINOUT.md); protocolo em [`contracts/fpga`](../../contracts/fpga/README.md).

> **Regra de ouro:** tudo que entra na Basys 3 precisa estar em **3,3 V**. Sinal de 5 V (como o
> ECHO do HC-SR04) passa por divisor resistivo. GND de todas as placas e fontes ligados juntos.

## 1. Visão geral

```mermaid
flowchart LR
    subgraph Sensores
        Z1["Zona 1<br/>PIR + óptico"]
        Z2["Zona 2<br/>reed + ultrassom"]
        Z3["Zona 3<br/>vibração + IR"]
        Z4["Zona 4<br/>som + toque"]
    end
    subgraph Basys3["Basys 3 (decide)"]
        FPGA["Central perimetral<br/>MEFs + atrasos + alarme"]
    end
    subgraph ESP["ESP32 (repassa)"]
        GW["Gateway<br/>UART ↔ MQTT/TLS"]
    end
    Z1 & Z2 -->|Pmod JA| FPGA
    Z3 & Z4 -->|Pmod JXADC| FPGA
    FPGA <-->|"Pmod JB: UART + 3 GPIOs"| GW
    FPGA -->|Pmod JC| ACT["Sirene, estrobo, névoa<br/>(via estágio de potência)"]
    GW -->|Wi-Fi| NUVEM["Broker MQTT → backend → painel web"]
```

Montagem completa: as quatro montagens das seções 3 a 5 numa figura só, todas ligadas à mesma
Basys 3 (cada figura de seção mostra o mesmo trecho em tamanho maior):

![Montagem completa](img/visao_geral.svg)

A FPGA é a autoridade: o alarme local funciona mesmo sem a ESP32. A ESP32 só transmite o retrato
completo da central e repassa os pedidos de arme/desarme do painel.

## 2. Como contar os pinos de um Pmod

Cada Pmod da Basys 3 tem 12 furos em duas fileiras. Olhando a placa de frente, com o conector na
borda:

```text
   fileira de cima:   1    2    3    4   GND  3V3      (pinos 1..4, 5 = GND, 6 = 3,3 V)
   fileira de baixo:  7    8    9   10   GND  3V3      (pinos 7..10, 11 = GND, 12 = 3,3 V)
```

O pino 1 é marcado na serigrafia ("JA1", "JB1"...). Nos desenhos de montagem o número de cada pino
aparece à esquerda do furo; o GND e o 3,3 V usados são os da fileira de baixo (pinos 11 e 12). Os pinos 3V3 de um Pmod aguentam pouca
corrente: alimente o HC-SR04 e o PIR por fonte externa de 5 V (com GND comum), não pelo Pmod.

## 3. Sensores

| Zona | Sensor | Sinal na FPGA | Pmod | Pino FPGA | Ativo em | Alimentação | Observação |
|---|---|---|---|---|---|---|---|
| 1 | PIR HC-SR501 (A) | `z1_pir` | JA1 | J1 | 1 | 5 V externo | Saída já é 3,3 V |
| 1 | Óptico FC-51/TCRT5000 (B) | `z1_opt` | JA2 | L2 | **0** | 3,3 V | Pull-up interno: fio solto = repouso |
| 1 | Falha externa | `z1_falha` | JA3 | J2 | 1 | — | Opcional; solto = sem falha |
| 2 | Reed switch NA (A) | `z2_reed` | JA4 | G2 | **0** = porta aberta | 3,3 V | Porta fechada: o ímã fecha o contato e o pino lê 1. Fio solto = porta aberta (D-034) |
| 2 | HC-SR04 ECHO (B) | `z2_echo` | JA7 | H1 | objeto a menos de ~5 cm | 5 V externo | **Divisor 1 kΩ / 2 kΩ** (5 V → 3,3 V). Em repouso, nada a menos de ~7 cm na frente (D-032) |
| 2 | HC-SR04 TRIG | `z2_trig` | JA9 | H2 | saída | — | 3,3 V é aceito como nível alto pelo HC-SR04 |
| 2 | Falha externa | `z2_falha` | JA8 | K2 | 1 | — | O ultrassom também gera falha sozinho (sem eco) |
| 3 | Vibração SW-420 (A) | `z3_vib` | XA8 | M3 | **0** | 3,3 V | DO-LED aceso = ativo; pull-up interno; pulso curto esticado para 150 ms (D-033) |
| 3 | IR reflexivo (B) | `z3_ir` | XA1 | J3 | **0** | 3,3 V | LED de sinal aceso = ativo; pull-up interno: fio solto = repouso (D-033) |
| 3 | Falha externa | `z3_falha` | XA2 | L3 | 1 | — | Opcional |
| 4 | Microfone KY-038, saída D0 (A) | `z4_mic` | XA3 | M2 | 1 | 3,3 V | Ajuste o limiar no trimpot; pulso esticado 150 ms |
| 4 | Toque TTP223 (B) | `z4_cap` | XA4 | N2 | 1 | 3,3 V | — |
| 4 | Falha externa | `z4_falha` | XA7 | K3 | 1 | — | Opcional |

O JXADC é usado como GPIO digital comum (`XA1`..`XA4` na fileira de cima, `XA7`..`XA10` na de baixo).

### Montagem na protoboard

Os desenhos de montagem abaixo são gerados a partir do XDC por [`tools/hardware_diagrams.py`](../../tools/hardware_diagrams.py) (o CI confere que estão em dia).

![Zonas 1 e 2 no Pmod JA](img/zonas_1_2.svg)

![Zonas 3 e 4 no Pmod JXADC](img/zonas_3_4.svg)

Divisor do ECHO (zona 2):

```text
   HC-SR04 ECHO ──[ 1 kΩ ]──┬──── JA7 (z2_echo)
                            │
                         [ 2 kΩ ]
                            │
                           GND
```

## 4. ESP32 ↔ Basys 3 (Pmod JB)

```mermaid
flowchart LR
    subgraph ESP32
        TX2["GPIO 17 (TX2)"]
        RX2["GPIO 16 (RX2)"]
        HB["GPIO 4 (HEARTBEAT)"]
        DEG["GPIO 34 (MODO_DEGRADADO)"]
        EN["EN (reset)"]
        G1["GND"]
    end
    subgraph JB["Basys 3 — Pmod JB"]
        JB1["JB1 · A14 · esp_rx"]
        JB2["JB2 · A16 · esp_tx"]
        JB3["JB3 · B15 · esp_hb"]
        JB4["JB4 · B16 · esp_deg"]
        JB7["JB7 · A15 · esp_rst"]
        G2["JB5 · GND"]
    end
    TX2 --> JB1
    JB2 --> RX2
    HB --> JB3
    JB4 --> DEG
    JB7 -->|"transistor"| EN
    G1 --- G2
```

| ESP32 | Sentido | Basys 3 | Sinal | Função |
|---|---|---|---|---|
| GPIO 17 (TX2) | → | JB1 (A14) | `esp_rx` | Comandos da ESP32 (UART 115200 8N1) |
| GPIO 16 (RX2) | ← | JB2 (A16) | `esp_tx` | Retrato `STATE` e respostas |
| GPIO 4 | → | JB3 (B15) | `esp_hb` | HEARTBEAT: alterna a cada 250 ms |
| GPIO 34 | ← | JB4 (B16) | `esp_deg` | MODO_DEGRADADO (canal independente) |
| EN | ← (via transistor) | JB7 (A15) | `esp_rst` | A FPGA reinicia a ESP32 travada |
| GND | — | JB5 | — | **Obrigatório** |

Os dois lados trabalham em 3,3 V: ligação direta, sem conversor. Não ligue o 3V3 do Pmod no 3V3 da
ESP32; cada placa usa a própria alimentação (USB).

Montagem na protoboard:

![ESP32 ligada ao Pmod JB](img/esp32_basys3.svg)

Reset da ESP32 pela FPGA (nunca ligue o pino da FPGA direto no EN):

```text
   JB7 (esp_rst) ──[ 1 kΩ ]──┐
                             B
                      NPN (BC547/2N2222)
                             E ── GND
                             C ── EN da ESP32
```

Com `esp_rst = 1` o transistor puxa o EN para GND e a ESP32 reinicia. A supervisão só age com a
chave **SW15** ligada: 2 s sem HEARTBEAT → pulso de 20 ms → 10 s de carência → no máximo 3 tentativas.

Testar sem a FPGA: um adaptador USB-serial em **3,3 V** no lugar do JB1/JB2 com
`uv run tools/fpga_emulator.py --port COMx` (ver FT-009).

## 5. Atuadores (Pmod JC)

| Sinal | Pmod | Pino | Liga quando |
|---|---|---|---|
| `sirene` | JC7 | L17 | DISPARO confirmado pelos dois sensores de uma zona; fica até o desarme |
| `estrobo` | JC8 | M19 | Qualquer DISPARO, inclusive degradado (um sensor só ou com falha); fica até o desarme |
| `nevoa` | JC9 | P17 | DISPARO confirmado, por 15 s (uma vez por disparo) |

O pino da FPGA fornece poucos miliamperes em 3,3 V: use sempre um estágio de potência.

```text
                    +V da carga (5 V ou 12 V)
                           │
                     ┌─────┴─────┐
                     │   CARGA   │   (sirene, estrobo, relé da bomba)
                     └─────┬─────┘     relé/bobina: diodo 1N4007 em paralelo,
                           │           com o catodo no +V
   JCx ──[ 1 kΩ ]──── B   C┘
                     NPN (TIP120 / 2N2222 conforme a corrente)
                          E
                          │
                         GND (comum com a Basys 3)
```

Um módulo de relé de 3,3 V com optoacoplador também serve (ligue o IN no pino JC e o GND comum).

Montagem na protoboard:

![Atuadores no Pmod JC](img/atuadores.svg)

## 6. Controles da placa

| Controle | Função |
|---|---|
| SW0–SW3 | Zona 1–4 ativa (0 = isolada) |
| SW4–SW5 | Atraso para armar: 00 = 0 s, 01 = 10 s, 10 = 30 s, 11 = 120 s |
| SW6–SW7 | Zona em modo de teste (00 = Z1 … 11 = Z4) |
| SW8–SW10 | Modo de teste: 000 normal, 001 só A, 010 só B, 011 A+B, 100 A+falha, 101 falha, 110 repouso |
| SW15 | Supervisionar a ESP32 (HEARTBEAT/EN_RESET) |
| BTNC | Reset |
| BTNU | Limpar o aviso de degradação (LD4–LD7 e o "U" do display); só funciona com a zona em repouso e sem falha |
| BTNL / BTNR | Armar / desarmar |
| LD0–LD3 | Zona 1–4 em alarme |
| LD4–LD7 | Zona 1–4 degradada |
| LD8–LD11 | Zona 1–4 pronta para armar |
| LD12 / LD13 / LD14 / LD15 | Teste ativo / arme recusado / ESP32 sem batimento / sirene (só no alarme confirmado) |
| Display | `d---` desarmada · `A030` atraso · `A---` armada · `AL-z` disparo na zona z · `U` = degradada · `d-Er` arme recusado · ponto à direita = teste |

## 7. Lista de conferência da montagem

1. GND comum entre Basys 3, ESP32, fontes externas e estágio de potência.
2. Nenhum sinal de 5 V direto num Pmod (ECHO com divisor).
3. Com a central desarmada e SW0–SW3 ligadas, LD8–LD11 acendem em menos de 1 s (zonas prontas).
4. Porta fechada, ninguém na frente dos sensores: nenhuma zona deve impedir o arme.
5. ESP32 ligada e SW15 ligada: LD14 apagado. Desligue a ESP32: LD14 acende em 2 s e a FPGA tenta
   reiniciá-la.
6. No painel web, a central aparece com origem **FPGA** e os mesmos estados do display.

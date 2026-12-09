# Central perimetral — Basys 3 (VHDL)

Central de alarme de 4 zonas na FPGA Basys 3 (xc7a35tcpg236-1, Vivado 2018.2). A FPGA decide
tudo (alarme, atrasos, contramedidas); a ESP32 só leva o retrato para a nuvem e traz os pedidos do
painel, pelo [contrato FPGA ↔ ESP32 v1](../../contracts/fpga/README.md).
Ligações físicas: [`docs/hardware/BASYS3_PINOUT.md`](../../docs/hardware/BASYS3_PINOUT.md).

## Blocos

O Block Design `central_perimetral` (criado por [`scripts/create_bd.tcl`](scripts/create_bd.tcl))
e o [`top_basys3.vhd`](src/top_basys3.vhd) (usado na simulação) têm exatamente estas ligações:

```mermaid
flowchart LR
    SW["chaves, botões"] --> PAINEL[painel_local]
    PAINEL --> LED["LEDs"]
    S1["sensores Z1"] --> C1[cond_zona Z1] --> M1[mef_zona Z1]
    S2["sensores Z2"] --> HC[hcsr04] --> C2[cond_zona Z2] --> M2[mef_zona Z2]
    S3["sensores Z3"] --> C3[cond_zona Z3] --> M3[mef_zona Z3]
    S4["sensores Z4"] --> C4[cond_zona Z4] --> M4[mef_zona Z4]
    PAINEL -->|"modo de teste, zona ativa"| C1 & C2 & C3 & C4
    M1 & M2 & M3 & M4 -->|"AL, DEG, pronta<br/>(Concat)"| CENTRAL[mef_central]
    PAINEL -->|"armar, desarmar, atraso, 1 s"| CENTRAL
    CENTRAL -->|armada| M1 & M2 & M3 & M4
    CENTRAL --> ATU["sirene, estrobo, névoa"]
    CENTRAL --> DISP[disp_7seg]
    CENTRAL <-->|"ordem / resultado"| LINK[esp_link]
    M1 & M2 & M3 & M4 -->|"estados, sensores, falhas"| LINK
    LINK <-->|UART| ESP["ESP32"]
    ESP -->|HEARTBEAT| SUP[esp_supervisor] -->|EN_RESET| ESP
```

| Arquivo | Bloco | O que faz |
|---|---|---|
| `perimeter_pkg.vhd` | — | Códigos de estado (iguais ao contrato), modos de teste, CRC-8 |
| `sync_debounce.vhd` | — | Sincroniza, corrige polaridade, filtra repiques e estica pulsos de uma entrada |
| `cond_zona.vhd` | `cond_zona` | Os dois sensores e a falha de uma zona, mais a injeção do modo de teste |
| `hcsr04.vhd` | `hcsr04` | Mede distância no ultrassom (zona 2) e acusa falha sem eco |
| `mef_zona.vhd` | `mef_zona` | ISOLADA → MONITORA → VIGIA → CONFIRMA → AL_NORMAL / AL_DEG (uma para as 4 zonas) |
| `mef_central.vhd` | `mef_central` | DESARMADA → ATRASO → ARMADA → DISPARO; decide os pedidos da ESP32 |
| `uart.vhd` | — | UART 8N1 (receptor e transmissor) |
| `esp_link.vhd` | `esp_link` | Protocolo v1: STATE, CMD_ACK, CMD_RESULT, etiquetas repetidas |
| `esp_supervisor.vhd` | `esp_supervisor` | HEARTBEAT da ESP32 e reset pelo EN |
| `disp_7seg.vhd` | `disp_7seg` | Display de 4 dígitos |
| `painel_local.vhd` | `painel_local` | Reset, base de 1 s, botões, chaves e LEDs |
| `top_basys3.vhd` | — | Mesmas ligações do Block Design, para a simulação |

Zonas: **1** presença (PIR) + óptico · **2** porta (reed) + ultrassom · **3** vibração + IR
reflexivo · **4** som + toque. Alarme confirmado exige os dois sensores da zona dentro de 3 s; só um
sensor, ou sensor com falha, vira alarme degradado (AL_DEG).

## Simular (sem Vivado)

```powershell
.\tools\fpga_sim.ps1
```

Roda no contêiner `ghdl/ghdl` a síntese de verificação (VHDL-93, como no Vivado) e os cinco
testbenches de [`sim/`](sim/). O do enlace compara cada quadro com os gerados pela referência
independente [`tools/fpga_protocol.py`](../../tools/fpga_protocol.py) — os mesmos vetores que testam o
firmware da ESP32. O CI do GitHub roda o mesmo script.

## Gerar o bitstream e gravar (Vivado 2018.2)

```powershell
.\tools\fpga_build.ps1            # cria o projeto, monta o Block Design e gera o .bit
.\tools\fpga_build.ps1 gravar     # grava na Basys 3 ligada pela USB
```

Saídas em `fpga/basys3/build/` (fora do Git): projeto `vivado/central_perimetral.xpr`,
`central_perimetral.bit`, `utilizacao.txt` e `timing.txt`. Outras opções: `projeto` (só cria o
projeto e o Block Design, para abrir na interface do Vivado) e `vhdl` (usa o top em VHDL).

## O que mudou em relação ao projeto original

- As quatro `mef_zonaN` idênticas viraram um único `mef_zona`; os quatro `cond_sensores_zN`
  viraram um `cond_zona` parametrizado (polaridade, filtro, esticador) + o driver `hcsr04`.
- A conversa com a ESP32 por GPIO paralelo (REQ/ACK, zona e motivo em fios) foi trocada pelo
  protocolo UART v1 (D-027), que já estava pronto e testado no firmware. Ficaram três fios
  dedicados: HEARTBEAT, EN_RESET e MODO_DEGRADADO.
- A base de 1 s é interna; saíram o IP Binary Counter, o Clocking Wizard e as fatias de
  barramento. No Block Design restam só os módulos do projeto, o IP Concat (barramentos das 4
  zonas) e uma constante.
- O "motivo" por zona saiu: nada mais o consumia (o contrato leva estado, flags e sensores).
- Zona 3: o sensor de força (FSR402) foi trocado pelo IR reflexivo. Vibração e IR são lidos como
  ativos em 0: o LED de sinal do módulo aceso = detectando (D-033).
- Entradas ativas em 0 (óptico, vibração, IR) têm pull-up e as ativas em 1 têm pull-down: fio solto
  lê "repouso", não "detectando". Exceção: o reed NA da zona 2 é ativo em 0 com pull-down, então
  fio solto = porta aberta (D-034).
- Atuadores por tipo de alarme (D-030): alarme degradado liga só o estrobo; alarme confirmado
  liga também a sirene e a névoa (15 s). Sirene e estrobo ficam até o desarme.
- Ultrassom da zona 2: detecta objetos a menos de ~5 cm (D-032); o driver tem testbench próprio
  (`tb_hcsr04`).
- Removidos logs, caches, `.Xil`, dumps de erro e os cinco scripts de montagem manual.

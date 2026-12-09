# FT-011 — Central perimetral na Basys 3 (VHDL)

| Campo | Valor |
|---|---|
| Status | IN_PROGRESS |
| Requisitos | RF-01 a RF-13 (lógica da central), RNF-01 (FPGA é a autoridade), RNF-09 (3,3 V) |
| Contratos | [FPGA ↔ ESP32 v1](../../contracts/fpga/README.md) e [`test-vectors.json`](../../contracts/fpga/test-vectors.json) |
| Depende de | FT-009 (protocolo e `fpga_source` na ESP32) |
| Decisões | D-027 (UART + GPIOs), D-028 (Block Design gerado por script), D-029 (zona 3: vibração + IR), D-030 (atuadores por tipo de alarme), D-032 (ultrassom a 5 cm), D-033 (zona 3 ativa em 0), D-034 (reed NA) |

## Objetivo
Trazer para o repositório o projeto VHDL da Basys 3, limpo e falando o protocolo da ESP32, com
simulação automática, Block Design reproduzível por script e guia de ligações.

## Regras

| Situação | Resultado |
|---|---|
| Dois sensores da zona em até 3 s | AL_NORMAL; central armada → DISPARO com sirene, estrobo e névoa (névoa por 15 s; sirene e estrobo até o desarme) |
| Um sensor só, ou sensor com falha | AL_DEG (alarme degradado): DISPARO só com o estrobo; se outra zona (ou a mesma, antes do prazo) confirmar, liga a sirene e a névoa; degradação retida até o reconhecimento (BTNU) |
| Zona com a chave desligada | ISOLADA: não alarma, conta como degradada, não impede o arme |
| Armar | Exige todas as zonas prontas e ao menos uma ativa; atraso de 0/10/30/120 s pelas chaves |
| Pedido da ESP32 | A central decide: ARM/DISARM → `CMD_ACK` e `CMD_RESULT` (CONFIRMED ou REFUSED com motivo) |
| Etiqueta repetida | Mesmo `CMD_RESULT`, sem executar de novo |
| `STATE` | Na partida, a cada mudança, a cada 1 s e quando pedido |
| ESP32 sem HEARTBEAT por 2 s (SW15 ligada) | Pulso em EN_RESET, 10 s de carência, até 3 tentativas; LD14 aceso |
| Sem ESP32 | Alarme local funciona igual (invariante 2) |

## Frentes de trabalho

| Frente | Branch | Arquivos | Status |
|---|---|---|---|
| WS-D FPGA | `ft-011/fpga-basys3` | `fpga/**`, `tools/fpga_*`, `docs/hardware/BASYS3_PINOUT.md`, job `fpga` do CI | IN_PROGRESS |

## Critérios de aceitação
- [x] CA-1 Os módulos sintetizam como VHDL-93 sem latches (síntese de verificação no GHDL).
- [x] CA-2 Testbench da zona: CONFIRMA, AL_NORMAL, AL_DEG por prazo e por falha, degradação retida e reconhecida, ISOLADA.
- [x] CA-3 Testbench da central: arme recusado, atraso de 10 s, DISPARO degradado só com estrobo, confirmação liga sirene e névoa (névoa por 15 s), pedidos remotos (confirmados e recusados com motivo).
- [x] CA-4 Testbench do enlace: quadros iguais byte a byte aos da referência `tools/fpga_protocol.py` (STATE, ACK, RESULT, repetido, CRC errado, STATE_REQUEST, periódico).
- [x] CA-5 Testbench da supervisão: sem ação com a chave desligada, reset após 2 s, desiste após 3, recupera com batimento.
- [x] CA-6 Testbench do sistema: armar pelo botão, disparo pela zona 1, desarme por UART, conferindo o `STATE` que a ESP32 recebe.
- [x] CA-7 Vivado 2018.2: `build.tcl` cria o Block Design, valida e gera o bitstream sem violação de tempo.
- [ ] CA-8 Na placa: ESP32 com firmware `release` publica o retrato da FPGA (origem `fpga`) e o painel arma/desarma a central.
- [ ] CA-9 Montagem conforme `docs/hardware/BASYS3_PINOUT.md`, com a lista de conferência (seção 7) cumprida.

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-07 | WS-D | Projeto original (`project_Seguranca`, Vivado 2018.2) revisado | 11 fontes, 4 testbenches e 5 scripts Tcl; MEFs de zona idênticas, handshake GPIO com a ESP32 (substituído pela UART v1), IPs de cola no BD, logs e caches |
| 2026-12-07 | WS-D | `.\tools\fpga_sim.ps1` (GHDL 5.0.1) | Síntese de verificação ok (sem latches nem avisos); 5 testbenches passando: zona (8 casos), central (10), supervisão (5), enlace (12, contra a referência) e sistema (4) |
| 2026-12-07 | WS-D | `uv run tools/fpga_protocol.py --check` | JSON e pacote VHDL dos vetores em dia |
| 2026-12-08 | WS-D | `.\tools\fpga_build.ps1 projeto` (Vivado 2018.2 em `D:\Xilinx`) | Block Design `central_perimetral` criado e validado: 0 erros, 0 avisos críticos; 8 avisos de metadado (`ASSOCIATED_BUSIF` no `clk` dos blocos) |
| 2026-12-08 | WS-D | `.\tools\fpga_build.ps1` (Block Design → síntese → implementação → bitstream) | CA-7: `central_perimetral.bit` gerado; timing atendido (WNS +1,696 ns, WHS +0,049 ns, 0 falhas); 968 LUTs (4,65%), 1.085 registradores (2,61%), 66 pinos |
| 2026-12-08 | Integração | Merge no `main` de FT-004 (WS-A, WS-B, WS-C), FT-009 e FT-011; checks repetidos no `main` | Conflitos só em specs/decisões (linhas acrescentadas). Backend 186 testes; painel 212 testes, lint e build; firmware 65 testes nativos, debug/release e cppcheck; FPGA 5 testbenches e síntese GHDL; vetores em dia |
| 2026-12-08 | WS-D | Polaridades da bancada (D-033, D-034): `.\tools\fpga_sim.ps1` e `.\tools\fpga_build.ps1` | 6 testbenches passando, com caso novo no sistema (reed aberto e IR ativo tiram a zona de pronta); bitstream com timing atendido (WNS +2,014 ns, WHS +0,125 ns), 981 LUTs (4,72%), 0 avisos críticos |
| 2026-12-08 | WS-D | Ajustes da bancada (D-030, D-031, D-032): `.\tools\fpga_sim.ps1` e `.\tools\fpga_build.ps1` | 6 testbenches passando, com o novo `tb_hcsr04` (parede a 7 cm não detecta, 4 cm detecta, sem eco = falha) e casos novos da central (degradado só com estrobo, confirmação liga sirene e névoa por 15 s); bitstream com timing atendido (WNS +2,038 ns, WHS +0,122 ns), 974 LUTs (4,68%), 1.086 registradores, 0 avisos críticos |

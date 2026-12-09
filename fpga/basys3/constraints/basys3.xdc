## Basys 3 (xc7a35tcpg236-1) - central perimetral de 4 zonas
## Mesmos nomes no top VHDL (top_basys3) e nas portas externas do Block Design.
## Ligacoes fisicas explicadas em docs/hardware/BASYS3_PINOUT.md.

## Clock de 100 MHz
set_property -dict {PACKAGE_PIN W5 IOSTANDARD LVCMOS33} [get_ports clk]
create_clock -period 10.000 -name sys_clk_pin -waveform {0.000 5.000} [get_ports clk]

## Chaves: 3..0 zonas ativas | 5..4 atraso | 7..6 zona em teste | 10..8 modo de teste |
##         15 supervisionar a ESP32 (14..11 livres)
set_property -dict {PACKAGE_PIN V17 IOSTANDARD LVCMOS33} [get_ports {sw[0]}]
set_property -dict {PACKAGE_PIN V16 IOSTANDARD LVCMOS33} [get_ports {sw[1]}]
set_property -dict {PACKAGE_PIN W16 IOSTANDARD LVCMOS33} [get_ports {sw[2]}]
set_property -dict {PACKAGE_PIN W17 IOSTANDARD LVCMOS33} [get_ports {sw[3]}]
set_property -dict {PACKAGE_PIN W15 IOSTANDARD LVCMOS33} [get_ports {sw[4]}]
set_property -dict {PACKAGE_PIN V15 IOSTANDARD LVCMOS33} [get_ports {sw[5]}]
set_property -dict {PACKAGE_PIN W14 IOSTANDARD LVCMOS33} [get_ports {sw[6]}]
set_property -dict {PACKAGE_PIN W13 IOSTANDARD LVCMOS33} [get_ports {sw[7]}]
set_property -dict {PACKAGE_PIN V2  IOSTANDARD LVCMOS33} [get_ports {sw[8]}]
set_property -dict {PACKAGE_PIN T3  IOSTANDARD LVCMOS33} [get_ports {sw[9]}]
set_property -dict {PACKAGE_PIN T2  IOSTANDARD LVCMOS33} [get_ports {sw[10]}]
set_property -dict {PACKAGE_PIN R3  IOSTANDARD LVCMOS33} [get_ports {sw[11]}]
set_property -dict {PACKAGE_PIN W2  IOSTANDARD LVCMOS33} [get_ports {sw[12]}]
set_property -dict {PACKAGE_PIN U1  IOSTANDARD LVCMOS33} [get_ports {sw[13]}]
set_property -dict {PACKAGE_PIN T1  IOSTANDARD LVCMOS33} [get_ports {sw[14]}]
set_property -dict {PACKAGE_PIN R2  IOSTANDARD LVCMOS33} [get_ports {sw[15]}]

## Botoes: C reset | U reconhece degradacao | L armar | R desarmar
set_property -dict {PACKAGE_PIN U18 IOSTANDARD LVCMOS33} [get_ports btnC]
set_property -dict {PACKAGE_PIN T18 IOSTANDARD LVCMOS33} [get_ports btnU]
set_property -dict {PACKAGE_PIN W19 IOSTANDARD LVCMOS33} [get_ports btnL]
set_property -dict {PACKAGE_PIN T17 IOSTANDARD LVCMOS33} [get_ports btnR]

## LEDs: 3..0 alarme | 7..4 degradada | 11..8 pronta | 12 teste | 13 recusa |
##       14 ESP32 sem batimento | 15 sirene
set_property -dict {PACKAGE_PIN U16 IOSTANDARD LVCMOS33} [get_ports {led[0]}]
set_property -dict {PACKAGE_PIN E19 IOSTANDARD LVCMOS33} [get_ports {led[1]}]
set_property -dict {PACKAGE_PIN U19 IOSTANDARD LVCMOS33} [get_ports {led[2]}]
set_property -dict {PACKAGE_PIN V19 IOSTANDARD LVCMOS33} [get_ports {led[3]}]
set_property -dict {PACKAGE_PIN W18 IOSTANDARD LVCMOS33} [get_ports {led[4]}]
set_property -dict {PACKAGE_PIN U15 IOSTANDARD LVCMOS33} [get_ports {led[5]}]
set_property -dict {PACKAGE_PIN U14 IOSTANDARD LVCMOS33} [get_ports {led[6]}]
set_property -dict {PACKAGE_PIN V14 IOSTANDARD LVCMOS33} [get_ports {led[7]}]
set_property -dict {PACKAGE_PIN V13 IOSTANDARD LVCMOS33} [get_ports {led[8]}]
set_property -dict {PACKAGE_PIN V3  IOSTANDARD LVCMOS33} [get_ports {led[9]}]
set_property -dict {PACKAGE_PIN W3  IOSTANDARD LVCMOS33} [get_ports {led[10]}]
set_property -dict {PACKAGE_PIN U3  IOSTANDARD LVCMOS33} [get_ports {led[11]}]
set_property -dict {PACKAGE_PIN P3  IOSTANDARD LVCMOS33} [get_ports {led[12]}]
set_property -dict {PACKAGE_PIN N3  IOSTANDARD LVCMOS33} [get_ports {led[13]}]
set_property -dict {PACKAGE_PIN P1  IOSTANDARD LVCMOS33} [get_ports {led[14]}]
set_property -dict {PACKAGE_PIN L1  IOSTANDARD LVCMOS33} [get_ports {led[15]}]

## Display de 7 segmentos (ativo baixo)
set_property -dict {PACKAGE_PIN W7 IOSTANDARD LVCMOS33} [get_ports {seg[0]}]
set_property -dict {PACKAGE_PIN W6 IOSTANDARD LVCMOS33} [get_ports {seg[1]}]
set_property -dict {PACKAGE_PIN U8 IOSTANDARD LVCMOS33} [get_ports {seg[2]}]
set_property -dict {PACKAGE_PIN V8 IOSTANDARD LVCMOS33} [get_ports {seg[3]}]
set_property -dict {PACKAGE_PIN U5 IOSTANDARD LVCMOS33} [get_ports {seg[4]}]
set_property -dict {PACKAGE_PIN V5 IOSTANDARD LVCMOS33} [get_ports {seg[5]}]
set_property -dict {PACKAGE_PIN U7 IOSTANDARD LVCMOS33} [get_ports {seg[6]}]
set_property -dict {PACKAGE_PIN V7 IOSTANDARD LVCMOS33} [get_ports dp]
set_property -dict {PACKAGE_PIN U2 IOSTANDARD LVCMOS33} [get_ports {an[0]}]
set_property -dict {PACKAGE_PIN U4 IOSTANDARD LVCMOS33} [get_ports {an[1]}]
set_property -dict {PACKAGE_PIN V4 IOSTANDARD LVCMOS33} [get_ports {an[2]}]
set_property -dict {PACKAGE_PIN W4 IOSTANDARD LVCMOS33} [get_ports {an[3]}]

## Pmod JA - zonas 1 e 2
## Entrada sem sensor ligado le "repouso": pull-down nos ativos em '1', pull-up nos ativos em '0'.
## Excecao: o reed (NA, ativo em '0') fica com pull-down, entao fio solto = porta aberta (alarma).
set_property -dict {PACKAGE_PIN J1 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports z1_pir]   ;# JA1
set_property -dict {PACKAGE_PIN L2 IOSTANDARD LVCMOS33 PULLUP   true} [get_ports z1_opt]   ;# JA2 ativo baixo
set_property -dict {PACKAGE_PIN J2 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports z1_falha] ;# JA3
set_property -dict {PACKAGE_PIN G2 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports z2_reed]  ;# JA4 reed NA: ima encostado = 1; fio solto = porta aberta
set_property -dict {PACKAGE_PIN H1 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports z2_echo]  ;# JA7 (divisor 5 V -> 3,3 V)
set_property -dict {PACKAGE_PIN K2 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports z2_falha] ;# JA8
set_property -dict {PACKAGE_PIN H2 IOSTANDARD LVCMOS33}               [get_ports z2_trig]  ;# JA9

## Pmod JXADC (usado como GPIO digital) - zonas 3 e 4
set_property -dict {PACKAGE_PIN J3 IOSTANDARD LVCMOS33 PULLUP   true} [get_ports z3_ir]    ;# XA1 ativo baixo
set_property -dict {PACKAGE_PIN L3 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports z3_falha] ;# XA2
set_property -dict {PACKAGE_PIN M2 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports z4_mic]   ;# XA3
set_property -dict {PACKAGE_PIN N2 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports z4_cap]   ;# XA4
set_property -dict {PACKAGE_PIN K3 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports z4_falha] ;# XA7
set_property -dict {PACKAGE_PIN M3 IOSTANDARD LVCMOS33 PULLUP   true} [get_ports z3_vib]   ;# XA8 ativo baixo

## Pmod JB - ESP32 (contrato FPGA <-> ESP32 v1, D-027)
set_property -dict {PACKAGE_PIN A14 IOSTANDARD LVCMOS33 PULLUP   true} [get_ports esp_rx]  ;# JB1 <- GPIO17 (TX2)
set_property -dict {PACKAGE_PIN A16 IOSTANDARD LVCMOS33}               [get_ports esp_tx]  ;# JB2 -> GPIO16 (RX2)
set_property -dict {PACKAGE_PIN B15 IOSTANDARD LVCMOS33 PULLDOWN true} [get_ports esp_hb]  ;# JB3 <- GPIO4
set_property -dict {PACKAGE_PIN B16 IOSTANDARD LVCMOS33}               [get_ports esp_deg] ;# JB4 -> GPIO34
set_property -dict {PACKAGE_PIN A15 IOSTANDARD LVCMOS33}               [get_ports esp_rst] ;# JB7 -> transistor -> EN

## Pmod JC - atuadores (sempre por estagio de potencia: transistor/rele, nunca direto)
set_property -dict {PACKAGE_PIN L17 IOSTANDARD LVCMOS33} [get_ports sirene]   ;# JC7
set_property -dict {PACKAGE_PIN M19 IOSTANDARD LVCMOS33} [get_ports estrobo]  ;# JC8
set_property -dict {PACKAGE_PIN P17 IOSTANDARD LVCMOS33} [get_ports nevoa]    ;# JC9

## Configuracao
set_property CONFIG_VOLTAGE 3.3 [current_design]
set_property CFGBVS VCCO [current_design]
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
